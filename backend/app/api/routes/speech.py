from fastapi import APIRouter, File, HTTPException, Response, UploadFile

from app.api.routes.perception import p1_http_error, read_upload
from app.schemas.p1 import SttResponse, TtsRequest
from app.services import p1_client
from app.services.p1_client import P1Error

router = APIRouter(
    prefix="/speech",
    tags=["Speech (P1)"]
)

MAX_AUDIO_BYTES = 15 * 1024 * 1024    # P1 contract: 15 MB


# Voice of the student -> text (French)
@router.post("/stt", response_model=SttResponse)
async def stt(file: UploadFile = File(...)):
    content = await read_upload(file, MAX_AUDIO_BYTES)
    try:
        return await p1_client.speech_to_text(content, file.filename, file.content_type)
    except P1Error as e:
        raise p1_http_error(e)


# Text of the teacher -> WAV audio
@router.post("/tts")
async def tts(data: TtsRequest):
    text = data.text.strip()
    if not text:
        raise HTTPException(
            status_code=400,
            detail={"error_type": "blank_text", "message": "Text is blank."},
        )
    try:
        audio, headers = await p1_client.text_to_speech(text)
    except P1Error as e:
        raise p1_http_error(e)

    return Response(content=audio, media_type="audio/wav", headers=headers)