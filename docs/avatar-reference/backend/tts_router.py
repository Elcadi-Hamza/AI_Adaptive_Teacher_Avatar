import os

import httpx
from fastapi import APIRouter, Request, Response

router = APIRouter()
GOOGLE_URL = "https://texttospeech.googleapis.com/v1beta1/text:synthesize"


@router.post("/api/tts")
async def tts(request: Request):
    async with httpx.AsyncClient(timeout=15) as client:
        r = await client.post(
            GOOGLE_URL,
            content=await request.body(),
            headers={
                "Content-Type": "application/json",
                "X-Goog-Api-Key": os.environ["GOOGLE_TTS_API_KEY"],
            },
        )
    return Response(r.content, r.status_code, media_type="application/json")
