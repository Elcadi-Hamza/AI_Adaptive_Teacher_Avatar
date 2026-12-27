from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from sqlalchemy.orm import Session

from app.api.routes.perception import MAX_IMAGE_BYTES, p1_http_error, read_upload
from app.api.routes.speech import MAX_AUDIO_BYTES
from app.database.session import get_db
from app.schemas.chat import ChatRequest, ChatResponse
from app.services.chat_service import ChatInput, handle_chat
from app.services.p1_client import P1Error

router = APIRouter(
    prefix="/chat",
    tags=["Chat"]
)


# JSON chat: text, equation (text/LaTeX), student answer
@router.post("", response_model=ChatResponse)
async def chat(data: ChatRequest, db: Session = Depends(get_db)):
    return await handle_chat(db, ChatInput(
        student_id=data.student_id,
        session_id=data.session_id,
        message=data.message,
        equation=data.equation,
        student_answer=data.student_answer,
        question_id=data.question_id,
        classroom_action=data.classroom_action,
    ))


# Multimodal chat (FormData): same fields + an image and/or a voice recording
@router.post("/multimodal", response_model=ChatResponse)
async def chat_multimodal(
    student_id: str = Form(...),
    session_id: str | None = Form(None),
    message: str = Form(""),
    equation: str | None = Form(None),
    student_answer: str | None = Form(None),
    question_id: str | None = Form(None),
    image: UploadFile | None = File(None),
    audio: UploadFile | None = File(None),
    db: Session = Depends(get_db),
):
    qid = None
    if question_id not in (None, ""):
        if not question_id.isdigit():
            raise HTTPException(status_code=422, detail="question_id must be a number.")
        qid = int(question_id)

    image_upload = audio_upload = None
    if image is not None and image.filename:
        image_upload = (await read_upload(image, MAX_IMAGE_BYTES), image.filename, image.content_type)
    if audio is not None and audio.filename:
        audio_upload = (await read_upload(audio, MAX_AUDIO_BYTES), audio.filename, audio.content_type)

    try:
        return await handle_chat(db, ChatInput(
            student_id=student_id,
            session_id=session_id or None,
            message=message,
            equation=equation or None,
            student_answer=student_answer,
            question_id=qid,
            image=image_upload,
            audio=audio_upload,
        ))
    except P1Error as e:
        raise p1_http_error(e)