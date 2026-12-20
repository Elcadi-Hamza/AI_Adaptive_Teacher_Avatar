import argparse
import csv
import random
import re

from pathlib import Path
from time import perf_counter

import torch
import pix2tex.cli as pix2tex_cli

from PIL import Image
from tqdm import tqdm

import math
import numpy as np

from pix2tex.dataset.transforms import test_transform


BASE_DIR = Path(__file__).resolve().parents[1]

DATASET_DIR = BASE_DIR / "dataset"
ANNOTATIONS_FILE = DATASET_DIR / "annotations.csv"

RESULTS_DIR = BASE_DIR / "evaluation" / "results"

SEED = 42

CATEGORIES = [
    "linear",
    "quadratic",
    "fraction",
    "radical"
]


# =========================
# LaTeX normalization
# =========================

def strip_outer_group(text):

    while text.startswith("{") and text.endswith("}"):

        depth = 0

        for index, char in enumerate(text):

            if char == "{":
                depth += 1

            elif char == "}":
                depth -= 1

            if depth == 0:
                break

        # Remove only braces enclosing the entire expression
        if depth != 0 or index != len(text) - 1:
            break

        text = text[1:-1]

    return text


def normalize_latex(text):

    # Remove visual spacing commands
    text = re.sub(
        r"\\(?:left|right|quad|qquad|enspace|thinspace)\b",
        "",
        text
    )

    text = re.sub(r"\\[,;:! ]", "", text)

    text = re.sub(r"\s+", "", text)

    # Remove empty underline artifacts only
    text = re.sub(
        r"\\underline(\{+)(\}+)",
        lambda m: "" if len(m.group(1)) == len(m.group(2))
        else m.group(0),
        text
    )

    # Normalize single-digit exponents
    text = re.sub(
        r"\^\{([0-9])\}",
        r"^\1",
        text
    )

    # Remove redundant outer grouping
    text = strip_outer_group(text)

    # Normalize the two sides of an equation
    if "=" in text:

        left, right = text.split("=", 1)

        text = (
            strip_outer_group(left)
            + "="
            + strip_outer_group(right)
        )

    return text


# =========================
# Character Error Rate
# =========================

def edit_distance(reference, prediction):

    previous = list(range(len(prediction) + 1))

    for i, ref_char in enumerate(reference, 1):

        current = [i]

        for j, pred_char in enumerate(prediction, 1):

            current.append(min(
                current[j - 1] + 1,
                previous[j] + 1,
                previous[j - 1] + (ref_char != pred_char)
            ))

        previous = current

    return previous[-1]


# =========================
# Load evaluation dataset
# =========================

def load_dataset(split, per_category):

    with ANNOTATIONS_FILE.open(
        "r", encoding="utf-8"
    ) as file:

        samples = [
            row for row in csv.DictReader(file)
            if row["split"] == split
        ]

    if per_category > 0:

        rng = random.Random(SEED)

        selected = []

        for category in CATEGORIES:

            group = [
                sample for sample in samples
                if sample["category"] == category
            ]

            selected.extend(
                rng.sample(
                    group,
                    min(per_category, len(group))
                )
            )

        samples = selected

    return samples



# =========================
# Evaluation
# =========================

def predict_training_preprocessing(model, image):

    image = image.convert("RGB").copy()

    # Same dimensions as prepare_pix2tex.py
    image.thumbnail(
        (672, 192),
        Image.Resampling.LANCZOS
    )

    width, height = image.size

    padded_width = math.ceil(width / 32) * 32
    padded_height = math.ceil(height / 32) * 32

    canvas = Image.new(
        "RGB",
        (padded_width, padded_height),
        "white"
    )

    canvas.paste(
        image,
        (
            (padded_width - width) // 2,
            (padded_height - height) // 2
        )
    )

    # Same normalization as the training notebook
    tensor = test_transform(
        image=np.array(canvas)
    )["image"][:1].float().unsqueeze(0)

    tensor = tensor.to(model.args.device)

    tokens = model.model.generate(
        tensor,
        temperature=model.args.get("temperature", 0.25)
    )

    return pix2tex_cli.post_process(
        pix2tex_cli.token2str(tokens, model.tokenizer)[0]
    )

def evaluate(
    samples,
    checkpoint=None,
    max_tokens=None,
    preprocess="standard",
    temperature=None
):

    torch.manual_seed(SEED)

    # Disable automatic clipboard updates
    if hasattr(pix2tex_cli, "clipboard"):
        pix2tex_cli.clipboard.copy = lambda _: None

    print("Loading Pix2Tex model...")

    start = perf_counter()

    model = pix2tex_cli.LatexOCR()

    if temperature is not None:
        if temperature <= 0:
            raise ValueError("Temperature must be positive")
        model.args.temperature = temperature

    print(
        "Generation temperature:",
        model.args.get("temperature", 0.25)
    )

    # Optional fine-tuned checkpoint
    if checkpoint:

        weights = torch.load(
            checkpoint,
            map_location=model.args.device,
            weights_only=True
        )

        model.model.load_state_dict(weights)
        model.model.eval()

    if max_tokens is not None:

        training_samples = load_dataset("train", 0)

        longest_label = max(
            len(model.tokenizer.encode(
                sample["latex"],
                add_special_tokens=False
            ))
            for sample in training_samples
        )

        print("Longest training label:", longest_label, "tokens")

        assert max_tokens > longest_label, (
            "Generation limit is too small"
        )

        model.model.args.max_seq_len = max_tokens

        print("Maximum generation tokens:", max_tokens)

    print(f"Device: {model.args.device}")
    print(f"Loading time: {perf_counter() - start:.2f}s")

    results = []

    for index, sample in enumerate(
        tqdm(samples, desc="Evaluating OCR")
    ):

        image_path = (
            DATASET_DIR / "images"
            / sample["split"]
            / f"{sample['id']}.png"
        )

        torch.manual_seed(SEED + index)

        with Image.open(image_path) as image:

            image = image.convert("RGB")

            start = perf_counter()

            with torch.inference_mode():

                if preprocess == "training":
                    prediction = predict_training_preprocessing(
                        model, image
                    )
                else:
                    prediction = model(image)

            elapsed = perf_counter() - start

        expected = normalize_latex(sample["latex"])
        predicted = normalize_latex(prediction)

        distance = edit_distance(
            expected,
            predicted
        )

        results.append({
            "id": sample["id"],
            "category": sample["category"],
            "expected": sample["latex"],
            "prediction": prediction,
            "correct": int(expected == predicted),
            "edit_distance": distance,
            "reference_length": len(expected),
            "inference_time_s": round(elapsed, 4)
        })

    return results


# =========================
# Metrics
# =========================

def print_metrics(results, name):

    total = len(results)

    correct = sum(
        row["correct"] for row in results
    )

    edits = sum(
        row["edit_distance"] for row in results
    )

    characters = sum(
        row["reference_length"] for row in results
    )

    average_time = sum(
        row["inference_time_s"] for row in results
    ) / total

    accuracy = correct / total * 100
    cer = edits / characters * 100

    print(f"\n--- {name} ---")
    print(f"Samples: {total}")
    print(f"Correct: {correct}")
    print(f"Exact Match: {accuracy:.2f}%")
    print(f"CER: {cer:.2f}%")
    print(f"Average inference: {average_time:.3f}s")


def save_results(results, output):

    RESULTS_DIR.mkdir(
        parents=True, exist_ok=True
    )

    with output.open(
        "w", encoding="utf-8", newline=""
    ) as file:

        writer = csv.DictWriter(
            file,
            fieldnames=list(results[0].keys())
        )

        writer.writeheader()
        writer.writerows(results)


if __name__ == "__main__":

    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--split",
        choices=["validation", "test"],
        default="validation"
    )

    parser.add_argument(
        "--per-category",
        type=int,
        default=0
    )

    parser.add_argument(
        "--checkpoint",
        type=str,
        default=None
    )

    parser.add_argument(
        "--max-tokens",
        type=int,
        default=None
    )

    parser.add_argument(
        "--preprocess",
        choices=["standard", "training"],
        default="standard"
    )

    parser.add_argument(
        "--temperature",
        type=float,
        default=None
    )

    args = parser.parse_args()

    samples = load_dataset(
        args.split,
        args.per_category
    )

    assert samples, "Evaluation dataset is empty"

    model_name = (
        "finetuned" if args.checkpoint
        else "baseline"
    )

    results = evaluate(
        samples,
        args.checkpoint,
        args.max_tokens,
        args.preprocess,
        args.temperature
    )

    print("\n========== EVALUATION SUMMARY ==========")

    print_metrics(results, "GLOBAL")

    for category in CATEGORIES:

        group = [
            row for row in results
            if row["category"] == category
        ]

        if group:
            print_metrics(group, category.upper())

    suffix = (
        f"_max{args.max_tokens}"
        if args.max_tokens else ""
    )
    if args.preprocess == "training":
        suffix += "_trainprep"

    if args.temperature is not None:
        temp = str(args.temperature).replace(".", "p")
        suffix += f"_temp{temp}"

    output = RESULTS_DIR / (
        f"{model_name}_{args.split}_{len(results)}{suffix}.csv"
    )

    save_results(results, output)

    print(f"\nResults saved to: {output}")