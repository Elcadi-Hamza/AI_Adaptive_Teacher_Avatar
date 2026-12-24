from pathlib import Path
from time import perf_counter
from paddleocr import FormulaRecognition

IMAGE = Path(__file__).parent / "samples" / "equation_01.png"

print("Loading PP-FormulaNet_plus-S...")
start = perf_counter()

model = FormulaRecognition(
    model_name="PP-FormulaNet_plus-S",
    device="cpu"
)

print(f"Loading time: {perf_counter() - start:.3f}s")

start = perf_counter()

results = list(model.predict(
    input=str(IMAGE),
    batch_size=1
))

elapsed = perf_counter() - start

print("-" * 50)
print("Expected: 2x^{2}+5x-3=0")

for result in results:
    result.print()

print(f"Inference time: {elapsed:.3f}s")
print("-" * 50)