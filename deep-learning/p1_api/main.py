from fastapi import FastAPI, UploadFile, File, HTTPException

from p1_api.services.ocr import (
    ocr_service,
    InvalidImageError,
    OCRModelUnavailableError
)
from p1_api.services.stt import stt_service, InvalidAudioError
from fastapi.responses import Response
from pydantic import BaseModel, Field
from p1_api.services.tts import tts_service


app = FastAPI(
    title="P1 — Perception & Speech API",
    version="1.0.0"
)

MAX_IMAGE_SIZE = 5 * 1024 * 1024


@app.get("/health")
def health_check():

    return {
        "status": "online",
        "service": "p1-perception"
    }


@app.post("/api/perception/ocr")
def recognize_equation(file: UploadFile = File(...)):

    image_bytes = file.file.read(MAX_IMAGE_SIZE + 1)

    if len(image_bytes) > MAX_IMAGE_SIZE:
        raise HTTPException(
            status_code=413,
            detail="Image exceeds the 5 MB limit"
        )

    try:
        return ocr_service.recognize(image_bytes)
    except OCRModelUnavailableError as exc:
        raise HTTPException(
            status_code=503,
            detail=str(exc)
        ) from exc
    except InvalidImageError as exc:
        raise HTTPException(
            status_code=400,
            detail=str(exc)
        ) from exc

MAX_AUDIO_SIZE = 15 * 1024 * 1024


@app.post("/api/speech/stt")
def transcribe_audio(file: UploadFile = File(...)):

    audio_bytes = file.file.read(MAX_AUDIO_SIZE + 1)

    if len(audio_bytes) > MAX_AUDIO_SIZE:
        raise HTTPException(
            status_code=413,
            detail="Audio exceeds the 15 MB limit"
        )

    try:
        return stt_service.transcribe(audio_bytes)

    except InvalidAudioError as exc:
        raise HTTPException(
            status_code=400,
            detail=str(exc)
        ) from exc


class TTSRequest(BaseModel):
    text: str = Field(min_length=1, max_length=2000)


@app.post("/api/speech/tts")
def generate_speech(request: TTSRequest):

    text = request.text.strip()

    if not text:
        raise HTTPException(
            status_code=400,
            detail="Text cannot be empty"
        )

    try:
        audio_bytes, metadata = tts_service.synthesize(text)

    except FileNotFoundError as exc:
        raise HTTPException(
            status_code=503,
            detail="Piper model unavailable"
        ) from exc

    return Response(
        content=audio_bytes,
        media_type="audio/wav",
        headers={
            "X-Sample-Rate": str(metadata["sample_rate"]),
            "X-Audio-Duration": str(metadata["audio_duration_s"]),
            "X-Synthesis-Time": str(metadata["synthesis_time_s"])
        }
    )