from time import perf_counter

from PIL import Image, ImageOps
from transformers import TrOCRProcessor
from optimum.onnxruntime import ORTModelForVision2Seq

from ocr_metrics import normalize_latex, edit_distance

from evaluate_real_world import (
    BASE_DIR,
    load_samples,
    summarize,
    write_csv
)


MODEL_ID = "breezedeus/pix2text-mfr-1.5"

DATASET_DIR = BASE_DIR / "evaluation" / "real_world"
RESULTS_DIR = BASE_DIR / "evaluation" / "results"


def main():

    samples = load_samples(DATASET_DIR)

    print("Loading Pix2Text-MFR...")

    processor = TrOCRProcessor.from_pretrained(MODEL_ID)

    model = ORTModelForVision2Seq.from_pretrained(
        MODEL_ID,
        use_cache=False,
        provider="CPUExecutionProvider"
    )

    def predict(image):

        pixel_values = processor(
            images=image,
            return_tensors="pt"
        ).pixel_values

        tokens = model.generate(
            pixel_values,
            max_new_tokens=64,
            do_sample=False
        )

        return processor.batch_decode(
            tokens,
            skip_special_tokens=True
        )[0]

    results = []

    for variant in ["original", "cleaned_v2"]:

        configuration = f"pix2text_{variant}"

        # Untimed warm-up
        with Image.open(samples[0]["path"]) as image:
            predict(image.convert("RGB"))

        print(f"\nEvaluating {configuration}...")

        for index, sample in enumerate(samples, 1):

            path = sample["path"]

            if variant == "cleaned_v2":

                path = (
                    DATASET_DIR / "preview_cleaned_v2"
                    / sample["modality"]
                    / f"{sample['id']}.png"
                )

            with Image.open(path) as image:

                image = ImageOps.exif_transpose(image).convert("RGB")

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
                "edit_distance": edit_distance(expected, predicted),
                "reference_length": len(expected),
                "inference_time_s": round(elapsed, 6)
            })

            print(
                f"[{index}/24] {sample['modality']} "
                f"| {sample['id']} "
                f"| {'PASS' if correct else 'FAIL'} "
                f"| {elapsed:.3f}s"
            )

    summary = summarize(results)

    write_csv(
        RESULTS_DIR / "pix2text_predictions.csv",
        results
    )

    write_csv(
        RESULTS_DIR / "pix2text_summary.csv",
        summary
    )

    print("\n[PASS] Pix2Text evaluation completed")


if __name__ == "__main__":
    main()