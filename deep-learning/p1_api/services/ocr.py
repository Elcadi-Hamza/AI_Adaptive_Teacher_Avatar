import os
import torch

from io import BytesIO
from pathlib import Path
from threading import Lock
from time import perf_counter

from PIL import Image, ImageOps


class InvalidImageError(ValueError):
    pass


class OCRModelUnavailableError(RuntimeError):
    pass


class OCRService:

    def __init__(self):

        self.model = None
        self.lock = Lock()

        self.engine = os.getenv(
            "OCR_ENGINE", "pix2tex"
        ).strip().lower()

        self.preprocess = "standard"

        self.max_tokens = int(
            os.getenv("OCR_MAX_TOKENS", "64")
        )

        if self.engine not in {"pix2tex", "pix2text", "screen2tex"}:
            raise ValueError("Invalid OCR engine")

        if not 1 <= self.max_tokens <= 512:
            raise ValueError("Invalid OCR token limit")

        print(f"OCR engine: {self.engine}")

    def recognize(self, image_bytes: bytes) -> dict:

        try:

            with Image.open(BytesIO(image_bytes)) as source:

                if source.width * source.height > 10_000_000:
                    raise InvalidImageError(
                        "Image resolution is too large"
                    )

                image = ImageOps.exif_transpose(
                    source
                ).convert("RGB")

        except (OSError, ValueError,
                Image.DecompressionBombError) as exc:

            raise InvalidImageError(
                "Invalid or unsupported image"
            ) from exc

        with self.lock:

            # Lazy loading: initialize only once
            if self.model is None:
                self.model = self.load_model()

            start = perf_counter()

            with torch.inference_mode():

                if self.engine == "screen2tex":

                    latex, truncated = self.model.predict(
                        image,
                        max_tokens=self.max_tokens
                    )

                    if truncated or not latex.strip():

                        raise InvalidImageError(
                            "No complete equation recognized. "
                            "Try a clearer image."
                        )

                elif self.engine == "pix2text":

                    latex = self.model.predict(
                        image,
                        max_tokens=self.max_tokens
                    )

                elif self.preprocess == "training":

                    from p1_api.services.ocr_preprocessing import (
                        predict_training_preprocessing
                    )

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

        try:

            # Screen2Tex backend
            if self.engine == "screen2tex":

                from p1_api.services.screen2tex_backend import (
                    load_screen2tex
                )

                try:
                    return load_screen2tex()

                except Exception as exc:
                    raise OCRModelUnavailableError(
                        "Unable to load Screen2Tex"
                    ) from exc

            # Pix2Text backend
            if self.engine == "pix2text":

                from p1_api.services.pix2text_backend import (
                    Pix2TextBackend
                )

                return Pix2TextBackend()

            # Pix2Tex backend
            from pix2tex.cli import LatexOCR

            checkpoint = os.getenv("OCR_CHECKPOINT")

            self.preprocess = os.getenv(
                "OCR_PREPROCESS", "standard"
            ).strip().lower()

            if self.preprocess not in {
                "standard", "training"
            }:
                raise ValueError("Invalid OCR preprocessing mode")

            if self.preprocess == "training" and not checkpoint:

                raise ValueError(
                    "Training preprocessing requires a checkpoint"
                )

            model = LatexOCR()

            if checkpoint:

                checkpoint_path = Path(checkpoint).resolve()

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

            model.model.args.max_seq_len = self.max_tokens

            print(f"OCR preprocessing: {self.preprocess}")

            return model

        except OCRModelUnavailableError:
            raise

        except (ImportError, OSError, RuntimeError, ValueError) as exc:

            raise OCRModelUnavailableError(
                f"Unable to load OCR engine: {self.engine}"
            ) from exc


ocr_service = OCRService()