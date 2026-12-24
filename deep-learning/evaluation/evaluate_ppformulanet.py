from time import perf_counter

import numpy as np
from PIL import Image, ImageOps
from paddleocr import FormulaRecognition

from ocr_metrics import normalize_latex, edit_distance

from evaluate_real_world import (
    BASE_DIR,
    load_samples,
    summarize,
    write_csv,
)

MODEL_NAME = "PP-FormulaNet_plus-S"

DATASET_DIR = BASE_DIR / "evaluation" / "real_world"
RESULTS_DIR = BASE_DIR / "evaluation" / "results"


def load_image(path):
    with Image.open(path) as image:
        image = ImageOps.exif_transpose(image).convert("RGB")

        # Conversion RGB -> BGR pour PaddleOCR
        return np.ascontiguousarray(
            np.asarray(image)[:, :, ::-1]
        )


def main():

    samples = load_samples(DATASET_DIR)

    print(f"Loading {MODEL_NAME}...")

    start = perf_counter()

    model = FormulaRecognition(
        model_name=MODEL_NAME,
        device="cpu",
    )

    print(f"Loading time: {perf_counter() - start:.3f}s")

    def predict(image):

        output = list(
            model.predict(input=image, batch_size=1)
        )

        return output[0]["rec_formula"]

    results = []

    for variant in ["original", "cleaned_v2"]:

        configuration = f"ppformulanet_{variant}"

        # Warm-up non chronométré
        predict(load_image(samples[0]["path"]))

        print(f"\nEvaluating {configuration}...")

        for index, sample in enumerate(samples, 1):

            path = sample["path"]

            if variant == "cleaned_v2":

                path = (
                    DATASET_DIR / "preview_cleaned_v2"
                    / sample["modality"]
                    / f"{sample['id']}.png"
                )

            image = load_image(path)

            start = perf_counter()

            prediction = predict(image)

            elapsed = perf_counter() - start

            expected = normalize_latex(sample["latex"])
            predicted = normalize_latex(prediction)

            correct = int(expected == predicted)

            results.append({
                "configuration": configuration,
                "id": sample["id"],
                "category": sample["category"],
                "modality": sample["modality"],
                "expected": sample["latex"],
                "prediction": prediction,
                "correct": correct,
                "edit_distance": edit_distance(
                    expected, predicted
                ),
                "reference_length": len(expected),
                "inference_time_s": round(elapsed, 6),
            })

            print(
                f"[{index}/{len(samples)}] "
                f"{sample['modality']} | "
                f"{sample['id']} | "
                f"{'PASS' if correct else 'FAIL'} | "
                f"{elapsed:.3f}s"
            )

    assert len(results) == 48

    summary = summarize(results)

    write_csv(
        RESULTS_DIR / "ppformulanet_predictions.csv",
        results,
    )

    write_csv(
        RESULTS_DIR / "ppformulanet_summary.csv",
        summary,
    )

    print("\n[PASS] PP-FormulaNet evaluation completed")


if __name__ == "__main__":
    main()