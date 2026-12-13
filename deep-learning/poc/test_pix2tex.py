from pathlib import Path
from time import perf_counter

import torch
from PIL import Image
from pix2tex.cli import LatexOCR


IMAGE_PATH = Path(__file__).parent / "samples" / "equation.png"

print("Device:", "CUDA" if torch.cuda.is_available() else "CPU")

# Load pretrained model
print("Loading model...")
start = perf_counter()

model = LatexOCR()

print(f"Loading time: {perf_counter() - start:.2f}s")

# Load image
image = Image.open(IMAGE_PATH).convert("RGB")

# Run inference
print("Recognizing equation...")
start = perf_counter()

latex = model(image)

# Display results
print("-" * 40)
print(f"LaTeX: {latex}")
print(f"Inference time: {perf_counter() - start:.2f}s")
print("-" * 40)