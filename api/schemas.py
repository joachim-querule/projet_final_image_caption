from pydantic import BaseModel


class LoginRequest(BaseModel):
    username: str
    password: str


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in_minutes: int


class RefreshRequest(BaseModel):
    refresh_token: str


class UserResponse(BaseModel):
    username: str


class PredictionResponse(BaseModel):
    filename: str
    content_type: str
    caption: str
    model_version: str
