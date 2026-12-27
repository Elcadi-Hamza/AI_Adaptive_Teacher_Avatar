import os
import threading
from typing import Annotated, Any

import firebase_admin
from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from firebase_admin import auth, credentials
from firebase_admin.exceptions import FirebaseError
from google.auth.exceptions import GoogleAuthError

_APP_NAME = "adaptive-teacher-api"
_APP_LOCK = threading.Lock()
_bearer_scheme = HTTPBearer(auto_error=False)


class FirebaseAuthUnavailable(Exception):
    pass


class FirebaseTokenInvalid(Exception):
    pass


def _get_firebase_app() -> firebase_admin.App:
    try:
        return firebase_admin.get_app(_APP_NAME)
    except ValueError:
        pass

    project_id = os.getenv("FIREBASE_PROJECT_ID")
    if not project_id:
        raise FirebaseAuthUnavailable("FIREBASE_PROJECT_ID is not configured.")

    with _APP_LOCK:
        try:
            return firebase_admin.get_app(_APP_NAME)
        except ValueError:
            try:
                return firebase_admin.initialize_app(
                    credentials.ApplicationDefault(),
                    options={"projectId": project_id},
                    name=_APP_NAME,
                )
            except (FirebaseError, GoogleAuthError, ValueError) as error:
                raise FirebaseAuthUnavailable(
                    "Firebase Admin credentials are unavailable."
                ) from error


def verify_firebase_id_token(token: str) -> dict[str, Any]:
    app = _get_firebase_app()
    try:
        decoded_token = auth.verify_id_token(
            token,
            app=app,
            check_revoked=True,
        )
    except (
        auth.InvalidIdTokenError,
        auth.ExpiredIdTokenError,
        auth.RevokedIdTokenError,
        auth.UserDisabledError,
        auth.UserNotFoundError,
        ValueError,
    ) as error:
        raise FirebaseTokenInvalid from error
    except (FirebaseError, GoogleAuthError) as error:
        raise FirebaseAuthUnavailable from error

    if not decoded_token.get("uid"):
        raise FirebaseTokenInvalid
    return decoded_token


def get_current_user(
    credentials: Annotated[
        HTTPAuthorizationCredentials | None,
        Depends(_bearer_scheme),
    ],
) -> dict[str, Any]:
    if credentials is None:
        raise HTTPException(
            status_code=401,
            detail="Bearer token required.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    try:
        return verify_firebase_id_token(credentials.credentials)
    except FirebaseTokenInvalid:
        raise HTTPException(
            status_code=401,
            detail="Firebase ID token is invalid or expired.",
            headers={"WWW-Authenticate": "Bearer"},
        ) from None
    except FirebaseAuthUnavailable:
        raise HTTPException(
            status_code=503,
            detail="Firebase authentication is not configured or available.",
        ) from None
