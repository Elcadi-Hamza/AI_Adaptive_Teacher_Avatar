from pydantic import BaseModel, Field


class OcrResponse(BaseModel):
    latex: str
    inference_time_s: float | None = None


class SttResponse(BaseModel):
    text: str
    language: str | None = None
    audio_duration_s: float | None = None
    inference_time_s: float | None = None
    real_time_factor: float | None = None


class TtsRequest(BaseModel):
    # P1 limit: 2000 characters. Blank text is rejected with 400.
    text: str = Field(max_length=2000)


class P1HealthResponse(BaseModel):
    reachable: bool
    status: str | None = None
    service: str | None = None
    base_url: str