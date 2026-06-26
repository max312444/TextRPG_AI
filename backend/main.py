"""
main.py
FastAPI 앱 엔트리포인트
"""

from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.database import get_pool, close_pool
from app.routers.player import router as player_router
from app.routers.game   import router as game_router


@asynccontextmanager
async def lifespan(app: FastAPI):
    # 시작: DB 풀 초기화
    await get_pool()
    yield
    # 종료: 풀 해제
    await close_pool()


app = FastAPI(
    title="TextRPG_AI",
    description="LLM 기반 텍스트 RPG 백엔드",
    version="1.0.0",
    lifespan=lifespan,
)

# CORS (Vue.js 개발 서버)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://localhost:3000"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# 라우터
app.include_router(player_router)
app.include_router(game_router)


@app.get("/health")
async def health():
    return {"status": "ok"}
