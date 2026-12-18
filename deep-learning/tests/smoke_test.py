import wave
import requests

from io import BytesIO
from pathlib import Path


BASE_URL = "http://127.0.0.1:8001"
POC_DIR = Path(__file__).resolve().parents[1] / "poc"
TIMEOUT = 180


def test_health():

    response = requests.get(
        f"{BASE_URL}/health",
        timeout=TIMEOUT
    )

    assert response.status_code == 200
    assert response.json()["status"] == "online"

    print("[PASS] Health check")


def test_ocr():

    image_path = POC_DIR / "samples" / "equation_01.png"

    with image_path.open("rb") as image:

        response = requests.post(
            f"{BASE_URL}/api/perception/ocr",
            files={"file": image},
            timeout=TIMEOUT
        )

    assert response.status_code == 200

    result = response.json()

    assert result["latex"] == "2x^{2}+5x-3=0"

    print(f"[PASS] OCR: {result['latex']}")
    print(f"       Time: {result['inference_time_s']}s")


def test_stt():

    audio_path = (
        POC_DIR / "audio_samples" / "question_01.m4a"
    )

    with audio_path.open("rb") as audio:

        response = requests.post(
            f"{BASE_URL}/api/speech/stt",
            files={"file": audio},
            timeout=TIMEOUT
        )

    assert response.status_code == 200

    result = response.json()

    assert result["text"].strip()
    assert result["language"] == "fr"
    assert "équation" in result["text"].lower()

    print(f"[PASS] STT: {result['text']}")
    print(f"       Time: {result['inference_time_s']}s")


def test_tts():

    response = requests.post(
        f"{BASE_URL}/api/speech/tts",
        json={
            "text": "Bonjour, bienvenue dans votre cours de mathématiques."
        },
        timeout=TIMEOUT
    )

    assert response.status_code == 200
    assert response.headers["Content-Type"] == "audio/wav"

    with wave.open(BytesIO(response.content), "rb") as audio:

        assert audio.getframerate() == 22050
        assert audio.getnframes() > 0

    print("[PASS] TTS: Valid WAV audio")
    print(f"       Time: {response.headers['X-Synthesis-Time']}s")


def test_error_handling():

    response = requests.post(
        f"{BASE_URL}/api/perception/ocr",
        files={"file": ("invalid.png", b"invalid")},
        timeout=TIMEOUT
    )

    assert response.status_code == 400

    response = requests.post(
        f"{BASE_URL}/api/speech/stt",
        files={"file": ("invalid.wav", b"invalid")},
        timeout=TIMEOUT
    )

    assert response.status_code == 400

    response = requests.post(
        f"{BASE_URL}/api/speech/tts",
        json={"text": ""},
        timeout=TIMEOUT
    )

    assert response.status_code == 422

    print("[PASS] Error handling")


if __name__ == "__main__":

    print("=" * 50)
    print("P1 - MVP API Integration Tests")
    print("=" * 50)

    test_health()
    test_ocr()
    test_stt()
    test_tts()
    test_error_handling()

    print("=" * 50)
    print("ALL TESTS PASSED")
    print("=" * 50)