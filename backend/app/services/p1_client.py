"""HTTP client for P1's Perception & Speech API (API_CONTRACT_p1.md).

Used by the proxy routes AND directly by the chat orchestrator.
Every failure is raised as P1Error with an HTTP status to return.
"""
import httpx

from app.core.config import P1_BASE_URL, P1_TIMEOUT_S

# Response headers of /api/speech/tts that must reach the frontend
TTS_HEADERS = ("X-Sample-Rate", "X-Audio-Duration", "X-Synthesis-Time")

# Statuses documented in the P1 contract are passed through unchanged
_PASS_THROUGH = {400, 413, 422, 503}


class P1Error(Exception):
    def __init__(self, status_code: int, error_type: str, message: str):
        super().__init__(message)
        self.status_code = status_code
        self.error_type = error_type
        self.message = message

    @property
    def detail(self) -> dict:
        return {
            "error_type": self.error_type,
            "service": "p1",
            "message": self.message,
        }


def make_client() -> httpx.AsyncClient:
    return httpx.AsyncClient(base_url=P1_BASE_URL, timeout=P1_TIMEOUT_S)


def _error_message(resp: httpx.Response) -> str:
    try:
        body = resp.json()
        detail = body.get("detail", body) if isinstance(body, dict) else body
        return detail if isinstance(detail, str) else str(detail)
    except ValueError:
        return resp.text[:200] or f"P1 returned HTTP {resp.status_code}"


async def _request(method: str, path: str, **kwargs) -> httpx.Response:
    try:
        async with make_client() as client:
            resp = await client.request(method, path, **kwargs)
    except httpx.TimeoutException:
        raise P1Error(504, "p1_timeout", "P1 did not answer in time.")
    except httpx.TransportError:
        raise P1Error(
            503, "p1_unavailable",
            f"P1 is not reachable at {P1_BASE_URL}. Is it running?"
        )

    if resp.status_code >= 400:
        if resp.status_code in _PASS_THROUGH:
            raise P1Error(resp.status_code, "p1_error", _error_message(resp))
        raise P1Error(502, "p1_bad_gateway", _error_message(resp))
    return resp


def _json(resp: httpx.Response) -> dict:
    try:
        data = resp.json()
    except ValueError:
        data = None
    if not isinstance(data, dict):
        raise P1Error(502, "p1_bad_response", "P1 returned an invalid response.")
    return data


async def health() -> dict:
    return _json(await _request("GET", "/health"))


async def ocr_image(content: bytes, filename: str | None, content_type: str | None) -> dict:
    """Image -> {"latex": ..., "inference_time_s": ...}"""
    resp = await _request(
        "POST", "/api/perception/ocr",
        files={"file": (filename or "image", content, content_type or "application/octet-stream")},
    )
    data = _json(resp)
    if not isinstance(data.get("latex"), str):
        raise P1Error(502, "p1_bad_response", "P1 OCR response has no 'latex'.")
    return data


async def speech_to_text(content: bytes, filename: str | None, content_type: str | None) -> dict:
    """Audio -> {"text": ..., "language": ..., ...}"""
    resp = await _request(
        "POST", "/api/speech/stt",
        files={"file": (filename or "audio", content, content_type or "application/octet-stream")},
    )
    data = _json(resp)
    if not isinstance(data.get("text"), str):
        raise P1Error(502, "p1_bad_response", "P1 STT response has no 'text'.")
    return data


async def text_to_speech(text: str) -> tuple[bytes, dict[str, str]]:
    """Text -> (WAV bytes, X-* headers)"""
    resp = await _request("POST", "/api/speech/tts", json={"text": text})
    headers = {h: resp.headers[h] for h in TTS_HEADERS if h in resp.headers}
    return resp.content, headers