from fastapi import APIRouter, File, HTTPException, UploadFile

from app.core.config import P1_BASE_URL
from app.schemas.p1 import OcrResponse, P1HealthResponse
from app.services import p1_client
from app.services.p1_client import P1Error

router = APIRouter(
    prefix="/perception",
    tags=["Perception (P1)"]
)

MAX_IMAGE_BYTES = 5 * 1024 * 1024     # P1 contract: 5 MB


async def read_upload(file: UploadFile, max_bytes: int) -> bytes:
    """Read an upload, refusing files above the P1 limit before forwarding."""
    data = await file.read(max_bytes + 1)
    if len(data) > max_bytes:
        raise HTTPException(
            status_code=413,
            detail={
                "error_type": "file_too_large",
                "message": f"Maximum file size is {max_bytes // (1024 * 1024)} MB.",
            },
        )
    if not data:
        raise HTTPException(
            status_code=400,
            detail={"error_type": "empty_file", "message": "The file is empty."},
        )
    return data


def p1_http_error(e: P1Error) -> HTTPException:
    return HTTPException(status_code=e.status_code, detail=e.detail)


# Image of an equation -> LaTeX
@router.post("/ocr", response_model=OcrResponse)
async def ocr(file: UploadFile = File(...)):
    content = await read_upload(file, MAX_IMAGE_BYTES)
    try:
        return await p1_client.ocr_image(content, file.filename, file.content_type)
    except P1Error as e:
        raise p1_http_error(e)


# Is P1 reachable? (useful before a demo)
@router.get("/health", response_model=P1HealthResponse)
async def p1_health():
    try:
        data = await p1_client.health()
    except P1Error:
        return P1HealthResponse(reachable=False, base_url=P1_BASE_URL)
    return P1HealthResponse(
        reachable=True,
        status=data.get("status"),
        service=data.get("service"),
        base_url=P1_BASE_URL,
    )