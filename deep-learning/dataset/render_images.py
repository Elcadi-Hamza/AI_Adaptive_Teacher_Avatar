import argparse
import csv

from io import BytesIO
from pathlib import Path
from collections import Counter
from time import perf_counter

import matplotlib

matplotlib.use("Agg")

from matplotlib.mathtext import math_to_image
from matplotlib.font_manager import FontProperties
from PIL import Image, ImageOps
from tqdm import tqdm


# =========================
# Configuration
# =========================

BASE_DIR = Path(__file__).resolve().parent

ANNOTATIONS_FILE = BASE_DIR / "annotations.csv"
IMAGES_DIR = BASE_DIR / "images"
PREVIEW_DIR = BASE_DIR / "preview"

DPI = 200
FONT_SIZE = 18
PADDING = 12

matplotlib.rcParams["mathtext.fontset"] = "stix"
matplotlib.rcParams["text.usetex"] = False


# =========================
# Load annotations
# =========================

def load_annotations():

    with ANNOTATIONS_FILE.open(
        "r",
        encoding="utf-8"
    ) as file:

        return list(csv.DictReader(file))


# =========================
# LaTeX to PNG
# =========================

def render_equation(latex, output_path):

    output_path.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    buffer = BytesIO()

    math_to_image(
        f"${latex}$",
        buffer,
        prop=FontProperties(size=FONT_SIZE),
        dpi=DPI,
        format="png",
        color="black"
    )

    buffer.seek(0)

    with Image.open(buffer) as image:

        # Ensure a white background
        rgba = image.convert("RGBA")

        background = Image.new(
            "RGBA",
            rgba.size,
            "white"
        )

        background.alpha_composite(rgba)

        # Add white margins
        result = ImageOps.expand(
            background.convert("RGB"),
            border=PADDING,
            fill="white"
        )

        result.save(output_path)


# =========================
# Preview generation
# =========================

def generate_preview(dataset):

    counts = Counter()

    for sample in dataset:

        category = sample["category"]

        # Two examples per category
        if counts[category] >= 2:
            continue

        output_path = (
            PREVIEW_DIR / f"{sample['id']}.png"
        )

        render_equation(
            sample["latex"],
            output_path
        )

        counts[category] += 1

        print(f"[OK] {sample['id']}: {sample['latex']}")

    print(f"\nPreview images: {sum(counts.values())}")
    print(f"Output: {PREVIEW_DIR}")


# =========================
# Full dataset rendering
# =========================

def generate_images(dataset):

    start = perf_counter()

    expected_paths = set()
    counts = Counter()

    for sample in tqdm(dataset, desc="Rendering images"):

        output_path = (
            IMAGES_DIR
            / sample["split"]
            / f"{sample['id']}.png"
        )

        render_equation(
            sample["latex"],
            output_path
        )

        expected_paths.add(output_path)
        counts[sample["split"]] += 1

    actual_paths = set(IMAGES_DIR.rglob("*.png"))

    assert expected_paths == actual_paths
    assert len(actual_paths) == len(dataset)

    print("\n========== IMAGE SUMMARY ==========")

    print(f"Total images: {len(actual_paths)}")

    for split in ["train", "validation", "test"]:

        print(f"{split.capitalize()}: {counts[split]}")

    print(f"Rendering time: {perf_counter() - start:.2f}s")

    print("[PASS] Image-annotation correspondence")
    print("[PASS] Dataset image count")

    print("\nImage generation completed successfully.")


# =========================
# Main
# =========================

if __name__ == "__main__":

    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--preview",
        action="store_true",
        help="Generate eight preview images"
    )

    args = parser.parse_args()

    dataset = load_annotations()

    if args.preview:

        generate_preview(dataset)

    else:

        generate_images(dataset)