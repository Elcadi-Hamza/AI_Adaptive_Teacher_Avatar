from io import BytesIO
from threading import Lock
from time import perf_counter

from PIL import Image
from pix2tex.cli import LatexOCR

import os
import torch

from pathlib import Path

from p1_api.services.ocr_preprocessing import (
    predict_training_preprocessing
)


class InvalidImageError(ValueError):
    pass
class OCRModelUnavailableError(RuntimeError):
    pass


class OCRService:

    def __init__(self):
        self.model = None
        self.lock = Lock()
        self.preprocess = "standard"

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
                self.model = self.load_model()

            start = perf_counter()

            with torch.inference_mode():

                if self.preprocess == "training":

                    latex = predict_training_preprocessing(
                        self.model, image
                    )

                else:

                    latex = self.model(image)

            inference_time = perf_counter() - start

        return {
            "latex": latex,
            "inference_time_s": round(inference_time, 3)
        }

    def load_model(self):

        checkpoint = os.getenv("OCR_CHECKPOINT")

        try:
            preprocess = os.getenv(
                "OCR_PREPROCESS", "standard"
            ).strip().lower()

            if preprocess not in {"standard", "training"}:
                raise ValueError("Invalid OCR preprocessing mode")

            if preprocess == "training" and not checkpoint:
                raise ValueError(
                    "Training-aligned preprocessing requires a checkpoint"
                )

            model = LatexOCR()

            if checkpoint:

                checkpoint_path = Path(
                    checkpoint
                ).resolve()

                if not checkpoint_path.is_file():

                    raise FileNotFoundError(
                        "OCR checkpoint not found"
                    )

                weights = torch.load(
                    checkpoint_path,
                    map_location=model.args.device,
                    weights_only=True
                )

                model.model.load_state_dict(weights)
                model.model.eval()

                print("Using fine-tuned Pix2Tex")

            else:

                print("Using pretrained Pix2Tex")

            max_tokens = int(
                os.getenv("OCR_MAX_TOKENS", "64")
            )

            if not 1 <= max_tokens <= 512:
                raise ValueError("Invalid OCR token limit")

            model.model.args.max_seq_len = max_tokens
            self.preprocess = preprocess

            print(f"OCR preprocessing: {self.preprocess}")

            return model

        except (OSError, RuntimeError, ValueError) as exc:

            raise OCRModelUnavailableError(
                "Unable to load OCR model"
            ) from exc


ocr_service = OCRService()