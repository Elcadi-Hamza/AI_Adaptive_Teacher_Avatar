import argparse
import json
import re
import math
from pathlib import Path
from time import perf_counter

import numpy as np
import onnxruntime as ort
from PIL import Image, ImageOps

from ocr_metrics import normalize_latex, edit_distance

from evaluate_real_world import (
    BASE_DIR,
    load_samples,
    summarize,
    write_csv,
)


DATASET_DIR = BASE_DIR / "evaluation" / "real_world"
RESULTS_DIR = BASE_DIR / "evaluation" / "results"


class Screen2Tex:

    def __init__(self, model_dir):

        model_dir = Path(model_dir)

        self.config = json.loads(
            (model_dir / "student_onnx.json").read_text(
                encoding="utf-8"
            )
        )

        vocab = json.loads(
            (model_dir / "vocab.json").read_text(
                encoding="utf-8"
            )
        )

        if isinstance(vocab, dict):
            vocab = vocab.get("tokens", vocab.get("vocab", vocab))

        if isinstance(vocab, dict):
            if all(str(k).isdigit() for k in vocab):
                vocab = [
                    vocab[k] for k in sorted(vocab, key=int)
                ]
            else:
                vocab = [
                    token for token, _ in sorted(
                        vocab.items(), key=lambda item: item[1]
                    )
                ]

        self.vocab = vocab

        self.layers = self.config["layers"]
        self.heads = self.config["heads"]
        self.d_head = self.config["d_head"]

        options = ort.SessionOptions()
        options.intra_op_num_threads = 4
        options.inter_op_num_threads = 1

        self.encoder = ort.InferenceSession(
            str(model_dir / "encoder.int8.onnx"),
            sess_options=options,
            providers=["CPUExecutionProvider"]
        )

        self.decoder = ort.InferenceSession(
            str(model_dir / "decoder.int8.onnx"),
            sess_options=options,
            providers=["CPUExecutionProvider"]
        )

        self.encoder_outputs = [
            output.name for output in self.encoder.get_outputs()
        ]

        self.decoder_outputs = [
            output.name for output in self.decoder.get_outputs()
        ]

        print(f"Layers: {self.layers}")
        print(f"Heads: {self.heads}")
        print(f"Vocabulary size: {len(self.vocab)}")

    def preprocess(self, image):

        cfg = self.config["preprocess"]

        image = ImageOps.exif_transpose(image).convert("L")

        width, height = image.size

        pixels = np.asarray(image)

        border = np.concatenate([
            pixels[0, :],
            pixels[-1, :],
            pixels[:, 0],
            pixels[:, -1]
        ])

        background = float(np.median(border))

        # Search for foreground blocks on a reduced copy.
        search_scale = min(
            1.0, math.sqrt(1_000_000 / (width * height))
        )

        sw = max(1, round(width * search_scale))
        sh = max(1, round(height * search_scale))

        search = image.resize(
            (sw, sh), Image.Resampling.BOX
        )

        array = np.asarray(search, dtype=np.float32)

        ph = (-sh) % 4
        pw = (-sw) % 4

        array = np.pad(
            array,
            ((0, ph), (0, pw)),
            constant_values=background
        )

        blocks = array.reshape(
            array.shape[0] // 4, 4,
            array.shape[1] // 4, 4
        )

        mean = blocks.mean(axis=(1, 3))
        deviation = np.abs(blocks - background).max(axis=(1, 3))

        ink = (
            (np.abs(mean - background) > 16)
            | (deviation > 48)
        )

        ys, xs = np.where(ink)

        if cfg["crop"] and len(xs):

            x1, x2 = xs.min() * 4, (xs.max() + 1) * 4
            y1, y2 = ys.min() * 4, (ys.max() + 1) * 4

            margin = round(
                cfg["crop_margin"] * min(x2 - x1, y2 - y1)
            ) + 2

            image = image.crop((
                max(0, math.floor((x1 - margin) * width / sw)),
                max(0, math.floor((y1 - margin) * height / sh)),
                min(width, math.ceil((x2 + margin) * width / sw)),
                min(height, math.ceil((y2 + margin) * height / sh))
            ))

        width, height = image.size

        scale = min(
            math.sqrt(cfg["area"] / (width * height)),
            cfg["max_upscale"]
        )

        scale = max(scale, cfg["min_height"] / height)
        scale = min(scale, cfg["max_width"] / width)

        new_width = max(1, round(width * scale))
        new_height = max(1, round(height * scale))

        image = image.resize(
            (new_width, new_height),
            Image.Resampling.BILINEAR
        )

        array = np.asarray(image, dtype=np.float32)

        stride = cfg["stride"]

        array = np.pad(
            array,
            (
                (0, (-new_height) % stride),
                (0, (-new_width) % stride)
            ),
            constant_values=background
        )

        array = array / 127.5 - 1.0

        return array[None, None, :, :].astype(np.float32)

    def decode_tokens(self, token_ids):

        text = ""
        pending_bytes = bytearray()

        for token_id in token_ids:

            token = self.vocab[token_id]

            if re.fullmatch(r"<0x[0-9a-fA-F]{2}>", token):
                pending_bytes.append(int(token[3:5], 16))
                continue

            if pending_bytes:
                text += pending_bytes.decode(
                    "utf-8", errors="replace"
                )
                pending_bytes.clear()

            if token in ("<bos>", "<eos>", "<pad>"):
                continue

            if token == "<sp>":
                token = " "

            if (
                re.search(r"\\[a-zA-Z]+$", text)
                and re.match(r"^[a-zA-Z]", token)
            ):
                text += " "

            text += token

        if pending_bytes:
            text += pending_bytes.decode(
                "utf-8", errors="replace"
            )

        return text

    def predict(self, image, max_tokens=64):

        tensor = self.preprocess(image)

        # Encoder
        encoded = self.encoder.run(
            None, {"img": tensor}
        )

        inputs = dict(zip(
            self.encoder_outputs, encoded
        ))

        # Initialize the decoder's empty KV cache.
        for i in range(self.layers):

            shape = (1, self.heads, 0, self.d_head)

            inputs[f"past_k{i}"] = np.zeros(
                shape, dtype=np.float32
            )

            inputs[f"past_v{i}"] = np.zeros(
                shape, dtype=np.float32
            )

        current = 1  # BOS
        generated = []
        finished = False

        for _ in range(max_tokens):

            inputs["ids"] = np.array(
                [[current]], dtype=np.int64
            )

            outputs = dict(zip(
                self.decoder_outputs,
                self.decoder.run(None, inputs)
            ))

            current = int(
                np.argmax(outputs["logits"][0, -1])
            )

            if current == 2:  # EOS
                finished = True
                break

            generated.append(current)

            for i in range(self.layers):

                inputs[f"past_k{i}"] = outputs[f"present_k{i}"]

                inputs[f"past_v{i}"] = outputs[f"present_v{i}"]

        return self.decode_tokens(generated), not finished


def main():

    parser = argparse.ArgumentParser()

    parser.add_argument("--model-dir", required=True)
    parser.add_argument("--max-tokens", type=int, default=64)

    args = parser.parse_args()

    samples = load_samples(DATASET_DIR)

    print("\nLoading Screen2Tex Student 104M...")

    start = perf_counter()

    model = Screen2Tex(args.model_dir)

    print(f"Loading time: {perf_counter() - start:.3f}s")
    print("Device: CPU")
    print(f"Maximum tokens: {args.max_tokens}")

    # Untimed warm-up
    with Image.open(samples[0]["path"]) as image:
        model.predict(image, args.max_tokens)

    results = []

    print("\nEvaluating Screen2Tex...")

    for index, sample in enumerate(samples, 1):

        with Image.open(sample["path"]) as image:

            image = ImageOps.exif_transpose(image).convert("RGB")

        start = perf_counter()

        prediction, truncated = model.predict(
            image, args.max_tokens
        )

        elapsed = perf_counter() - start

        expected = normalize_latex(sample["latex"])
        predicted = normalize_latex(prediction)

        correct = int(expected == predicted and not truncated)

        results.append({
            "configuration": "screen2tex_104m_original",
            "id": sample["id"],
            "category": sample["category"],
            "modality": sample["modality"],
            "expected": sample["latex"],
            "prediction": prediction,
            "correct": correct,
            "edit_distance": edit_distance(expected, predicted),
            "reference_length": len(expected),
            "inference_time_s": round(elapsed, 6),
            "truncated": int(truncated)
        })

        status = "PASS" if correct else "FAIL"

        print(
            f"[{index}/{len(samples)}] "
            f"{sample['modality']} | "
            f"{sample['id']} | {status} | "
            f"{elapsed:.3f}s"
        )

        if not correct:
            print(f"  Expected:   {sample['latex']}")
            print(f"  Prediction: {prediction}")

        if truncated:
            print("  [WARNING] Token limit reached")

    summary = summarize(results)

    write_csv(
        RESULTS_DIR / "screen2tex_predictions.csv",
        results
    )

    write_csv(
        RESULTS_DIR / "screen2tex_summary.csv",
        summary
    )

    print("\n[PASS] Screen2Tex evaluation completed")


if __name__ == "__main__":
    main()