import asyncio
import base64
import difflib
import logging
import os
import re
import traceback
import unicodedata
import xml.etree.ElementTree as ET
from typing import Any, Literal

import aiohttp
import edge_tts
from edge_tts.exceptions import (
    EdgeTTSException,
    IncompleteAudio,
    NoAudioReceived,
    WebSocketError,
)
from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, ConfigDict, Field

from app.core.firebase_auth import get_current_user

logger = logging.getLogger(__name__)
_bearer_scheme = HTTPBearer(auto_error=False)

router = APIRouter(
    prefix="/tts",
    tags=["Avatar TTS"],
)

TICKS_PER_SECOND = 10_000_000
EDGE_TTS_BITRATE = 48_000
TTS_MAX_ATTEMPTS = 2
TTS_RETRY_DELAY_SECONDS = 0.5
TTS_ATTEMPT_TIMEOUT_SECONDS = 20

_RETRYABLE_NETWORK_ERRORS = (
    aiohttp.ClientConnectionError,
    aiohttp.ClientPayloadError,
    NoAudioReceived,
    IncompleteAudio,
    WebSocketError,
)


def _redact_tts_exception_message(message: str, text: str) -> str:
    redacted = message
    for word in sorted(set(text.split()), key=len, reverse=True):
        redacted = re.sub(re.escape(word), "[text]", redacted, flags=re.IGNORECASE)
    redacted = re.sub(
        r"(?i)\b(?:https?|wss?)://[^\s'\"<>]+",
        "[redacted-url]",
        redacted,
    )
    redacted = re.sub(
        r"(?i)\bBearer\s+\S+",
        "Bearer [redacted]",
        redacted,
    )
    return redacted


def _log_tts_exception(
    error: Exception,
    data: "TalkingHeadRequest",
    text: str,
    rate: str,
    pitch: str,
    attempt: int,
) -> None:
    message = _redact_tts_exception_message(str(error), text)
    stack = "".join(
        f'  File "{frame.filename}", line {frame.lineno}, in {frame.name}\n'
        for frame in traceback.extract_tb(error.__traceback__)
    )
    logger.error(
        "Edge TTS failed voice=%s rate=%s pitch=%s volume_gain_db=%s "
        "edge_volume=+0%% word_count=%d char_count=%d attempt=%d/%d "
        "exception_type=%s exception_message=%s\nTraceback:\n%s%s: %s",
        data.voice.name,
        rate,
        pitch,
        data.audioConfig.volumeGainDb,
        len(text.split()),
        len(text),
        attempt,
        TTS_MAX_ATTEMPTS,
        type(error).__name__,
        message,
        stack,
        type(error).__name__,
        message,
    )


def _log_tts_failure(
    reason: str,
    data: "TalkingHeadRequest",
    text: str,
    rate: str,
    pitch: str,
) -> None:
    logger.error(
        "Edge TTS response invalid reason=%s voice=%s rate=%s pitch=%s "
        "volume_gain_db=%s edge_volume=+0%% word_count=%d char_count=%d",
        reason,
        data.voice.name,
        rate,
        pitch,
        data.audioConfig.volumeGainDb,
        len(text.split()),
        len(text),
    )


def is_local_tts_auth_bypass_enabled() -> bool:
    value = os.getenv("AUTH_DISABLED")
    auth_disabled = value is None or value.strip().lower() in {
        "1",
        "true",
        "yes",
        "on",
    }
    return auth_disabled and os.getenv("APP_ENV", "").strip().lower() != "production"


def warn_if_local_tts_auth_bypass_enabled() -> None:
    if is_local_tts_auth_bypass_enabled():
        logger.warning(
            "AUTH_DISABLED is active: Firebase auth is bypassed for POST /api/tts "
            "only for direct loopback requests without forwarding headers. "
            "Set AUTH_DISABLED=false before deployment."
        )


def require_tts_auth(
    request: Request,
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer_scheme),
) -> dict[str, Any] | None:
    client_host = request.client.host if request.client else None
    has_forwarded_headers = any(
        header in request.headers for header in ("x-forwarded-for", "forwarded")
    )
    if (
        is_local_tts_auth_bypass_enabled()
        and client_host in {"127.0.0.1", "::1"}
        and not has_forwarded_headers
    ):
        return None
    return get_current_user(credentials)


class TalkingHeadInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    ssml: str = Field(min_length=1, max_length=5000)


class TalkingHeadVoice(BaseModel):
    model_config = ConfigDict(extra="forbid")

    languageCode: str = Field(min_length=2, max_length=32)
    name: str = Field(min_length=1, max_length=128)


class TalkingHeadAudioConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")

    audioEncoding: Literal["OGG-OPUS", "MP3"]
    speakingRate: float = Field(ge=0.25, le=4)
    pitch: float = Field(ge=-20, le=20)
    volumeGainDb: float = Field(ge=-96, le=16)


class TalkingHeadRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    input: TalkingHeadInput
    voice: TalkingHeadVoice
    audioConfig: TalkingHeadAudioConfig
    enableTimePointing: list[Literal[1]] = Field(default_factory=list)


class TalkingHeadTimepoint(BaseModel):
    markName: str
    timeSeconds: float


class TalkingHeadResponse(BaseModel):
    audioContent: str
    timepoints: list[TalkingHeadTimepoint]


def _extract_talkinghead_text(
    ssml: str,
) -> tuple[str, list[tuple[str, Literal["word", "break"], int]]]:
    try:
        root = ET.fromstring(ssml)
    except ET.ParseError as error:
        raise HTTPException(status_code=422, detail="Invalid TalkingHead SSML.") from error

    if root.tag != "speak":
        raise HTTPException(status_code=422, detail="Unsupported TalkingHead SSML.")

    words: list[str] = []
    markers: list[tuple[str, Literal["word", "break"], int]] = []
    pending_mark: str | None = None
    break_count = 0

    def append_words(text: str) -> None:
        nonlocal pending_mark
        for word in text.split():
            if pending_mark is not None:
                markers.append((pending_mark, "word", len(words)))
                pending_mark = None
            words.append(word)

    append_words(root.text or "")
    for child in root:
        if child.tag == "mark":
            name = child.get("name")
            if not name or not name.isdigit():
                raise HTTPException(status_code=422, detail="Invalid SSML word mark.")
            if pending_mark is not None:
                raise HTTPException(status_code=422, detail="Invalid SSML word marks.")
            pending_mark = name
        elif child.tag == "break":
            break_count += 1
            if pending_mark is not None:
                markers.append((pending_mark, "break", len(words)))
                pending_mark = None
            if words:
                words[-1] += ","
        else:
            raise HTTPException(status_code=422, detail="Unsupported TalkingHead SSML.")

        if child.text or list(child):
            raise HTTPException(status_code=422, detail="Unsupported TalkingHead SSML.")
        append_words(child.tail or "")

    if (
        pending_mark is not None
        or not words
        or len(markers) not in {
            len(words) - 1 + break_count,
            len(words) + break_count,
        }
    ):
        raise HTTPException(
            status_code=422,
            detail="TalkingHead SSML marks do not match its text.",
        )
    return " ".join(words), markers


def _normalize_boundary_text(text: str) -> str:
    return "".join(
        character
        for character in unicodedata.normalize("NFKC", text).casefold()
        if character.isalnum()
    )


def _align_word_boundaries(
    words: list[str],
    boundaries: list[tuple[str, float, float]],
    audio_size: int,
) -> list[tuple[float, float]]:
    if not words:
        return []

    estimated_audio_ticks = audio_size * 8 * TICKS_PER_SECOND / EDGE_TTS_BITRATE
    if not boundaries:
        word_duration = estimated_audio_ticks / len(words)
        return [
            (index * word_duration, word_duration)
            for index in range(len(words))
        ]

    matched: dict[int, tuple[float, float]] = {}
    if len(boundaries) == len(words):
        matched = {
            index: (offset, duration)
            for index, (_, offset, duration) in enumerate(boundaries)
        }
    else:
        word_keys = [_normalize_boundary_text(word) for word in words]
        boundary_keys = [
            _normalize_boundary_text(text) for text, _, _ in boundaries
        ]
        for word_start, boundary_start, length in difflib.SequenceMatcher(
            None,
            word_keys,
            boundary_keys,
            autojunk=False,
        ).get_matching_blocks():
            for offset_index in range(length):
                _, offset, duration = boundaries[boundary_start + offset_index]
                matched[word_start + offset_index] = (offset, duration)

        if not matched:
            for index in range(min(len(words), len(boundaries))):
                _, offset, duration = boundaries[index]
                matched[index] = (offset, duration)

    starts: list[float | None] = [None] * len(words)
    for index, (offset, _) in matched.items():
        starts[index] = offset

    known_indices = sorted(matched)
    first_index = known_indices[0]
    first_start = starts[first_index]
    assert first_start is not None
    for index in range(first_index):
        starts[index] = first_start * index / first_index if first_index else 0

    for left, right in zip(known_indices, known_indices[1:]):
        left_start = starts[left]
        right_start = starts[right]
        assert left_start is not None and right_start is not None
        gap = right - left
        for index in range(left + 1, right):
            starts[index] = left_start + (right_start - left_start) * (
                index - left
            ) / gap

    last_index = known_indices[-1]
    last_start = starts[last_index]
    assert last_start is not None
    last_duration = matched[last_index][1]
    trailing_step = last_duration if last_duration > 0 else 1_000_000
    trailing_count = len(words) - last_index - 1
    audio_end = max(
        estimated_audio_ticks,
        last_start + last_duration,
    )
    if trailing_count and audio_end > last_start:
        trailing_step = max(
            trailing_step,
            (audio_end - last_start) / trailing_count,
        )
    for index in range(last_index + 1, len(words)):
        starts[index] = last_start + trailing_step * (index - last_index)

    aligned: list[tuple[float, float]] = []
    for index, start in enumerate(starts):
        assert start is not None
        if index in matched:
            duration = matched[index][1]
        elif index + 1 < len(starts):
            next_start = starts[index + 1]
            assert next_start is not None
            duration = max(0, next_start - start)
        else:
            duration = trailing_step
        aligned.append((start, duration))
    return aligned


async def _collect_edge_tts_stream(
    communicator: edge_tts.Communicate,
) -> tuple[list[bytes], list[tuple[str, float, float]]]:
    audio_chunks: list[bytes] = []
    word_boundaries: list[tuple[str, float, float]] = []
    async for chunk in communicator.stream():
        if chunk["type"] == "audio":
            audio_chunks.append(chunk["data"])
        elif chunk["type"] == "WordBoundary":
            offset = chunk.get("offset")
            duration = chunk.get("duration")
            if not isinstance(offset, (int, float)) or not isinstance(
                duration, (int, float)
            ) or not isinstance(chunk.get("text"), str):
                raise HTTPException(
                    status_code=502,
                    detail="Edge TTS returned invalid word timing data.",
                )
            word_boundaries.append(
                (chunk["text"], float(offset), float(duration))
            )
    return audio_chunks, word_boundaries


@router.post("", dependencies=[Depends(require_tts_auth)])
async def synthesize_avatar_speech(data: TalkingHeadRequest) -> TalkingHeadResponse:
    if not data.voice.languageCode.lower().startswith("fr-") or not data.voice.name.startswith("fr-"):
        raise HTTPException(status_code=422, detail="A French Edge TTS voice is required.")

    text, markers = _extract_talkinghead_text(data.input.ssml)
    words = text.split()
    rate_percent = round((data.audioConfig.speakingRate - 1) * 100)
    edge_rate = f"{rate_percent:+d}%"
    edge_pitch = f"{round(data.audioConfig.pitch):+d}Hz"

    for attempt in range(TTS_MAX_ATTEMPTS):
        try:
            communicator = edge_tts.Communicate(
                text,
                data.voice.name,
                rate=edge_rate,
                pitch=edge_pitch,
                boundary="WordBoundary",
                max_retries=0,
            )
        except (TypeError, ValueError) as error:
            logger.warning(
                "Edge TTS rejected synthesis settings (%s).",
                type(error).__name__,
            )
            raise HTTPException(
                status_code=422,
                detail="Invalid Edge TTS voice or synthesis settings.",
            ) from error

        try:
            audio_chunks, raw_word_boundaries = await asyncio.wait_for(
                _collect_edge_tts_stream(communicator),
                timeout=TTS_ATTEMPT_TIMEOUT_SECONDS,
            )
            break
        except asyncio.TimeoutError as error:
            _log_tts_exception(
                error,
                data,
                text,
                edge_rate,
                edge_pitch,
                attempt + 1,
            )
            if attempt + 1 < TTS_MAX_ATTEMPTS:
                await asyncio.sleep(TTS_RETRY_DELAY_SECONDS)
                continue
            raise HTTPException(
                status_code=504,
                detail="Edge TTS did not respond in time.",
            ) from error
        except HTTPException as error:
            if error.status_code == 502:
                _log_tts_exception(
                    error,
                    data,
                    text,
                    edge_rate,
                    edge_pitch,
                    attempt + 1,
                )
            raise
        except (aiohttp.ClientError, EdgeTTSException) as error:
            _log_tts_exception(
                error,
                data,
                text,
                edge_rate,
                edge_pitch,
                attempt + 1,
            )
            if (
                isinstance(error, _RETRYABLE_NETWORK_ERRORS)
                and attempt + 1 < TTS_MAX_ATTEMPTS
            ):
                await asyncio.sleep(TTS_RETRY_DELAY_SECONDS)
                continue
            raise HTTPException(
                status_code=502,
                detail="Edge TTS could not complete the synthesis request.",
            ) from error

    if not audio_chunks:
        _log_tts_failure(
            "no audio chunks",
            data,
            text,
            edge_rate,
            edge_pitch,
        )
        raise HTTPException(status_code=502, detail="Edge TTS returned no audio.")
    if len(raw_word_boundaries) != len(words):
        logger.warning(
            "Edge TTS word-boundary count differs; aligning available timings "
            "voice=%s rate=%s pitch=%s volume_gain_db=%s "
            "word_count=%d boundary_count=%d char_count=%d",
            data.voice.name,
            edge_rate,
            edge_pitch,
            data.audioConfig.volumeGainDb,
            len(words),
            len(raw_word_boundaries),
            len(text),
        )
    audio_size = sum(len(chunk) for chunk in audio_chunks)
    word_boundaries = _align_word_boundaries(
        words,
        raw_word_boundaries,
        audio_size,
    )

    timepoints: list[TalkingHeadTimepoint] = []
    for mark_name, target, index in markers:
        if target == "break" and index > 0:
            offset = word_boundaries[index - 1][0] + word_boundaries[index - 1][1]
        else:
            offset = word_boundaries[index][0]
        timepoints.append(
            TalkingHeadTimepoint(
                markName=mark_name,
                timeSeconds=offset / TICKS_PER_SECOND,
            )
        )
    return TalkingHeadResponse(
        audioContent=base64.b64encode(b"".join(audio_chunks)).decode("ascii"),
        timepoints=timepoints,
    )
