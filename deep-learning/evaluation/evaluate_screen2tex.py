import argparse
import sys
from time import perf_counter

from PIL import Image, ImageOps

from ocr_metrics import normalize_latex, edit_distance

from evaluate_real_world import (
    BASE_DIR,
    load_samples,
    summarize,
    write_csv,
)

sys.path.insert(0, str(BASE_DIR))

from p1_api.services.screen2tex_backend import Screen2Tex

DATASET_DIR = BASE_DIR / "evaluation" / "real_world"
RESULTS_DIR = BASE_DIR / "evaluation" / "results"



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