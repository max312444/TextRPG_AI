"""
routers/game.py
게임 플레이 API

POST /game/message          — 게임 입력 → SSE 스트리밍 응답
GET  /game/{id}/history     — 메시지 히스토리
POST /game/battle/start     — 전투 시작
POST /game/battle/action    — 전투 턴 실행
POST /game/item/use         — 아이템 사용/장착
POST /game/move             — 맵 이동
GET  /game/npc/{player_id}/{npc_key} — NPC 페르소나 조회
POST /game/npc/relation     — NPC 관계도 업데이트
GET  /game/stories          — 세계관 목록
"""

import json
from fastapi import APIRouter, HTTPException
from fastapi.responses import StreamingResponse
from ..schemas import (
    GameMessageRequest,
    BattleStartRequest, BattleActionRequest,
    UseItemRequest, MoveLocationRequest,
    NpcRelationRequest, SaveMemoryRequest,
)
from ..agent.agent import stream_response, save_message, load_message_history
from ..agent.tools import (
    _start_battle, _battle_action, _use_item,
    _move_location, _npc_interact, _update_npc_relation,
    _search_memory, _save_memory,
)
from ..database import get_pool

router = APIRouter(prefix="/game", tags=["game"])


# ============================================================
# 메인 게임 입력 → SSE 스트리밍
# ============================================================

@router.post("/message")
async def api_game_message(req: GameMessageRequest):
    """
    플레이어 텍스트 입력을 받아 GM 응답을 SSE로 스트리밍.

    응답 형식 (NDJSON):
      {"type":"text","data":"..."}
      {"type":"tool_result","tool":"...","data":{}}
      {"type":"done","data":null}
    """
    # 메시지 히스토리 로드
    history = await load_message_history(req.player_id, limit=20)

    async def event_stream():
        full_response = ""
        async for chunk in stream_response(req.player_id, req.message, history):
            yield chunk
            # 텍스트 청크 누적
            try:
                parsed = json.loads(chunk.strip())
                if parsed.get("type") == "text":
                    full_response += parsed.get("data", "")
            except Exception:
                pass

        # DB에 플레이어 입력 + GM 응답 저장
        await save_message(req.player_id, "user",      req.message)
        await save_message(req.player_id, "assistant", full_response)

    return StreamingResponse(
        event_stream(),
        media_type="application/x-ndjson",
        headers={
            "Cache-Control":               "no-cache",
            "X-Accel-Buffering":           "no",
            "Access-Control-Allow-Origin": "*",
        }
    )


# ============================================================
# 히스토리
# ============================================================

@router.get("/{player_id}/history")
async def api_get_history(player_id: int, limit: int = 50):
    pool = await get_pool()
    async with pool.acquire() as conn:
        rows = await conn.fetch("""
            SELECT role, content, created_at
            FROM game_messages
            WHERE player_id = $1
            ORDER BY created_at DESC
            LIMIT $2
        """, player_id, limit)
    return [
        {"role": r["role"], "content": r["content"], "created_at": r["created_at"].isoformat()}
        for r in reversed(rows)
    ]


# ============================================================
# 전투
# ============================================================

@router.post("/battle/start")
async def api_start_battle(req: BattleStartRequest):
    result = await _start_battle(req.player_id, req.monster_key)
    if "error" in result:
        raise HTTPException(400, result["error"])
    return result


@router.post("/battle/action")
async def api_battle_action(req: BattleActionRequest):
    result = await _battle_action(req.player_id, req.action, req.item_id)
    if "error" in result:
        raise HTTPException(400, result["error"])
    return result


# ============================================================
# 아이템
# ============================================================

@router.post("/item/use")
async def api_use_item(req: UseItemRequest):
    result = await _use_item(req.player_id, req.item_id, req.action_type)
    if "error" in result:
        raise HTTPException(400, result["error"])
    return result


# ============================================================
# 이동
# ============================================================

@router.post("/move")
async def api_move(req: MoveLocationRequest):
    result = await _move_location(req.player_id, req.direction)
    if "error" in result:
        raise HTTPException(400, result["error"])
    return result


# ============================================================
# NPC
# ============================================================

@router.get("/npc/{player_id}/{npc_key}")
async def api_npc_interact(player_id: int, npc_key: str):
    result = await _npc_interact(player_id, npc_key)
    if "error" in result:
        raise HTTPException(404, result["error"])
    return result


@router.post("/npc/relation")
async def api_update_npc_relation(req: NpcRelationRequest):
    result = await _update_npc_relation(req.player_id, req.npc_key, req.delta)
    if "error" in result:
        raise HTTPException(400, result["error"])
    return result


# ============================================================
# 기억
# ============================================================

@router.get("/memory/{player_id}")
async def api_search_memory(player_id: int, q: str, top_k: int = 3):
    result = await _search_memory(player_id, q)
    return result


@router.post("/memory")
async def api_save_memory(req: SaveMemoryRequest):
    result = await _save_memory(req.player_id, req.content, req.memory_type)
    return result


# ============================================================
# 세계관 목록
# ============================================================

@router.get("/stories")
async def api_get_stories():
    pool = await get_pool()
    async with pool.acquire() as conn:
        rows = await conn.fetch("""
            SELECT id, name, theme, description
            FROM story_configs
            ORDER BY id
        """)
    return [dict(r) for r in rows]
