import wave
from pathlib import Path
from time import perf_counter

try:
    from piper_tts import PiperVoice
except ImportError:
    from piper import PiperVoice


BASE_DIR = Path(__file__).resolve().parent

MODEL_PATH = (
    BASE_DIR.parent / "models" / "piper"
    / "fr_FR-siwis-medium.onnx"
)

OUTPUT_DIR = BASE_DIR / "audio_outputs"
OUTPUT_DIR.mkdir(exist_ok=True)

OUTPUT_PATH = OUTPUT_DIR / "teacher_response.wav"

TEXT = (
    "Bonjour ! Pour résoudre cette équation, "
    "commençons par isoler l'inconnue. "
    "Ensuite, nous allons vérifier la solution."
)

print("Device: CPU")
print("Model: fr_FR-siwis-medium")
print("Loading model...")

start = perf_counter()

voice = PiperVoice.load(str(MODEL_PATH))

print(f"Loading time: {perf_counter() - start:.2f}s")

print("Generating speech...")

start = perf_counter()

with wave.open(str(OUTPUT_PATH), "wb") as wav_file:
    voice.synthesize_wav(TEXT, wav_file)

duration = perf_counter() - start

with wave.open(str(OUTPUT_PATH), "rb") as wav_file:
    sample_rate = wav_file.getframerate()
    audio_duration = wav_file.getnframes() / sample_rate

print("-" * 50)
print(f"Input text: {TEXT}")
print(f"Output: {OUTPUT_PATH.name}")
print(f"Sample rate: {sample_rate} Hz")
print(f"Audio duration: {audio_duration:.2f}s")
print(f"Synthesis time: {duration:.2f}s")
print(f"Real-time factor: {duration / audio_duration:.2f}")
print("-" * 50)