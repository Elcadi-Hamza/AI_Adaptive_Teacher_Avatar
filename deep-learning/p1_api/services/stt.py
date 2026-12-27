from io import BytesIO
from threading import Lock
from time import perf_counter

from faster_whisper import WhisperModel
from faster_whisper.audio import decode_audio
from av.error import FFmpegError

import os


class InvalidAudioError(ValueError):
    pass


class STTService:

    def __init__(self):
        self.model = None
        self.lock = Lock()
        self.beam_size = int(
            os.getenv("STT_BEAM_SIZE", "5")
        )
        if not 1 <= self.beam_size <= 10:
            raise ValueError("Invalid STT beam size")

    def transcribe(self, audio_bytes: bytes) -> dict:

        start = perf_counter()

        try:
            audio = decode_audio(BytesIO(audio_bytes))
        except (FFmpegError, ValueError, OSError) as exc:
            raise InvalidAudioError("Invalid audio file") from exc

        duration = len(audio) / 16000

        if duration == 0 or duration > 120:
            raise InvalidAudioError("Audio must be between 0 and 120 seconds")

        # TEMPORAIRE : pour écouter ce que P1 reçoit
        with open("dernier_audio.webm", "wb") as f:
            f.write(audio_bytes)

        decoding_time = perf_counter() - start

        with self.lock:

            # Load the model only once
            if self.model is None:
                print("Loading Faster-Whisper model...", flush=True)

                self.model = WhisperModel(
                    os.getenv("STT_MODEL", "small"),
                    device="cpu",
                    compute_type="int8",
                    cpu_threads=4
                )

            start = perf_counter()

            segments, info = self.model.transcribe(
                audio,
                language="fr",
                beam_size=self.beam_size,
                vad_filter=False,
                condition_on_previous_text=False
            )

            text = " ".join(
                segment.text.strip()
                for segment in segments
            ).strip()

            inference_time = (
                decoding_time + perf_counter() - start
            )

        peak = float(abs(audio).max())
        print(f"[STT] duree={duration:.2f}s peak={peak:.4f} texte={text!r}", flush=True)

        return {
            "text": text,
            "language": info.language,
            "audio_duration_s": round(duration, 3),
            "inference_time_s": round(inference_time, 3),
            "real_time_factor": round(
                inference_time / duration, 3
            )
        }


stt_service = STTService()