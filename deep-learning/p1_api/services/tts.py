import wave
from io import BytesIO
from pathlib import Path
from threading import Lock
from time import perf_counter

try:
    from piper_tts import PiperVoice
except ImportError:
    from piper import PiperVoice


MODEL_PATH = (
    Path(__file__).resolve().parents[2]
    / "models"
    / "piper"
    / "fr_FR-siwis-medium.onnx"
)


class TTSService:

    def __init__(self):
        self.voice = None
        self.lock = Lock()

    def synthesize(self, text: str) -> tuple:

        with self.lock:

            # Load the model only once
            if self.voice is None:

                if not MODEL_PATH.is_file():
                    raise FileNotFoundError(
                        "Piper model not found"
                    )

                print("Loading Piper model...")

                self.voice = PiperVoice.load(
                    str(MODEL_PATH)
                )

            start = perf_counter()

            # Generate audio in memory
            audio_buffer = BytesIO()

            with wave.open(audio_buffer, "wb") as wav_file:
                self.voice.synthesize_wav(text, wav_file)

            synthesis_time = perf_counter() - start

            audio_bytes = audio_buffer.getvalue()

        # Extract audio metadata
        with wave.open(BytesIO(audio_bytes), "rb") as wav_file:

            sample_rate = wav_file.getframerate()

            audio_duration = (
                wav_file.getnframes() / sample_rate
            )

        metadata = {
            "sample_rate": sample_rate,
            "audio_duration_s": round(audio_duration, 3),
            "synthesis_time_s": round(synthesis_time, 3)
        }

        return audio_bytes, metadata


tts_service = TTSService()