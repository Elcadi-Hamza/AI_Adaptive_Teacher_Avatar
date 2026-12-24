import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api.routes.auth import router
from app.core import firebase_auth


@pytest.fixture
def client():
    app = FastAPI()
    app.include_router(router, prefix="/api")
    return TestClient(app)


def test_auth_me_requires_a_bearer_token(client):
    response = client.get("/api/auth/me")

    assert response.status_code == 401
    assert response.headers["www-authenticate"] == "Bearer"


def test_auth_me_rejects_an_invalid_firebase_token(client, monkeypatch):
    def reject_token(_token):
        raise firebase_auth.FirebaseTokenInvalid

    monkeypatch.setattr(firebase_auth, "verify_firebase_id_token", reject_token)

    response = client.get(
        "/api/auth/me",
        headers={"Authorization": "Bearer invalid-token"},
    )

    assert response.status_code == 401
    assert response.json()["detail"] == "Firebase ID token is invalid or expired."


def test_auth_me_reports_unavailable_firebase_credentials(client, monkeypatch):
    def unavailable(_token):
        raise firebase_auth.FirebaseAuthUnavailable

    monkeypatch.setattr(firebase_auth, "verify_firebase_id_token", unavailable)

    response = client.get(
        "/api/auth/me",
        headers={"Authorization": "Bearer some-token"},
    )

    assert response.status_code == 503


def test_auth_me_returns_only_verified_user_fields(client, monkeypatch):
    monkeypatch.setattr(
        firebase_auth,
        "verify_firebase_id_token",
        lambda _token: {
            "uid": "firebase-user-1",
            "email": "teacher@example.com",
            "email_verified": True,
            "admin": True,
        },
    )

    response = client.get(
        "/api/auth/me",
        headers={"Authorization": "Bearer verified-token"},
    )

    assert response.status_code == 200
    assert response.json() == {
        "uid": "firebase-user-1",
        "email": "teacher@example.com",
        "email_verified": True,
    }
