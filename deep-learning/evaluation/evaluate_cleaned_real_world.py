from PIL import Image

from evaluate_real_world import (
    BASE_DIR,
    load_samples,
    evaluate,
    summarize,
    write_csv
)

from rescore_real_world import normalize_extended
from evaluate_ocr import edit_distance


DATASET_DIR = BASE_DIR / "evaluation" / "real_world"
CLEANED_DIR = DATASET_DIR / "preview_cleaned_v2"
RESULTS_DIR = BASE_DIR / "evaluation" / "results"

CHECKPOINT = (
    BASE_DIR / "models" / "pix2tex"
    / "pix2tex_finetuned_best.pth"
)


def main():

    samples = load_samples(DATASET_DIR)

    # Use cleaned images instead of originals
    for sample in samples:

        path = (
            CLEANED_DIR
            / sample["modality"]
            / f"{sample['id']}.png"
        )

        if not path.is_file():
            raise FileNotFoundError(path)

        with Image.open(path) as image:
            image.verify()

        sample["path"] = path

    print("[PASS] 24 cleaned images available")

    results = evaluate(
        samples,
        checkpoint=CHECKPOINT,
        max_tokens=64,
        temperature=0.25
    )

    # Apply corrected LaTeX normalization
    for row in results:

        expected = normalize_extended(row["expected"])
        predicted = normalize_extended(row["prediction"])

        row["correct"] = int(expected == predicted)
        row["edit_distance"] = edit_distance(expected, predicted)
        row["reference_length"] = len(expected)
        row["image_variant"] = "cleaned_v2"

    summary = summarize(results)

    write_csv(
        RESULTS_DIR / "real_world_cleaned_v2_predictions.csv",
        results
    )

    write_csv(
        RESULTS_DIR / "real_world_cleaned_v2_summary.csv",
        summary
    )

    print("\n[PASS] Cleaned V2 evaluation completed")


if __name__ == "__main__":
    main()