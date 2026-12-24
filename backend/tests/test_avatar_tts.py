import asyncio
import base64
import logging

import aiohttp
import httpx
import pytest
from edge_tts.exceptions import UnexpectedResponse
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api.routes import avatar_tts
from app.core.firebase_auth import get_current_user


def _unauthenticated_app():
    app = FastAPI()
    app.include_router(avatar_tts.router, prefix="/api")
    return app


@pytest.fixture
def app():
    app = _unauthenticated_app()
    app.dependency_overrides[avatar_tts.require_tts_auth] = lambda: {
        "uid": "user-1"
    }
    return app


def _payload():
    return {
        "input": {
            "ssml": '<speak>Bonjour <mark name="1"/>professeur.</speak>'
        },
        "voice": {"languageCode": "fr-FR", "name": "fr-FR-YvetteNeural"},
        "audioConfig": {
            "audioEncoding": "OGG-OPUS",
            "speakingRate": 1,
            "pitch": 0,
            "volumeGainDb": 0,
        },
        "enableTimePointing": [1],
    }


def test_avatar_tts_requires_firebase_authentication(monkeypatch):
    monkeypatch.setenv("AUTH_DISABLED", "true")
    monkeypatch.setenv("APP_ENV", "development")
    app = _unauthenticated_app()

    response = TestClient(app).post("/api/tts", json=_payload())

    assert response.status_code == 401
    assert response.headers["www-authenticate"] == "Bearer"


def test_default_auth_disabled_bypasses_firebase_for_direct_local_tts(
    monkeypatch,
):
    monkeypatch.delenv("AUTH_DISABLED", raising=False)
    monkeypatch.delenv("APP_ENV", raising=False)

    def fail_if_called(_credentials):
        pytest.fail("Firebase authentication should not run for local bypass.")

    class FakeCommunicate:
        def __init__(self, *_args, **_kwargs):
            pass

        async def stream(self):
            yield {
                "type": "WordBoundary",
                "offset": 0,
                "duration": 1_000_000,
                "text": "Bonjour.",
            }
            yield {"type": "audio", "data": b"mp3-audio"}

    monkeypatch.setattr(avatar_tts, "get_current_user", fail_if_called)
    monkeypatch.setattr(avatar_tts.edge_tts, "Communicate", FakeCommunicate)
    app = _unauthenticated_app()

    response = TestClient(app, client=("127.0.0.1", 50000)).post(
        "/api/tts",
        json={
            **_payload(),
            "input": {"ssml": "<speak>Bonjour.</speak>"},
        },
    )

    assert response.status_code == 200


def test_auth_disabled_false_requires_firebase_even_for_local_tts(monkeypatch):
    monkeypatch.setenv("AUTH_DISABLED", "false")
    monkeypatch.setenv("APP_ENV", "development")

    response = TestClient(
        _unauthenticated_app(), client=("127.0.0.1", 50000)
    ).post("/api/tts", json=_payload())

    assert response.status_code == 401


def test_production_requires_firebase_even_when_auth_disabled(monkeypatch):
    monkeypatch.setenv("AUTH_DISABLED", "true")
    monkeypatch.setenv("APP_ENV", "production")

    response = TestClient(
        _unauthenticated_app(), client=("127.0.0.1", 50000)
    ).post("/api/tts", json=_payload())

    assert response.status_code == 401


def test_remote_client_requires_firebase_when_auth_disabled(monkeypatch):
    monkeypatch.setenv("AUTH_DISABLED", "true")
    monkeypatch.setenv("APP_ENV", "development")

    response = TestClient(
        _unauthenticated_app(), client=("192.0.2.10", 50000)
    ).post("/api/tts", json=_payload())

    assert response.status_code == 401


@pytest.mark.parametrize(
    ("header", "value"),
    [
        ("X-Forwarded-For", "203.0.113.10"),
        ("Forwarded", "for=203.0.113.10"),
    ],
)
def test_forwarded_remote_client_requires_firebase(
    monkeypatch, header, value
):
    monkeypatch.setenv("AUTH_DISABLED", "true")
    monkeypatch.setenv("APP_ENV", "development")

    response = TestClient(
        _unauthenticated_app(), client=("127.0.0.1", 50000)
    ).post(
        "/api/tts",
        json=_payload(),
        headers={header: value},
    )

    assert response.status_code == 401


def test_local_auth_bypass_emits_startup_warning(monkeypatch, caplog):
    monkeypatch.delenv("AUTH_DISABLED", raising=False)
    monkeypatch.delenv("APP_ENV", raising=False)

    with caplog.at_level(logging.WARNING):
        avatar_tts.warn_if_local_tts_auth_bypass_enabled()

    assert "AUTH_DISABLED is active" in caplog.text


def test_avatar_tts_returns_mp3_and_word_boundary_timepoints(app, monkeypatch):
    observed = {}

    class FakeCommunicate:
        def __init__(self, text, voice, **kwargs):
            observed.update(text=text, voice=voice, **kwargs)

        async def stream(self):
            yield {
                "type": "WordBoundary",
                "offset": 1_000_000,
                "duration": 2_000_000,
                "text": "Bonjour",
            }
            yield {"type": "audio", "data": b"mp3-audio"}
            yield {
                "type": "WordBoundary",
                "offset": 4_500_000,
                "duration": 3_000_000,
                "text": "professeur.",
            }

    monkeypatch.setattr(avatar_tts.edge_tts, "Communicate", FakeCommunicate)

    response = TestClient(app).post("/api/tts", json=_payload())

    assert response.status_code == 200
    assert response.json() == {
        "audioContent": base64.b64encode(b"mp3-audio").decode("ascii"),
        "timepoints": [{"markName": "1", "timeSeconds": 0.45}],
    }
    assert observed == {
        "text": "Bonjour professeur.",
        "voice": "fr-FR-YvetteNeural",
        "rate": "+0%",
        "pitch": "+0Hz",
        "boundary": "WordBoundary",
        "max_retries": 0,
    }


def test_avatar_tts_retries_network_error_without_duplicating_partial_audio(
    app, monkeypatch
):
    attempts = 0

    class FakeCommunicate:
        def __init__(self, *_args, **_kwargs):
            pass

        async def stream(self):
            nonlocal attempts
            attempts += 1
            if attempts == 1:
                yield {"type": "audio", "data": b"partial-audio"}
                yield {
                    "type": "WordBoundary",
                    "offset": 0,
                    "duration": 1_000_000,
                    "text": "Bonjour",
                }
                raise aiohttp.ClientConnectionError("private response content")

            yield {
                "type": "WordBoundary",
                "offset": 0,
                "duration": 1_000_000,
                "text": "Bonjour",
            }
            yield {
                "type": "WordBoundary",
                "offset": 1_000_000,
                "duration": 2_000_000,
                "text": "professeur.",
            }
            yield {"type": "audio", "data": b"complete-audio"}

    monkeypatch.setattr(avatar_tts.edge_tts, "Communicate", FakeCommunicate)
    monkeypatch.setattr(avatar_tts, "TTS_RETRY_DELAY_SECONDS", 0)

    response = TestClient(app).post("/api/tts", json=_payload())

    assert response.status_code == 200
    assert response.json()["audioContent"] == base64.b64encode(
        b"complete-audio"
    ).decode("ascii")
    assert response.json()["timepoints"] == [
        {"markName": "1", "timeSeconds": 0.1}
    ]
    assert attempts == 2


def test_avatar_tts_logs_redacted_exception_details_and_stops_after_retry(
    app, monkeypatch, caplog
):
    attempts = 0

    class FakeCommunicate:
        def __init__(self, *_args, **_kwargs):
            pass

        async def stream(self):
            nonlocal attempts
            attempts += 1
            yield {"type": "audio", "data": b"partial-audio"}
            raise aiohttp.ClientConnectionError(
                "Bonjour professeur. Bearer fake-sensitive-token"
            )

    monkeypatch.setattr(avatar_tts.edge_tts, "Communicate", FakeCommunicate)
    monkeypatch.setattr(avatar_tts, "TTS_RETRY_DELAY_SECONDS", 0)

    with caplog.at_level(logging.WARNING, logger=avatar_tts.__name__):
        response = TestClient(app).post("/api/tts", json=_payload())

    assert response.status_code == 502
    assert attempts == 2
    assert "ClientConnectionError" in caplog.text
    assert "Bonjour professeur." not in caplog.text
    assert "fake-sensitive-token" not in caplog.text
    assert "exception_message=[text] [text] Bearer [redacted]" in caplog.text
    assert "voice=fr-FR-YvetteNeural rate=+0% pitch=+0Hz" in caplog.text
    assert "volume_gain_db=0.0 edge_volume=+0%" in caplog.text
    assert "word_count=2 char_count=19" in caplog.text
    assert "Traceback:" in caplog.text


def test_avatar_tts_does_not_retry_permanent_edge_tts_errors(
    app, monkeypatch, caplog
):
    attempts = 0

    class FakeCommunicate:
        def __init__(self, *_args, **_kwargs):
            pass

        async def stream(self):
            nonlocal attempts
            attempts += 1
            yield {"type": "audio", "data": b"partial-audio"}
            raise UnexpectedResponse(
                "Bonjour professeur. Bearer fake-sensitive-token"
            )

    monkeypatch.setattr(avatar_tts.edge_tts, "Communicate", FakeCommunicate)

    with caplog.at_level(logging.WARNING, logger=avatar_tts.__name__):
        response = TestClient(app).post("/api/tts", json=_payload())

    assert response.status_code == 502
    assert attempts == 1
    assert "UnexpectedResponse" in caplog.text
    assert "Bonjour professeur." not in caplog.text
    assert "fake-sensitive-token" not in caplog.text


def test_avatar_tts_bounds_each_network_attempt(app, monkeypatch):
    attempts = 0

    class FakeCommunicate:
        def __init__(self, *_args, **_kwargs):
            pass

        async def stream(self):
            nonlocal attempts
            attempts += 1
            await asyncio.sleep(10)
            yield {"type": "audio", "data": b"unreachable"}

    monkeypatch.setattr(avatar_tts.edge_tts, "Communicate", FakeCommunicate)
    monkeypatch.setattr(avatar_tts, "TTS_RETRY_DELAY_SECONDS", 0)
    monkeypatch.setattr(avatar_tts, "TTS_ATTEMPT_TIMEOUT_SECONDS", 0.01)

    response = TestClient(app).post("/api/tts", json=_payload())

    assert response.status_code == 504
    assert attempts == 2


def test_avatar_tts_accepts_a_mark_for_every_word(app, monkeypatch):
    class FakeCommunicate:
        def __init__(self, text, _voice, **_kwargs):
            assert text == "Bonjour professeur."

        async def stream(self):
            yield {
                "type": "WordBoundary",
                "offset": 0,
                "duration": 1_000_000,
                "text": "Bonjour",
            }
            yield {
                "type": "WordBoundary",
                "offset": 1_500_000,
                "duration": 2_000_000,
                "text": "professeur.",
            }
            yield {"type": "audio", "data": b"mp3-audio"}

    monkeypatch.setattr(avatar_tts.edge_tts, "Communicate", FakeCommunicate)
    payload = _payload()
    payload["input"]["ssml"] = (
        '<speak><mark name="0"/>Bonjour '
        '<mark name="1"/>professeur.</speak>'
    )

    response = TestClient(app).post("/api/tts", json=payload)

    assert response.status_code == 200
    assert response.json()["timepoints"] == [
        {"markName": "0", "timeSeconds": 0},
        {"markName": "1", "timeSeconds": 0.15},
    ]


def test_avatar_tts_accepts_talkinghead_happy_mood_pitch(app, monkeypatch):
    async def fake_stream(_communicator):
        yield {
            "type": "WordBoundary",
            "offset": 0,
            "duration": 1_000_000,
            "text": "Bonjour",
        }
        yield {
            "type": "WordBoundary",
            "offset": 1_000_000,
            "duration": 2_000_000,
            "text": "professeur.",
        }
        yield {"type": "audio", "data": b"mp3-audio"}

    monkeypatch.setattr(avatar_tts.edge_tts.Communicate, "stream", fake_stream)
    payload = _payload()
    payload["input"]["ssml"] = (
        "<speak>Bonjour <mark name='1'/>professeur.</speak>"
    )
    payload["audioConfig"]["pitch"] = 0.1

    response = TestClient(app).post("/api/tts", json=payload)

    assert response.status_code == 200
    assert response.json()["timepoints"] == [
        {"markName": "1", "timeSeconds": 0.1}
    ]


def test_avatar_tts_maps_talkinghead_break_marks_to_neighboring_word_times(
    app, monkeypatch
):
    class FakeCommunicate:
        def __init__(self, text, _voice, **_kwargs):
            assert text == "Bonjour, professeur."

        async def stream(self):
            yield {
                "type": "WordBoundary",
                "offset": 1_000_000,
                "duration": 2_000_000,
                "text": "Bonjour,",
            }
            yield {
                "type": "WordBoundary",
                "offset": 4_500_000,
                "duration": 3_000_000,
                "text": "professeur.",
            }
            yield {"type": "audio", "data": b"mp3-audio"}

    monkeypatch.setattr(avatar_tts.edge_tts, "Communicate", FakeCommunicate)
    payload = _payload()
    payload["input"]["ssml"] = (
        '<speak>Bonjour <mark name="1"/><break time="750ms"/> '
        '<mark name="2"/>professeur.</speak>'
    )

    response = TestClient(app).post("/api/tts", json=payload)

    assert response.status_code == 200
    assert response.json()["timepoints"] == [
        {"markName": "1", "timeSeconds": 0.3},
        {"markName": "2", "timeSeconds": 0.45},
    ]


def test_avatar_tts_rejects_ssml_without_matching_word_marks(app):
    payload = _payload()
    payload["input"]["ssml"] = "<speak>Bonjour professeur.</speak>"

    response = TestClient(app).post("/api/tts", json=payload)

    assert response.status_code == 422
    assert "marks do not match" in response.json()["detail"]


def test_avatar_tts_aligns_when_edge_omits_a_word_boundary(
    app, monkeypatch, caplog
):
    class FakeCommunicate:
        def __init__(self, *_args, **_kwargs):
            pass

        async def stream(self):
            yield {"type": "audio", "data": b"mp3-audio"}
            yield {
                "type": "WordBoundary",
                "offset": 1_000_000,
                "duration": 2_000_000,
                "text": "Bonjour",
            }

    monkeypatch.setattr(avatar_tts.edge_tts, "Communicate", FakeCommunicate)

    with caplog.at_level(logging.WARNING, logger=avatar_tts.__name__):
        response = TestClient(app).post("/api/tts", json=_payload())

    assert response.status_code == 200
    assert response.json()["timepoints"] == [
        {"markName": "1", "timeSeconds": 0.3}
    ]
    assert "word_count=2 boundary_count=1" in caplog.text
    assert "Bonjour professeur." not in caplog.text


def test_avatar_tts_uses_audio_duration_when_edge_omits_all_word_boundaries(
    app, monkeypatch, caplog
):
    class FakeCommunicate:
        def __init__(self, *_args, **_kwargs):
            pass

        async def stream(self):
            yield {"type": "audio", "data": b"mp3-audio"}

    monkeypatch.setattr(avatar_tts.edge_tts, "Communicate", FakeCommunicate)

    with caplog.at_level(logging.WARNING, logger=avatar_tts.__name__):
        response = TestClient(app).post("/api/tts", json=_payload())

    assert response.status_code == 200
    assert response.json()["timepoints"][0]["markName"] == "1"
    assert response.json()["timepoints"][0]["timeSeconds"] > 0
    assert "word_count=2 boundary_count=0" in caplog.text


def test_avatar_tts_logs_empty_audio_without_speech_text(app, monkeypatch, caplog):
    class FakeCommunicate:
        def __init__(self, *_args, **_kwargs):
            pass

        async def stream(self):
            yield {
                "type": "WordBoundary",
                "offset": 0,
                "duration": 1_000_000,
                "text": "Bonjour",
            }

    monkeypatch.setattr(avatar_tts.edge_tts, "Communicate", FakeCommunicate)

    with caplog.at_level(logging.ERROR, logger=avatar_tts.__name__):
        response = TestClient(app).post("/api/tts", json=_payload())

    assert response.status_code == 502
    assert "reason=no audio chunks" in caplog.text
    assert "Bonjour professeur." not in caplog.text
