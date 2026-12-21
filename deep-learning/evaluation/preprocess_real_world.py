from pathlib import Path

import cv2
import numpy as np

from PIL import Image, ImageOps
from evaluate_real_world import load_samples


BASE_DIR = Path(__file__).resolve().parent
DATASET_DIR = BASE_DIR / "real_world"
PREVIEW_DIR = DATASET_DIR / "preview_cleaned"


def preprocess_image(image):

    # 1. Correct camera orientation and convert to grayscale
    image = ImageOps.exif_transpose(image).convert("L")

    image.thumbnail((1600, 1600), Image.Resampling.LANCZOS)

    gray = np.array(image)

    # 2. Reduce uneven illumination
    kernel = cv2.getStructuringElement(
        cv2.MORPH_ELLIPSE, (31, 31)
    )

    background = cv2.morphologyEx(
        gray, cv2.MORPH_CLOSE, kernel
    )

    corrected = cv2.divide(
        gray,
        np.maximum(background, 1),
        scale=255
    )

    # 3. Otsu binarization
    _, mask = cv2.threshold(
        corrected,
        0,
        255,
        cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU
    )

    # 4. Remove very small noise components
    count, labels, stats, _ = cv2.connectedComponentsWithStats(
        mask, connectivity=8
    )

    cleaned = np.zeros_like(mask)

    for i in range(1, count):

        area = stats[i, cv2.CC_STAT_AREA]

        if area >= 3:
            cleaned[labels == i] = 255

    # 5. Crop around the equation
    points = cv2.findNonZero(cleaned)

    if points is None:
        raise ValueError("No equation detected")

    x, y, w, h = cv2.boundingRect(points)

    cropped = cleaned[y:y+h, x:x+w]

    # 6. Restore black text on a white background
    cropped = cv2.bitwise_not(cropped)

    # 7. Add consistent margins
    padding = max(10, round(h * 0.08))

    final = cv2.copyMakeBorder(
        cropped,
        padding, padding,
        padding, padding,
        cv2.BORDER_CONSTANT,
        value=255
    )

    return Image.fromarray(final).convert("RGB")


def main():

    samples = load_samples(DATASET_DIR)

    for sample in samples:

        output_dir = PREVIEW_DIR / sample["modality"]
        output_dir.mkdir(parents=True, exist_ok=True)

        with Image.open(sample["path"]) as image:

            original_size = image.size
            processed = preprocess_image(image)

        processed.save(
            output_dir / f"{sample['id']}.png"
        )

        print(
            f"[OK] {sample['modality']}/{sample['id']} "
            f"| {original_size} -> {processed.size}"
        )

    print(f"\nPreview saved to: {PREVIEW_DIR}")


if __name__ == "__main__":
    main()