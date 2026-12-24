from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from fastapi import FastAPI, Depends
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session
from sqlalchemy import text

from app.database.session import get_db
from app.api.routes.auth import router as auth_router
from app.api.routes.avatar_tts import (
    router as avatar_tts_router,
    warn_if_local_tts_auth_bypass_enabled,
)
from app.api.routes.students import router as students_router
from app.api.routes.progress import router as progress_router 
from app.api.routes.quizzes import router as quiz_router
from app.api.routes.perception import router as perception_router
from app.api.routes.speech import router as speech_router
from app.api.routes.chat import router as chat_router
from app.api.routes.ws import router as ws_router
from app.api.routes.mathematics import router as math_router
from app.api.routes.sessions import router as sessions_router


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncGenerator[None, None]:
    warn_if_local_tts_auth_bypass_enabled()
    yield

app = FastAPI(
    title="AI Adaptive Teacher API",
    description="Backend API for the AI Adaptive Teacher Avatar project",
    version="1.0.0",
    lifespan=lifespan,
)




# Allow communication with the Angular frontend
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:4200",
        "http://127.0.0.1:4200"
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["X-Sample-Rate", "X-Audio-Duration", "X-Synthesis-Time"]
)


# Register the student routes
app.include_router(
    students_router,
    prefix="/api"
)

app.include_router(progress_router, prefix="/api")
app.include_router(auth_router, prefix="/api")
app.include_router(avatar_tts_router, prefix="/api")
app.include_router(quiz_router, prefix="/api")
app.include_router(perception_router, prefix="/api")
app.include_router(speech_router, prefix="/api")
app.include_router(chat_router, prefix="/api")
app.include_router(ws_router)
app.include_router(math_router, prefix="/api")
app.include_router(sessions_router, prefix="/api")


# Basic API test
@app.get("/health")
def health_check():
    return {"status": "API is running"}


# Database connection test through FastAPI
@app.get("/health/db")
def database_health(db: Session = Depends(get_db)):
    db.execute(text("SELECT 1"))
    return {
        "status": "Database connected successfully"
    }