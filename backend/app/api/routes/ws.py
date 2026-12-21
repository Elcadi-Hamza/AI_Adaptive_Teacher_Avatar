"""WS /ws/session/{session_id}  (P3 -> P4)

Client -> server (JSON):
    {"type": "chat", "student_id": "student-123", "message": "...",
     "equation": "2x+6=14", "student_answer": "4", "question_id": 12,
     "with_audio": true}
    {"type": "ping"}

Server -> client (JSON events):
    {"type": "connected", "session_id": "..."}
    {"type": "status", "state": "THINKING"}
    {"type": "avatar_response", "data": <ChatResponse>}
    {"type": "audio", "step_id": 1, "mime": "audio/wav", "base64": "...", "headers": {...}}
    {"type": "audio_error", "step_id": 1, "message": "..."}
    {"type": "done"}
    {"type": "error", "error_type": "...", "message": "..."}
"""
import base64
import json

from fastapi import APIRouter, HTTPException, WebSocket, WebSocketDisconnect

from app.database.session import SessionLocal
from app.services import p1_client
from app.services.chat_service import ChatInput, handle_chat
from app.services.p1_client import P1Error

router = APIRouter()


async def _error(ws: WebSocket, error_type: str, message: str):
    await ws.send_json({"type": "error", "error_type": error_type, "message": message})


async def _handle_chat(ws: WebSocket, session_id: str, msg: dict):
    if not msg.get("student_id"):
        return await _error(ws, "missing_student_id", "'student_id' is required.")

    await ws.send_json({"type": "status", "state": "THINKING"})

    db = SessionLocal()
    try:
        response = await handle_chat(db, ChatInput(
            student_id=str(msg["student_id"]),
            session_id=session_id,
            message=str(msg.get("message") or ""),
            equation=msg.get("equation"),
            student_answer=msg.get("student_answer"),
            question_id=msg.get("question_id"),
        ))
    except HTTPException as e:
        detail = e.detail if isinstance(e.detail, dict) else {"error_type": "http_error", "message": str(e.detail)}
        return await _error(ws, detail.get("error_type", "http_error"), detail.get("message", ""))
    except P1Error as e:
        return await _error(ws, e.error_type, e.message)
    finally:
        db.close()

    await ws.send_json({"type": "avatar_response", "data": response.model_dump(mode="json")})

    if msg.get("with_audio"):
        for step in response.steps:
            try:
                audio, headers = await p1_client.text_to_speech(step.speech)
                await ws.send_json({
                    "type": "audio", "step_id": step.id, "mime": "audio/wav",
                    "base64": base64.b64encode(audio).decode("ascii"), "headers": headers,
                })
            except P1Error as e:
                await ws.send_json({"type": "audio_error", "step_id": step.id, "message": e.message})

    await ws.send_json({"type": "done"})


@router.websocket("/ws/session/{session_id}")
async def session_socket(ws: WebSocket, session_id: str):
    await ws.accept()
    await ws.send_json({"type": "connected", "session_id": session_id})
    try:
        while True:
            try:
                msg = json.loads(await ws.receive_text())
            except json.JSONDecodeError:
                await _error(ws, "invalid_json", "Message must be valid JSON.")
                continue
            if not isinstance(msg, dict):
                await _error(ws, "invalid_json", "Message must be a JSON object.")
                continue

            kind = msg.get("type")
            if kind == "ping":
                await ws.send_json({"type": "pong"})
            elif kind == "chat":
                await _handle_chat(ws, session_id, msg)
            else:
                await _error(ws, "unknown_type", f"Unknown message type: {kind!r}.")
    except WebSocketDisconnect:
        pass