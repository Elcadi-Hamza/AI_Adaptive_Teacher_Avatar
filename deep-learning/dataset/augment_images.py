import argparse
import csv
import shutil

from pathlib import Path
from collections import Counter

import numpy as np

from PIL import Image, ImageEnhance, ImageFilter
from tqdm import tqdm


BASE_DIR = Path(__file__).resolve().parent

ANNOTATIONS_FILE = BASE_DIR / "annotations.csv"
IMAGES_DIR = BASE_DIR / "images"
AUGMENTED_DIR = BASE_DIR / "augmented" / "train"
PREVIEW_DIR = BASE_DIR / "preview" / "augmentation"

OUTPUT_FILE = BASE_DIR / "annotations_augmented.csv"

SEED = 42


def load_annotations():

    with ANNOTATIONS_FILE.open(
        "r", encoding="utf-8"
    ) as file:

        return list(csv.DictReader(file))


def augment_image(source_path, output_path, seed):

    rng = np.random.default_rng(seed)

    output_path.parent.mkdir(
        parents=True, exist_ok=True
    )

    with Image.open(source_path) as source:

        image = source.convert("L")

    # 1. Rotation
    angle = float(rng.uniform(-3, 3))

    image = image.rotate(
        angle,
        resample=Image.Resampling.BICUBIC,
        expand=True,
        fillcolor=255
    )

    # 2. Scaling
    scale = float(rng.uniform(0.85, 1.15))

    width, height = image.size

    image = image.resize(
        (
            max(1, int(width * scale)),
            max(1, int(height * scale))
        ),
        Image.Resampling.LANCZOS
    )

    # 3. Brightness
    image = ImageEnhance.Brightness(image).enhance(
        float(rng.uniform(0.90, 1.05))
    )

    # 4. Contrast
    image = ImageEnhance.Contrast(image).enhance(
        float(rng.uniform(0.85, 1.15))
    )

    # 5. Gaussian blur
    image = image.filter(
        ImageFilter.GaussianBlur(
            radius=float(rng.uniform(0.15, 0.60))
        )
    )

    # 6. Gaussian noise
    pixels = np.asarray(
        image, dtype=np.float32
    )

    noise = rng.normal(
        0,
        rng.uniform(2, 6),
        size=pixels.shape
    )

    pixels = np.clip(
        pixels + noise, 0, 255
    ).astype(np.uint8)

    image = Image.fromarray(pixels).convert("RGB")

    image.save(output_path)


def generate_preview(dataset):

    PREVIEW_DIR.mkdir(parents=True, exist_ok=True)

    categories = set()

    for index, sample in enumerate(dataset):

        if sample["split"] != "train":
            continue

        category = sample["category"]

        if category in categories:
            continue

        source = (
            IMAGES_DIR / "train"
            / f"{sample['id']}.png"
        )

        original = (
            PREVIEW_DIR
            / f"{sample['id']}_original.png"
        )

        augmented = (
            PREVIEW_DIR
            / f"{sample['id']}_augmented.png"
        )

        shutil.copyfile(source, original)

        augment_image(
            source,
            augmented,
            SEED + index
        )

        categories.add(category)

        print(f"[OK] {category}: original + augmented")

    print(f"\nOutput: {PREVIEW_DIR}")


def generate_dataset(dataset):

    manifest = []

    for index, sample in enumerate(
        tqdm(dataset, desc="Augmenting training images")
    ):

        source = (
            IMAGES_DIR
            / sample["split"]
            / f"{sample['id']}.png"
        )

        # Keep original image
        manifest.append({
            **sample,
            "image_path": source.relative_to(
                BASE_DIR
            ).as_posix(),
            "source_id": sample["id"],
            "augmented": False
        })

        # Augment only training data
        if sample["split"] != "train":
            continue

        augmented_id = f"{sample['id']}_aug1"

        output_path = (
            AUGMENTED_DIR / f"{augmented_id}.png"
        )

        augment_image(
            source,
            output_path,
            SEED + index
        )

        manifest.append({
            **sample,
            "id": augmented_id,
            "image_path": output_path.relative_to(
                BASE_DIR
            ).as_posix(),
            "source_id": sample["id"],
            "augmented": True
        })

    # Validate final dataset
    counts = Counter(
        row["split"] for row in manifest
    )

    assert len(manifest) == 9000

    assert counts == {
        "train": 8000,
        "validation": 500,
        "test": 500
    }

    assert all(
        row["split"] == "train"
        for row in manifest
        if row["augmented"]
    )

    assert all(
        (BASE_DIR / row["image_path"]).is_file()
        for row in manifest
    )

    # Export augmented manifest
    with OUTPUT_FILE.open(
        "w", encoding="utf-8", newline=""
    ) as file:

        writer = csv.DictWriter(
            file,
            fieldnames=[
                "id",
                "category",
                "latex",
                "split",
                "image_path",
                "source_id",
                "augmented"
            ]
        )

        writer.writeheader()
        writer.writerows(manifest)

    print("\n========== AUGMENTATION SUMMARY ==========")

    print("Original images: 5000")
    print("Augmented images: 4000")
    print(f"Total images: {len(manifest)}")

    for split, count in counts.items():
        print(f"{split.capitalize()}: {count}")

    print("[PASS] Image paths verified")
    print("[PASS] Dataset split verified")
    print("[PASS] Training-only augmentation")

    print(f"Output: {OUTPUT_FILE}")


if __name__ == "__main__":

    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--preview",
        action="store_true"
    )

    args = parser.parse_args()

    dataset = load_annotations()

    if args.preview:
        generate_preview(dataset)
    else:
        generate_dataset(dataset)