import csv
import math

from pathlib import Path
from collections import Counter

from PIL import Image
from tqdm import tqdm


BASE_DIR = Path(__file__).resolve().parent

INPUT_FILE = BASE_DIR / "annotations_augmented.csv"
OUTPUT_DIR = BASE_DIR / "pix2tex_ready"

MAX_WIDTH = 672
MAX_HEIGHT = 192

DIVISOR = 32


def load_manifest():

    with INPUT_FILE.open(
        "r", encoding="utf-8"
    ) as file:

        return list(csv.DictReader(file))


def prepare_image(source_path, output_path):

    with Image.open(source_path) as source:

        image = source.convert("RGB")

    # Resize only if required, preserving aspect ratio
    image.thumbnail(
        (MAX_WIDTH, MAX_HEIGHT),
        Image.Resampling.LANCZOS
    )

    width, height = image.size

    # Pad dimensions to multiples of 32
    padded_width = (
        math.ceil(width / DIVISOR) * DIVISOR
    )

    padded_height = (
        math.ceil(height / DIVISOR) * DIVISOR
    )

    canvas = Image.new(
        "RGB",
        (padded_width, padded_height),
        "white"
    )

    # Center the image without distortion
    x = (padded_width - width) // 2
    y = (padded_height - height) // 2

    canvas.paste(image, (x, y))

    assert padded_width <= MAX_WIDTH
    assert padded_height <= MAX_HEIGHT

    canvas.save(output_path)


def export_dataset(dataset):

    OUTPUT_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    equations = []
    mapping = []
    counts = Counter()
    expected_paths = set()

    for index, sample in enumerate(
        tqdm(dataset, desc="Preparing Pix2Tex dataset")
    ):

        split = sample["split"]

        split_dir = OUTPUT_DIR / split
        split_dir.mkdir(exist_ok=True)

        filename = f"{index:06d}.png"

        source_path = (
            BASE_DIR / sample["image_path"]
        )

        output_path = split_dir / filename

        prepare_image(
            source_path,
            output_path
        )

        # Line index matches the image filename
        latex = sample["latex"]

        assert latex.strip()
        assert "\n" not in latex

        equations.append(latex)

        mapping.append({
            "index": index,
            "id": sample["id"],
            "source_id": sample["source_id"],
            "category": sample["category"],
            "split": split,
            "latex": latex,
            "image_path": f"{split}/{filename}"
        })

        expected_paths.add(output_path)
        counts[split] += 1

    # Export LaTeX labels
    (OUTPUT_DIR / "math.txt").write_text(
        "\n".join(equations) + "\n",
        encoding="utf-8"
    )

    # Export traceability mapping
    with (OUTPUT_DIR / "mapping.csv").open(
        "w", encoding="utf-8", newline=""
    ) as file:

        writer = csv.DictWriter(
            file,
            fieldnames=[
                "index",
                "id",
                "source_id",
                "category",
                "split",
                "latex",
                "image_path"
            ]
        )

        writer.writeheader()
        writer.writerows(mapping)

    # Final validation
    assert len(equations) == 9000

    assert counts == {
        "train": 8000,
        "validation": 500,
        "test": 500
    }

    assert expected_paths == set(
        OUTPUT_DIR.rglob("*.png")
    )

    # Prevent source-image leakage between splits
    sources = {
        split: {
            row["source_id"]
            for row in mapping
            if row["split"] == split
        }
        for split in counts
    }

    assert sources["train"].isdisjoint(
        sources["validation"]
    )

    assert sources["train"].isdisjoint(
        sources["test"]
    )

    assert sources["validation"].isdisjoint(
        sources["test"]
    )

    print("\n========== PIX2TEX DATASET SUMMARY ==========")

    print(f"Total images: {len(equations)}")

    for split, count in counts.items():
        print(f"{split.capitalize()}: {count}")

    print("[PASS] Image-label correspondence")
    print("[PASS] Compatible image dimensions")
    print("[PASS] Dataset split validation")
    print("[PASS] No shared source IDs between splits")

    print(f"Output: {OUTPUT_DIR}")


if __name__ == "__main__":

    dataset = load_manifest()

    export_dataset(dataset)