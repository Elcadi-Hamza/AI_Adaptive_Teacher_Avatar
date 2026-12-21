import csv
import re

from pathlib import Path

from evaluate_ocr import normalize_latex, edit_distance
from evaluate_real_world import summarize, write_csv


RESULTS_DIR = Path(__file__).resolve().parent / "results"


def normalize_extended(text):

    text = normalize_latex(text)

    # Remove redundant grouping around a simple leading fraction
    text = re.sub(
        r"(^|=)\{(\\frac\{[^{}]+\}\{[^{}]+\})\}(?=[+\-=]|$)",
        r"\1\2",
        text
    )

    return text


def main():

    input_file = RESULTS_DIR / "real_world_predictions.csv"

    with input_file.open(encoding="utf-8") as file:
        results = list(csv.DictReader(file))

    corrected = 0

    for row in results:

        expected = normalize_extended(row["expected"])
        predicted = normalize_extended(row["prediction"])

        old_correct = int(row["correct"])
        new_correct = int(expected == predicted)

        if new_correct and not old_correct:
            corrected += 1

            print(
                f"[CORRECTED] {row['configuration']} "
                f"| {row['modality']} | {row['id']}"
            )

        row["correct"] = new_correct
        row["edit_distance"] = edit_distance(expected, predicted)
        row["reference_length"] = len(expected)
        row["inference_time_s"] = float(row["inference_time_s"])

    summary = summarize(results)

    write_csv(
        RESULTS_DIR / "real_world_predictions_rescored.csv",
        results
    )

    write_csv(
        RESULTS_DIR / "real_world_summary_rescored.csv",
        summary
    )

    print(f"\nFalse errors corrected: {corrected}")


if __name__ == "__main__":
    main()