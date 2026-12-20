import csv
import re

from pathlib import Path
from collections import Counter

RESULTS_DIR = Path(__file__).resolve().parent / "results"

INPUT_FILE = RESULTS_DIR / "finetuned_validation_500_max64.csv"
OUTPUT_FILE = RESULTS_DIR / "ocr_error_analysis.csv"

RELATION_PATTERN = re.compile(
    r"\\(?:equiv|longrightarrow|rightarrow|to|Rightarrow|"
    r"Longrightarrow|mapsto|leftrightarrow|approx|sim|"
    r"simeq|cong|neq|leq|geq)\b|[≡→≈≠≤≥⇒]"
)

ALLOWED_COMMANDS = {
    r"\frac", r"\sqrt", r"\left", r"\right",
    r"\quad", r"\qquad", r"\enspace", r"\thinspace"
}


def detect_errors(expected, prediction):
    errors = []

    if re.findall(r"\d", expected) != re.findall(r"\d", prediction):
        errors.append("digit_sequence_mismatch")

    if "=" not in prediction:
        errors.append("missing_equal_sign")

        if RELATION_PATTERN.search(prediction):
            errors.append("alternative_relation")

    commands = re.findall(r"\\[a-zA-Z]+", prediction)

    if any(cmd not in ALLOWED_COMMANDS for cmd in commands):
        errors.append("unexpected_latex_command")

    if prediction.count("{") != prediction.count("}"):
        errors.append("unbalanced_braces")

    return errors or ["other_error"]


with INPUT_FILE.open(encoding="utf-8") as file:
    results = list(csv.DictReader(file))

counter = Counter()
category_errors = Counter()
analysis = []

for row in results:

    if row["correct"] == "1":
        continue

    errors = detect_errors(
        row["expected"],
        row["prediction"]
    )

    counter.update(errors)
    category_errors[row["category"]] += 1

    analysis.append({
        **row,
        "error_types": " | ".join(errors)
    })

with OUTPUT_FILE.open(
    "w", encoding="utf-8", newline=""
) as file:

    writer = csv.DictWriter(
        file,
        fieldnames=list(results[0].keys()) + ["error_types"]
    )

    writer.writeheader()
    writer.writerows(analysis)

print("=" * 50)
print("P1 - OCR Error Analysis")
print("=" * 50)

print(f"Total samples: {len(results)}")
print(f"Incorrect predictions: {len(analysis)}")
print(f"Error rate: {len(analysis) / len(results):.2%}")

print("\n--- ERRORS BY CATEGORY ---")

for category, count in category_errors.items():
    print(f"{category}: {count}")

print("\n--- ERROR DISTRIBUTION ---")

for error, count in counter.most_common():
    print(f"{error}: {count}")

print("\nNote: A prediction can contain multiple error types.")
print(f"\nResults saved to: {OUTPUT_FILE}")