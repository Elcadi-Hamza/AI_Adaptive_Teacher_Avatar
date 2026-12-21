"""Paired external OCR evaluation for the three P1 Pix2Tex configurations."""

import argparse
import csv
from collections import Counter
from pathlib import Path
from time import perf_counter

from PIL import Image, ImageOps


BASE_DIR = Path(__file__).resolve().parents[1]
MODALITIES = ("digital", "photographed", "handwritten")
CATEGORIES = ("linear", "quadratic", "fraction", "radical")
EXTENSIONS = {".png", ".jpg", ".jpeg", ".webp", ".bmp"}
SEED = 42


def load_samples(dataset_dir):
    """Validate the manifest and require exactly one image per ID and modality."""
    with (dataset_dir / "equations.csv").open(
        encoding="utf-8-sig", newline=""
    ) as file:
        reader = csv.DictReader(file)
        if not {"id", "category", "latex"}.issubset(reader.fieldnames or []):
            raise ValueError("equations.csv must have id, category, latex columns")
        equations = list(reader)

    ids = [row["id"].strip() for row in equations]
    expected_ids = {
        f"{category}_{i:02d}" for category in CATEGORIES for i in (1, 2)
    }
    if len(ids) != 8 or set(ids) != expected_ids:
        raise ValueError("Expected eight unique equation IDs (two per category)")
    for row in equations:
        if row["category"] not in CATEGORIES:
            raise ValueError(f"Unknown category: {row['category']}")
        if not row["id"].startswith(row["category"] + "_"):
            raise ValueError(f"Mismatched category: {row['id']}")
        if not row["latex"].strip():
            raise ValueError(f"Empty LaTeX reference: {row['id']}")

    samples = []
    for modality in MODALITIES:
        folder = dataset_dir / "images" / modality
        if not folder.is_dir():
            raise ValueError(f"Missing folder: {folder}")

        images = {}
        for path in sorted(folder.iterdir()):
            if path.is_file() and path.suffix.lower() in EXTENSIONS:
                if path.stem in images:
                    raise ValueError(
                        f"Duplicate image for {modality}/{path.stem}"
                    )
                images[path.stem] = path

        missing = expected_ids - set(images)
        extra = set(images) - expected_ids
        if missing or extra:
            raise ValueError(
                f"{modality}: missing={sorted(missing)}, extra={sorted(extra)}"
            )

        for row in equations:
            path = images[row["id"]]
            with Image.open(path) as image:
                image.verify()
            samples.append({
                "id": row["id"],
                "category": row["category"],
                "modality": modality,
                "latex": row["latex"],
                "path": path,
            })

    print("\n========== EXTERNAL DATASET ==========")
    counts = Counter(sample["modality"] for sample in samples)
    for modality in MODALITIES:
        print(f"[PASS] {modality}: {counts[modality]} images")
    print(f"[PASS] Total: {len(samples)} images")
    print("[PASS] Image-label correspondence (filenames)")
    return samples


def evaluate(samples, checkpoint, max_tokens, temperature):
    # Lazy imports allow --validate-only to work without loading any model.
    import torch
    import pix2tex.cli as pix2tex_cli
    from tqdm import tqdm

    # Reuse the exact normalization, edit distance and preprocessing already
    # used by the project's validation/test benchmark.
    from evaluate_ocr import (
        normalize_latex,
        edit_distance,
        predict_training_preprocessing,
    )

    if hasattr(pix2tex_cli, "clipboard"):
        pix2tex_cli.clipboard.copy = lambda _: None

    configurations = (
        ("baseline_standard", None, "standard"),
        ("finetuned_standard", checkpoint, "standard"),
        ("finetuned_trainprep", checkpoint, "training"),
    )
    results = []

    for label, weights_path, preprocessing in configurations:
        print(f"\n========== {label.upper()} ==========")
        torch.manual_seed(SEED)
        model = pix2tex_cli.LatexOCR()
        if weights_path is not None:
            weights = torch.load(
                weights_path,
                map_location=model.args.device,
                weights_only=True,
            )
            model.model.load_state_dict(weights)
            del weights

        model.model.eval()
        model.args.temperature = temperature
        model.model.args.max_seq_len = max_tokens
        device = torch.device(model.args.device)
        print(f"Device: {device}")
        print(f"Temperature: {temperature} | Max tokens: {max_tokens}")

        def synchronize():
            if device.type == "cuda":
                torch.cuda.synchronize(device)

        def predict(image):
            with torch.inference_mode():
                if preprocessing == "training":
                    return predict_training_preprocessing(model, image)
                return model(image)

        # One untimed warm-up to exclude first-call initialization.
        with Image.open(samples[0]["path"]) as image:
            predict(ImageOps.exif_transpose(image).convert("RGB"))
            synchronize()

        for index, sample in enumerate(tqdm(samples, desc=label)):
            torch.manual_seed(SEED + index)
            # File loading and RGB conversion excluded from inference time.
            with Image.open(sample["path"]) as image:
                rgb_image = ImageOps.exif_transpose(image).convert("RGB")
            synchronize()
            start = perf_counter()
            prediction = predict(rgb_image)
            synchronize()
            elapsed = perf_counter() - start

            expected = normalize_latex(sample["latex"])
            predicted = normalize_latex(prediction)
            results.append({
                "configuration": label,
                "id": sample["id"],
                "category": sample["category"],
                "modality": sample["modality"],
                "image": sample["path"].name,
                "expected": sample["latex"],
                "prediction": prediction,
                "correct": int(expected == predicted),
                "edit_distance": edit_distance(expected, predicted),
                "reference_length": len(expected),
                "inference_time_s": round(elapsed, 6),
                "temperature": temperature,
                "max_tokens": max_tokens,
            })

        del model
        if device.type == "cuda":
            torch.cuda.empty_cache()

    return results


def summarize(results):
    summary = []
    configurations = list(dict.fromkeys(
        row["configuration"] for row in results
    ))
    for configuration in configurations:
        rows = [r for r in results if r["configuration"] == configuration]
        groups = [("global", "all", rows)]
        for key, values in (
            ("modality", MODALITIES),
            ("category", CATEGORIES),
        ):
            groups.extend(
                (key, value, [row for row in rows if row[key] == value])
                for value in values
            )

        print(f"\n========== {configuration.upper()} ==========")
        for group_type, group, selected in groups:
            total = len(selected)
            correct = sum(row["correct"] for row in selected)
            edits = sum(row["edit_distance"] for row in selected)
            characters = sum(row["reference_length"] for row in selected)
            accuracy = 100 * correct / total
            cer = 100 * edits / characters
            latency = sum(row["inference_time_s"] for row in selected) / total
            print(
                f"{group:>14}: {correct:2}/{total:<2} | "
                f"Exact Match: {accuracy:6.2f}% | "
                f"CER: {cer:6.2f}% | Avg: {latency:.3f}s"
            )
            summary.append({
                "configuration": configuration,
                "group_type": group_type,
                "group": group,
                "samples": total,
                "correct": correct,
                "exact_match_pct": round(accuracy, 4),
                "cer_pct": round(cer, 4),
                "mean_inference_s": round(latency, 6),
            })
    return summary


def write_csv(path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--dataset-dir", type=Path,
        default=BASE_DIR / "evaluation" / "real_world",
    )
    parser.add_argument(
        "--checkpoint", type=Path,
        default=BASE_DIR / "models" / "pix2tex" / "pix2tex_finetuned_best.pth",
    )
    parser.add_argument(
        "--output-dir", type=Path,
        default=BASE_DIR / "evaluation" / "results",
    )
    parser.add_argument("--max-tokens", type=int, default=64)
    parser.add_argument("--temperature", type=float, default=0.25)
    parser.add_argument("--validate-only", action="store_true")
    args = parser.parse_args()

    samples = load_samples(args.dataset_dir)
    if args.validate_only:
        return

    if not args.checkpoint.is_file():
        parser.error(f"Checkpoint not found: {args.checkpoint}")
    # Detect an unhydrated Git LFS pointer before loading the checkpoint.
    with args.checkpoint.open("rb") as file:
        if file.read(100).startswith(b"version https://git-lfs.github.com/spec/v1"):
            parser.error("Checkpoint is a Git LFS pointer. Run git lfs pull.")
    if args.max_tokens < 32:
        parser.error("--max-tokens must be at least 32")
    if args.temperature <= 0:
        parser.error("--temperature must be positive")

    results = evaluate(
        samples, args.checkpoint, args.max_tokens, args.temperature
    )
    assert len(results) == len(samples) * 3
    summary = summarize(results)
    predictions_file = args.output_dir / "real_world_predictions.csv"
    summary_file = args.output_dir / "real_world_summary.csv"
    write_csv(predictions_file, results)
    write_csv(summary_file, summary)
    print("\n[PASS] External OCR evaluation completed")
    print(f"Predictions: {predictions_file}")
    print(f"Summary: {summary_file}")


if __name__ == "__main__":
    main()
