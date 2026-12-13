from pathlib import Path
from time import perf_counter

from faster_whisper import WhisperModel


AUDIO_PATH = Path(__file__).parent / "audio_samples" / "question_01.m4a"

MODEL_SIZE = "base"

print("Device: CPU")
print(f"Model: {MODEL_SIZE}")
print("Loading model...")

start = perf_counter()

model = WhisperModel(
    MODEL_SIZE,
    device="cpu",
    compute_type="int8",
    cpu_threads=4
)

print(f"Loading time: {perf_counter() - start:.2f}s")

print("Transcribing audio...")

start = perf_counter()

segments, info = model.transcribe(
    str(AUDIO_PATH),
    language="fr",
    beam_size=5
)

transcription = " ".join(
    segment.text.strip() for segment in segments
)

duration = perf_counter() - start

print("-" * 50)
print(f"Language: {info.language}")
print(f"Audio duration: {info.duration:.2f}s")
print(f"Transcription: {transcription}")
print(f"Inference time: {duration:.2f}s")
print(f"Real-time factor: {duration / info.duration:.2f}")
print("-" * 50)