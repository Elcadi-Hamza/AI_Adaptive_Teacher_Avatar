from pathlib import Path
from time import perf_counter

from PIL import Image
from transformers import TrOCRProcessor
from optimum.onnxruntime import ORTModelForVision2Seq


MODEL_ID = "breezedeus/pix2text-mfr-1.5"

DATASET_DIR = (
    Path(__file__).resolve().parents[1]
    / "evaluation"
    / "real_world"
    / "preview_cleaned_v2"
)

print("Loading Pix2Text-MFR...")

start = perf_counter()

processor = TrOCRProcessor.from_pretrained(MODEL_ID)

model = ORTModelForVision2Seq.from_pretrained(
    MODEL_ID,
    use_cache=False,
    provider="CPUExecutionProvider"
)

print(f"Loading time: {perf_counter() - start:.2f}s")

for modality in ["digital", "photographed", "handwritten"]:

    path = DATASET_DIR / modality / "linear_01.png"

    with Image.open(path) as image:

        image = image.convert("RGB")

        start = perf_counter()

        pixel_values = processor(
            images=image,
            return_tensors="pt"
        ).pixel_values

        generated_ids = model.generate(
            pixel_values,
            max_new_tokens=64,
            do_sample=False
        )

        prediction = processor.batch_decode(
            generated_ids,
            skip_special_tokens=True
        )[0]

        elapsed = perf_counter() - start

    print("-" * 50)
    print(f"Modality: {modality}")
    print("Expected: 17x-23=79")
    print(f"Prediction: {prediction}")
    print(f"Inference time: {elapsed:.3f}s")