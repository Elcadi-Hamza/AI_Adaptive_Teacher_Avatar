"""Clean single-equation images, with stronger handling of screen photographs."""

from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter, ImageOps
from scipy import ndimage


BASE_DIR = Path(__file__).resolve().parent
DATASET_DIR = BASE_DIR / "real_world"
PREVIEW_DIR = DATASET_DIR / "preview_cleaned_v2"


def otsu_threshold(gray):
    """Compute an Otsu threshold without relying on OpenCV."""
    hist = np.bincount(gray.ravel(), minlength=256).astype(float)
    count_left = np.cumsum(hist)
    sum_left = np.cumsum(hist * np.arange(256))
    total = count_left[-1]
    count_right = total - count_left
    valid = (count_left > 0) & (count_right > 0)
    score = np.zeros(256)
    score[valid] = (
        (sum_left[-1] * count_left[valid] - sum_left[valid] * total) ** 2
        / (count_left[valid] * count_right[valid])
    )
    return int(np.argmax(score))


def preprocess_image(image):
    """Return a black-on-white crop; keep the original input unchanged."""
    gray = ImageOps.exif_transpose(image).convert("L")
    large_input = max(gray.size) > 1000
    gray.thumbnail((1000, 1000), Image.Resampling.LANCZOS)

    # Suppress screen pixel grids and fine noise before thresholding.
    if large_input:
        gray = gray.filter(ImageFilter.GaussianBlur(radius=1.1))

    array = np.asarray(gray, dtype=np.float32)

    # Estimate local illumination using a morphological background model.
    background = ndimage.grey_closing(array, size=(31, 31))
    corrected = np.clip(
        255 * array / np.maximum(background, 1), 0, 255
    ).astype(np.uint8)

    # Cap the threshold: pale screen texture must remain background.
    threshold = min(otsu_threshold(corrected), 175)
    mask = corrected <= threshold

    # Remove only tiny connected components.
    labels, count = ndimage.label(mask, structure=np.ones((3, 3)))
    areas = np.bincount(labels.ravel())
    keep = areas >= (5 if large_input else 3)
    keep[0] = False
    mask = keep[labels]

    # Remove very long thin page/screen separator lines spanning almost
    # the entire frame. This is deliberately restricted to large inputs
    # with substantial vertical margins to protect ordinary fraction bars.
    height, width = mask.shape
    if large_input and height >= 0.35 * width:
        labels, count = ndimage.label(mask, structure=np.ones((3, 3)))
        for i, slices in enumerate(ndimage.find_objects(labels), 1):
            if slices is None:
                continue
            ys, xs = slices
            h = ys.stop - ys.start
            w = xs.stop - xs.start
            if w >= 0.90 * width and h <= max(3, 0.012 * height):
                mask[ys, xs] &= labels[ys, xs] != i

    # Find the dominant vertical band of mathematical ink. Join nearby
    # rows so superscripts, radicals and fraction parts stay together.
    row_counts = mask.sum(axis=1)
    occupied = np.flatnonzero(row_counts > 0)
    if occupied.size == 0:
        raise ValueError("No equation detected")

    labeled, _ = ndimage.label(mask, structure=np.ones((3, 3)))
    components = ndimage.find_objects(labeled)
    glyph_heights = [
        ys.stop - ys.start
        for ys, xs in components
        if (ys.stop - ys.start) >= 5 and (xs.stop - xs.start) >= 2
    ]
    typical_height = float(np.median(glyph_heights)) if glyph_heights else 10.0
    max_gap = max(8, round(0.8 * typical_height))
    breaks = np.flatnonzero(np.diff(occupied) > max_gap + 1) + 1
    bands = np.split(occupied, breaks)
    dominant = max(bands, key=lambda band: int(row_counts[band].sum()))
    y0, y1 = int(dominant[0]), int(dominant[-1]) + 1

    # Only drop distant vertical bands for large, spacious photographs;
    # tightly cropped formula images keep all components.
    if large_input and height >= 0.35 * width:
        mask[:y0] = False
        mask[y1:] = False

    ys, xs = np.where(mask)
    if ys.size == 0:
        raise ValueError("No equation detected after cleaning")
    cropped = mask[ys.min():ys.max()+1, xs.min():xs.max()+1]
    black_on_white = np.where(cropped, 0, 255).astype(np.uint8)
    padding = max(10, round(0.08 * cropped.shape[0]))
    final = np.pad(black_on_white, padding, constant_values=255)

    return Image.fromarray(final).convert("RGB")


def main():
    from evaluate_real_world import load_samples

    samples = load_samples(DATASET_DIR)
    for sample in samples:
        folder = PREVIEW_DIR / sample["modality"]
        folder.mkdir(parents=True, exist_ok=True)
        with Image.open(sample["path"]) as image:
            original_size = image.size
            processed = preprocess_image(image)
        processed.save(folder / f"{sample['id']}.png")
        print(
            f"[OK] {sample['modality']}/{sample['id']} "
            f"| {original_size} -> {processed.size}"
        )
    print(f"\nPreview saved to: {PREVIEW_DIR}")


if __name__ == "__main__":
    main()
