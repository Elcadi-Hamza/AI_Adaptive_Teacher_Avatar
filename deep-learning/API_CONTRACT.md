# P1 - Perception & Speech API Contract

## Base URL

http://127.0.0.1:8001

## Endpoints

### Health Check

GET /health

Response:

```json
{
  "status": "online",
  "service": "p1-perception"
}
```

### OCR

POST /api/perception/ocr

Content-Type: multipart/form-data
Field name: file
Maximum file size: 5 MB

Response:

```json
{
  "latex": "2x^{2}+5x-3=0",
  "inference_time_s": 1.032
}
```

### Speech-to-Text

POST /api/speech/stt

Content-Type: multipart/form-data
Field name: file
Maximum file size: 15 MB
Maximum duration: 120 seconds
Language: French

Response:

```json
{
  "text": "Bonjour professeur...",
  "language": "fr",
  "audio_duration_s": 6.848,
  "inference_time_s": 3.709,
  "real_time_factor": 0.542
}
```

### Text-to-Speech

POST /api/speech/tts

Content-Type: application/json

Request:

```json
{
  "text": "Commençons par résoudre cette équation."
}
```

Maximum text length: 2000 characters.

Response: Binary WAV audio (audio/wav).

Response headers:

- X-Sample-Rate
- X-Audio-Duration
- X-Synthesis-Time

## Error Handling

- 400: Invalid image, audio or blank text.
- 413: File exceeds maximum allowed size.
- 422: Invalid or missing request field.
- 503: Piper model unavailable.

## Integration Notes

- Models are loaded lazily on the first request.
- Recommended initial HTTP timeout: 180 seconds.
- The backend must forward WAV binary data for audio playback.
- Both services must run on the same host when using localhost.
- The P1 API is intended for internal MVP communication.
