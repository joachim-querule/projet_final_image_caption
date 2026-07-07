from fastapi import Depends, FastAPI, File, HTTPException, UploadFile, status
from fastapi.middleware.cors import CORSMiddleware

from api.auth import (
    ACCESS_TOKEN_EXPIRE_MINUTES,
    authenticate_user,
    create_token,
    decode_token,
    get_current_username,
)
from api.model_service import MODEL_VERSION, generate_caption, read_and_validate_image,infer_caption
from api.schemas import (
    LoginRequest,
    PredictionResponse,
    RefreshRequest,
    TokenResponse,
    UserResponse,
)


app = FastAPI(
    title="API de generation de legende",
    description="API REST protegee pour generer une legende a partir d'une image.",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:8501", "http://127.0.0.1:8501"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "model_version": MODEL_VERSION}


@app.post("/auth/login", response_model=TokenResponse)
def login(payload: LoginRequest) -> TokenResponse:
    if not authenticate_user(payload.username, payload.password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Identifiants incorrects.",
        )

    return TokenResponse(
        access_token=create_token(payload.username, token_kind="access"),
        refresh_token=create_token(payload.username, token_kind="refresh"),
        expires_in_minutes=ACCESS_TOKEN_EXPIRE_MINUTES,
    )


@app.post("/auth/refresh", response_model=TokenResponse)
def refresh_token(payload: RefreshRequest) -> TokenResponse:
    decoded = decode_token(payload.refresh_token, expected_type="refresh")
    username = decoded["sub"]

    return TokenResponse(
        access_token=create_token(username, token_kind="access"),
        refresh_token=create_token(username, token_kind="refresh"),
        expires_in_minutes=ACCESS_TOKEN_EXPIRE_MINUTES,
    )


@app.get("/me", response_model=UserResponse)
def me(username: str = Depends(get_current_username)) -> UserResponse:
    return UserResponse(username=username)


@app.post("/predict", response_model=PredictionResponse)
async def predict_caption(
    file: UploadFile = File(...),
    ) -> PredictionResponse:
    image = await read_and_validate_image(file)
    caption = infer_caption(image=image)

    return PredictionResponse(
        filename=file.filename or "image",
        content_type=file.content_type or "unknown",
        caption=caption,
        model_version=MODEL_VERSION,
    )
