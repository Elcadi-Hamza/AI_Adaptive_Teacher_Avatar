from io import BytesIO
from threading import Lock
from time import perf_counter

from PIL import Image
from pix2tex.cli import LatexOCR


class InvalidImageError(ValueError):
    pass


class OCRService:

    def __init__(self):
        self.model = None
        self.lock = Lock()

    def recognize(self, image_bytes: bytes) -> dict:

        # Validate and preprocess the uploaded image
        try:
            with Image.open(BytesIO(image_bytes)) as source:

                if source.width * source.height > 10_000_000:
                    raise InvalidImageError("Image resolution is too large")

                image = source.convert("RGB")

        except (OSError, ValueError) as exc:
            raise InvalidImageError("Invalid or unsupported image") from exc

        with self.lock:

            # Load the model only once
            if self.model is None:
                print("Loading Pix2Tex model...")
                self.model = LatexOCR()

            start = perf_counter()

            latex = self.model(image)

            inference_time = perf_counter() - start

        return {
            "latex": latex,
            "inference_time_s": round(inference_time, 3)
        }


ocr_service = OCRService()