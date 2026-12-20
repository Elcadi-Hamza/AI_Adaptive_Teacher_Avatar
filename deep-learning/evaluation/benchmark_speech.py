import argparse
import csv
import statistics
import wave
import requests

from io import BytesIO
from pathlib import Path
from time import perf_counter


BASE_URL = "http://127.0.0.1:8001"

BASE_DIR = Path(__file__).resolve().parents[1]
RESULTS_DIR = BASE_DIR / "evaluation" / "results"

AUDIO_PATH = (
    BASE_DIR / "poc" / "audio_samples" / "question_01.m4a"
)

TEXT = (
    "Bonjour ! Pour résoudre cette équation, "
    "commençons par isoler l'inconnue. "
    "Ensuite, nous allons vérifier la solution."
)


def benchmark_stt(session):

    with AUDIO_PATH.open("rb") as audio:

        start = perf_counter()

        response = session.post(
            f"{BASE_URL}/api/speech/stt",
            files={"file": audio},
            timeout=180
        )

        latency = perf_counter() - start

    response.raise_for_status()
    data = response.json()

    assert data["text"].strip()
    assert data["language"] == "fr"

    return {
        "service": "STT",
        "latency_s": round(latency, 3),
        "inference_s": data["inference_time_s"],
        "audio_duration_s": data["audio_duration_s"],
        "rtf": data["real_time_factor"],
        "text": data["text"]
    }


def benchmark_tts(session):

    start = perf_counter()

    response = session.post(
        f"{BASE_URL}/api/speech/tts",
        json={"text": TEXT},
        timeout=180
    )

    latency = perf_counter() - start

    response.raise_for_status()

    with wave.open(BytesIO(response.content), "rb") as audio:

        assert audio.getnframes() > 0

        duration = (
            audio.getnframes() / audio.getframerate()
        )

    synthesis = float(
        response.headers["X-Synthesis-Time"]
    )

    return {
        "service": "TTS",
        "latency_s": round(latency, 3),
        "inference_s": synthesis,
        "audio_duration_s": round(duration, 3),
        "rtf": round(synthesis / duration, 3),
        "text": TEXT
    }


def print_summary(results, service):

    group = [
        row for row in results
        if row["service"] == service
        and row["phase"] == "warm"
    ]

    latencies = [row["latency_s"] for row in group]
    inference = [row["inference_s"] for row in group]
    rtfs = [row["rtf"] for row in group]

    print(f"\n--- {service} WARM SUMMARY ---")

    print(f"Runs: {len(group)}")
    print(f"Mean latency: {statistics.mean(latencies):.3f}s")
    print(f"Median latency: {statistics.median(latencies):.3f}s")
    print(f"Min latency: {min(latencies):.3f}s")
    print(f"Max latency: {max(latencies):.3f}s")
    print(f"Mean inference: {statistics.mean(inference):.3f}s")
    print(f"Mean RTF: {statistics.mean(rtfs):.3f}")


if __name__ == "__main__":

    parser = argparse.ArgumentParser()

    parser.add_argument("--runs", type=int, default=5)
    parser.add_argument("--label", default="baseline")

    args = parser.parse_args()

    if args.runs < 1:
        parser.error("--runs must be positive")

    results = []

    print("=" * 50)
    print("P1 - Speech Performance Benchmark")
    print("=" * 50)

    with requests.Session() as session:

        for service, benchmark in [
            ("STT", benchmark_stt),
            ("TTS", benchmark_tts)
        ]:

            for index in range(args.runs + 1):

                phase = "cold" if index == 0 else "warm"

                row = benchmark(session)

                row["phase"] = phase
                row["run"] = index

                results.append(row)

                print(
                    f"[{service} - {phase} {index}] "
                    f"Latency: {row['latency_s']}s | "
                    f"Inference: {row['inference_s']}s | "
                    f"RTF: {row['rtf']}"
                )

            print_summary(results, service)

    RESULTS_DIR.mkdir(parents=True, exist_ok=True)

    output = RESULTS_DIR / (
        f"speech_benchmark_{args.label}.csv"
    )

    with output.open(
        "w", encoding="utf-8", newline=""
    ) as file:

        writer = csv.DictWriter(
            file,
            fieldnames=list(results[0].keys())
        )

        writer.writeheader()
        writer.writerows(results)

    print(f"\nResults saved to: {output}")