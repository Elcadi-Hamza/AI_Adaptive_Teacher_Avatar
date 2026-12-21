import re

from transformers import TrOCRProcessor
from optimum.onnxruntime import ORTModelForVision2Seq


class Pix2TextBackend:

    MODEL_ID = "breezedeus/pix2text-mfr-1.5"

    def __init__(self):

        print("Loading Pix2Text-MFR...")

        self.processor = TrOCRProcessor.from_pretrained(
            self.MODEL_ID
        )

        self.model = ORTModelForVision2Seq.from_pretrained(
            self.MODEL_ID,
            use_cache=False,
            provider="CPUExecutionProvider"
        )

    def predict(self, image, max_tokens=64):

        pixel_values = self.processor(
            images=image,
            return_tensors="pt"
        ).pixel_values

        generated_ids = self.model.generate(
            pixel_values,
            max_new_tokens=max_tokens,
            do_sample=False
        )

        latex = self.processor.batch_decode(
            generated_ids,
            skip_special_tokens=True
        )[0]

        # Remove token spacing while preserving LaTeX
        # command boundaries.
        latex = re.sub(
            r"(\\[A-Za-z]+)\s+(?=[A-Za-z])|\s+",
            lambda match: match.group(1) + " "
            if match.group(1) else "",
            latex.strip()
        )

        return latex