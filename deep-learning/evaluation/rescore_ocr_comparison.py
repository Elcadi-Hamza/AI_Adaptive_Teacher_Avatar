import csv
from pathlib import Path

from ocr_metrics import normalize_latex, edit_distance
from evaluate_real_world import summarize, write_csv


RESULTS_DIR = Path(__file__).resolve().parent / "results"


def main():

    for model in ("pix2text", "screen2tex"):

        input_path = RESULTS_DIR / f"{model}_predictions.csv"

        with input_path.open(encoding="utf-8") as file:
            results = list(csv.DictReader(file))

        corrected = 0

        for row in results:

            expected = normalize_latex(row["expected"])
            prediction = normalize_latex(row["prediction"])

            old_correct = int(row["correct"])

            new_correct = int(
                expected == prediction
                and row.get("truncated", "0") != "1"
            )

            if new_correct and not old_correct:

                corrected += 1

                print(
                    f"[CORRECTED] {model} | "
                    f"{row['modality']} | {row['id']}"
                )

            row["correct"] = new_correct

            row["edit_distance"] = edit_distance(
                expected, prediction
            )

            row["reference_length"] = len(expected)

            row["inference_time_s"] = float(
                row["inference_time_s"]
            )

        summary = summarize(results)

        write_csv(
            RESULTS_DIR / f"{model}_predictions_rescored.csv",
            results
        )

        write_csv(
            RESULTS_DIR / f"{model}_summary_rescored.csv",
            summary
        )

        print(f"\nFalse errors corrected: {corrected}")


if __name__ == "__main__":
    main()