import csv
import random

from collections import Counter
from pathlib import Path

import sympy as sp


# =========================
# Configuration
# =========================

SEED = 42
rng = random.Random(SEED)

OUTPUT_DIR = Path(__file__).resolve().parent
OUTPUT_FILE = OUTPUT_DIR / "annotations.csv"

x = sp.Symbol("x")

DATASET_CONFIG = {
    "linear": 2000,
    "quadratic": 1500,
    "fraction": 1000,
    "radical": 500
}


# =========================
# Equation generators
# =========================

def generate_linear():

    a = rng.choice([
        i for i in range(-12, 13) if i != 0
    ])

    b = rng.randint(-30, 30)
    solution = rng.randint(-20, 20)

    c = a * solution + b

    return f"{sp.latex(a * x + b)} = {c}"


def generate_quadratic():

    a = rng.choice([-4, -3, -2, -1, 1, 2, 3, 4])

    root1 = rng.randint(-15, 15)
    root2 = rng.randint(-15, 15)

    expression = sp.expand(
        a * (x - root1) * (x - root2)
    )

    return f"{sp.latex(expression)} = 0"


def generate_fraction():

    a = rng.randint(1, 12)
    denominator = rng.randint(2, 9)
    solution = rng.randint(-15, 15)

    result = rng.randint(-10, 10)

    b = denominator * result - a * solution

    numerator = sp.latex(a * x + b)

    return rf"\frac{{{numerator}}}{{{denominator}}} = {result}"


def generate_radical():

    a = rng.randint(1, 5)
    solution = rng.randint(-15, 15)

    result = rng.randint(1, 12)

    b = result ** 2 - a * solution

    expression = sp.latex(a * x + b)

    return rf"\sqrt{{{expression}}} = {result}"


GENERATORS = {
    "linear": generate_linear,
    "quadratic": generate_quadratic,
    "fraction": generate_fraction,
    "radical": generate_radical
}


# =========================
# Dataset generation
# =========================

def generate_dataset():

    dataset = []
    seen_equations = set()

    for category, count in DATASET_CONFIG.items():

        samples = []
        generator = GENERATORS[category]

        while len(samples) < count:

            latex = generator()

            # Prevent duplicate LaTeX equations
            if latex in seen_equations:
                continue

            seen_equations.add(latex)

            samples.append({
                "id": f"{category}_{len(samples) + 1:04d}",
                "category": category,
                "latex": latex
            })

        # Randomize order before dataset splitting
        rng.shuffle(samples)

        train_end = int(count * 0.8)
        validation_end = train_end + int(count * 0.1)

        for index, sample in enumerate(samples):

            if index < train_end:
                sample["split"] = "train"

            elif index < validation_end:
                sample["split"] = "validation"

            else:
                sample["split"] = "test"

            dataset.append(sample)

        print(f"[OK] {category}: {len(samples)} equations")

    return dataset


# =========================
# Validation
# =========================

def validate_dataset(dataset):

    expected_total = sum(DATASET_CONFIG.values())

    assert len(dataset) == expected_total

    assert len({
        sample["latex"] for sample in dataset
    }) == expected_total

    assert len({
        sample["id"] for sample in dataset
    }) == expected_total

    assert Counter(
        sample["split"] for sample in dataset
    ) == {
        "train": 4000,
        "validation": 500,
        "test": 500
    }

    print("[PASS] Dataset size")
    print("[PASS] No duplicate equations")
    print("[PASS] Unique sample IDs")
    print("[PASS] Dataset split")


# =========================
# CSV export
# =========================

def save_dataset(dataset):

    with OUTPUT_FILE.open(
        "w",
        encoding="utf-8",
        newline=""
    ) as csv_file:

        writer = csv.DictWriter(
            csv_file,
            fieldnames=[
                "id",
                "category",
                "latex",
                "split"
            ]
        )

        writer.writeheader()
        writer.writerows(dataset)


# =========================
# Main
# =========================

if __name__ == "__main__":

    print("=" * 50)
    print("P1 - Mathematical Equation Dataset Generator")
    print("=" * 50)

    dataset = generate_dataset()

    validate_dataset(dataset)
    save_dataset(dataset)

    print("\n========== DATASET SUMMARY ==========")

    print(f"Total samples: {len(dataset)}")
    print(f"Unique equations: {len(set(s['latex'] for s in dataset))}")

    split_counts = Counter(
        sample["split"] for sample in dataset
    )

    for split in ["train", "validation", "test"]:
        print(f"{split.capitalize()}: {split_counts[split]}")

    print(f"Random seed: {SEED}")
    print(f"Output: {OUTPUT_FILE}")

    print("\nDataset generation completed successfully.")