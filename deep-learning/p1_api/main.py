from fastapi import FastAPI, UploadFile, File, HTTPException

from p1_api.services.ocr import ocr_service, InvalidImageError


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

    except InvalidImageError as exc:
        raise HTTPException(
            status_code=400,
            detail=str(exc)
        ) from exc