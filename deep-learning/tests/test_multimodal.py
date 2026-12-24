import json
import wave
import requests
import tempfile

from io import BytesIO
from pathlib import Path
from time import perf_counter


BASE_URL = "http://127.0.0.1:8001"

BASE_DIR = Path(__file__).resolve().parents[1]
POC_DIR = BASE_DIR / "poc"
RESULTS_DIR = BASE_DIR / "evaluation" / "results"

IMAGE_PATH = POC_DIR / "samples" / "equation_01.png"
AUDIO_PATH = POC_DIR / "audio_samples" / "question_01.m4a"

EXPECTED_LATEX = "2x^{2}+5x-3=0"

OUTPUT_AUDIO = (
    Path(tempfile.gettempdir()) / "multimodal_teacher_response.wav"
)

# Mock response: simulates the future P2 Teacher Agent
TEACHER_RESPONSE = (
    "Pour résoudre cette équation du second degré, "
    "calculons le discriminant. "
    "Le discriminant vaut quarante-neuf. "
    "Nous obtenons deux solutions : "
    "moins trois et un demi."
)


def test_multimodal():

    start = perf_counter()

    with requests.Session() as session:

        # 1. Health check
        response = session.get(f"{BASE_URL}/health", timeout=10)
        response.raise_for_status()

        assert response.json()["status"] == "online"

        print("[PASS] API available")

        # 2. Image perception
        with IMAGE_PATH.open("rb") as image:

            response = session.post(
                f"{BASE_URL}/api/perception/ocr",
                files={"file": image},
                timeout=180
            )

        response.raise_for_status()

        ocr = response.json()

        assert ocr["latex"] == EXPECTED_LATEX

        print(f"[PASS] OCR: {ocr['latex']}")

        # 3. Speech perception
        with AUDIO_PATH.open("rb") as audio:

            response = session.post(
                f"{BASE_URL}/api/speech/stt",
                files={"file": audio},
                timeout=180
            )

        response.raise_for_status()

        stt = response.json()

        assert stt["language"] == "fr"
        assert "équation" in stt["text"].lower()

        print(f"[PASS] STT: {stt['text']}")

        # 4. Multimodal context
        context = {
            "equation": ocr["latex"],
            "question": stt["text"],
            "language": stt["language"]
        }

        print("[PASS] Multimodal context constructed")

        # 5. Simulated teacher response
        response = session.post(
            f"{BASE_URL}/api/speech/tts",
            json={"text": TEACHER_RESPONSE},
            timeout=180
        )

        response.raise_for_status()

        with wave.open(BytesIO(response.content), "rb") as audio:

            assert audio.getnframes() > 0
            assert audio.getframerate() == 22050

            duration = (
                audio.getnframes() / audio.getframerate()
            )

        OUTPUT_AUDIO.write_bytes(response.content)

        synthesis_time = float(
            response.headers["X-Synthesis-Time"]
        )

        print("[PASS] TTS: Valid teacher audio")

    total_time = perf_counter() - start

    result = {
        "scenario": "Equation image and student voice question",
        "response_type": "mock_teacher_response",
        "context": context,
        "teacher_response": TEACHER_RESPONSE,
        "ocr_time_s": ocr["inference_time_s"],
        "stt_time_s": stt["inference_time_s"],
        "tts_time_s": synthesis_time,
        "output_audio_duration_s": round(duration, 3),
        "total_latency_s": round(total_time, 3),
        "status": "PASS"
    }

    RESULTS_DIR.mkdir(parents=True, exist_ok=True)

    output = RESULTS_DIR / "multimodal_test_results.json"

    output.write_text(
        json.dumps(result, indent=4, ensure_ascii=False),
        encoding="utf-8"
    )

    print("\n========== MULTIMODAL SUMMARY ==========")
    print(f"OCR time: {ocr['inference_time_s']}s")
    print(f"STT time: {stt['inference_time_s']}s")
    print(f"TTS time: {synthesis_time}s")
    print(f"Total latency: {total_time:.3f}s")
    print(f"Output audio: {OUTPUT_AUDIO}")
    print(f"Results saved to: {output}")
    print("\nMULTIMODAL TEST PASSED")


if __name__ == "__main__":
    test_multimodal()