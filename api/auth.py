import os
from datetime import datetime, timedelta, timezone
from typing import Literal

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer


TokenKind = Literal["access", "refresh"]

security = HTTPBearer()

JWT_SECRET_KEY = os.getenv("JWT_SECRET_KEY", "dev-secret-change-me")
JWT_ALGORITHM = "HS256"
OPERATOR_USERNAME = os.getenv("OPERATOR_USERNAME", "operator")
OPERATOR_PASSWORD = os.getenv("OPERATOR_PASSWORD", "operator123")
ACCESS_TOKEN_EXPIRE_MINUTES = int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "30"))
REFRESH_TOKEN_EXPIRE_DAYS = int(os.getenv("REFRESH_TOKEN_EXPIRE_DAYS", "7"))
USERS = {
    "operator": "operator123",
    "joachim": "motdepasse123",
    "admin": "admin123",
}

# def authenticate_user(username: str, password: str) -> bool:
#     return username == OPERATOR_USERNAME and password == OPERATOR_PASSWORD

def authenticate_user(username: str, password: str) -> bool:
    if username not in USERS:
        return False

    return USERS[username] == password


def create_token(username: str, token_kind: TokenKind) -> str:
    now = datetime.now(timezone.utc)

    if token_kind == "access":
        expires_at = now + timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    else:
        expires_at = now + timedelta(days=REFRESH_TOKEN_EXPIRE_DAYS)

    payload = {
        "sub": username,
        "type": token_kind,
        "iat": int(now.timestamp()),
        "exp": int(expires_at.timestamp()),
    }
    return jwt.encode(payload, JWT_SECRET_KEY, algorithm=JWT_ALGORITHM)


def decode_token(token: str, expected_type: TokenKind) -> dict:
    try:
        payload = jwt.decode(token, JWT_SECRET_KEY, algorithms=[JWT_ALGORITHM])
    except jwt.ExpiredSignatureError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token expire. Reconnectez-vous ou utilisez /auth/refresh.",
        ) from exc
    except jwt.InvalidTokenError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token invalide.",
        ) from exc

    if payload.get("type") != expected_type:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Type de token incorrect.",
        )

    return payload


def get_current_username(
    credentials: HTTPAuthorizationCredentials = Depends(security),
) -> str:
    payload = decode_token(credentials.credentials, expected_type="access")
    username = payload.get("sub")

    if not username:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Utilisateur absent du token.",
        )

    return username
