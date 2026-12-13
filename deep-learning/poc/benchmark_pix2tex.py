from pathlib import Path
from time import perf_counter

from PIL import Image
from pix2tex.cli import LatexOCR


SAMPLES_DIR = Path(__file__).parent / "samples"

print("Loading model...")
start = perf_counter()

model = LatexOCR()

print(f"Loading time: {perf_counter() - start:.2f}s")

durations = []

for image_path in sorted(SAMPLES_DIR.glob("equation_*.png")):
    image = Image.open(image_path).convert("RGB")

    start = perf_counter()
    latex = model(image)
    duration = perf_counter() - start

    durations.append(duration)

    print("-" * 50)
    print(f"Image: {image_path.name}")
    print(f"LaTeX: {latex}")
    print(f"Inference time: {duration:.2f}s")

if durations:
    print("\n========== SUMMARY ==========")
    print(f"Images tested: {len(durations)}")
    print(f"Average time: {sum(durations) / len(durations):.2f}s")
    print(f"Minimum time: {min(durations):.2f}s")
    print(f"Maximum time: {max(durations):.2f}s")
else:
    print("No test images found.")