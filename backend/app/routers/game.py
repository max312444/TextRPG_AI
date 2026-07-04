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
import random
from fastapi import APIRouter, HTTPException
from fastapi.responses import StreamingResponse
from ..schemas import (
    GameMessageRequest, ExploreRequest,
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
    # 직전 4개 메시지(2턴)만 유지 — LLM이 몬스터 조우 맥락을 기억하기 위한 최소값.
    # 수치(HP 등)는 시스템 프롬프트의 DB 값이 항상 우선한다.
    history = await load_message_history(req.player_id, limit=4)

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

@router.post("/explore")
async def api_explore(req: ExploreRequest):
    """
    탐험 액션 — LLM 없이 즉시 랜덤 조우 판정.
    반환:
      { type: "battle", battle: {...} }        — 전투 시작
      { type: "event",  message: "..." }       — 아이템 발견 등
      { type: "safe",   message: "..." }       — 안전 탐험
    """
    from ..database import get_pool
    from ..engine.battle import start_battle as _sb

    pool = await get_pool()
    async with pool.acquire() as conn:
        player = await conn.fetchrow("""
            SELECT p.id, p.story_config_id, p.current_location, p.active_battle_id,
                   p.job_key
            FROM players p WHERE p.id = $1
        """, req.player_id)

        if not player:
            raise HTTPException(404, "플레이어를 찾을 수 없습니다.")

        if player["active_battle_id"]:
            # 이미 전투 중 — 현재 전투 반환
            battle = await conn.fetchrow("""
                SELECT id, monster_key, monster_name,
                       monster_hp, monster_hp_max,
                       monster_atk, monster_def, monster_agi, monster_spd, turns
                FROM battles WHERE id = $1 AND is_active = TRUE
            """, player["active_battle_id"])
            if battle:
                return {"type": "battle", "battle": dict(battle), "battle_id": battle["id"]}

        loc = await conn.fetchrow("""
            SELECT location_type, monster_pool
            FROM locations
            WHERE location_key = $1 AND story_config_id = $2
        """, player["current_location"], player["story_config_id"])

        # 플레이어 팩션 조회
        job_def = await conn.fetchrow(
            "SELECT faction FROM job_definitions WHERE job_key=$1 AND story_config_id=$2",
            player["job_key"], player["story_config_id"]
        )
        player_faction = job_def["faction"] if job_def else "neutral"

    loc_type    = loc["location_type"]   if loc else "field"
    monster_pool = loc["monster_pool"]   if loc and loc["monster_pool"] else []
    if isinstance(monster_pool, str):
        monster_pool = json.loads(monster_pool) if monster_pool else []

    # 마을에서는 전투 없음
    if loc_type == "town" or not monster_pool:
        return {"type": "safe", "message": "마을은 평화롭다. 모험을 떠나려면 필드로 이동하자."}

    # 팩션 기반 몬스터 필터링 — 적대 팩션 + 영물/중립만 조우 가능
    if player_faction not in ("neutral", "jobless"):
        pool2 = await get_pool()
        async with pool2.acquire() as conn2:
            monster_factions = await conn2.fetch(
                "SELECT monster_key, faction FROM monsters WHERE monster_key = ANY($1::text[]) AND story_config_id=$2",
                monster_pool, player["story_config_id"]
            )
        faction_map = {r["monster_key"]: r["faction"] for r in monster_factions}

        ENEMY_FACTIONS = {
            # 무협
            "정파": {"사파", "마교"},
            "사파": {"정파", "마교"},
            "마교": {"정파", "사파"},
            # 판타지
            "왕국": {"어둠"},
            "길드": {"어둠"},
            "어둠": {"왕국", "길드"},
            # 동양 판타지
            "선계": {"요계"},
            "인간계": {"요계"},
            "요계": {"선계", "인간계"},
        }
        allowed = ENEMY_FACTIONS.get(player_faction, set())
        filtered = [
            mk for mk in monster_pool
            if faction_map.get(mk, "neutral") in allowed | {"neutral", "영물"}
        ]
        if filtered:
            monster_pool = filtered

    # 조우 확률 (던전 70%, 일반 필드 50%, 기타 40%)
    rates = {"dungeon": 0.70, "field": 0.50}
    rate = rates.get(loc_type, 0.45)

    if random.random() < rate:
        monster_key = random.choice(monster_pool)
        try:
            battle_result = await _sb(req.player_id, monster_key)
            return {
                "type":   "battle",
                "battle": battle_result,
                "battle_id": battle_result["battle_id"],
            }
        except Exception as e:
            return {"type": "safe", "message": f"탐험 중 오류: {e}"}
    else:
        events = [
            "바람이 불어왔다. 주변은 조용하다.",
            "발자국 소리가 들렸지만 아무것도 없다.",
            "멀리서 짐승 울음소리가 들린다.",
            "오래된 돌 무덤을 발견했지만 특별한 것은 없다.",
            "짧은 탐험 끝에 무사히 돌아왔다.",
        ]
        return {"type": "safe", "message": random.choice(events)}


@router.get("/battle/current/{player_id}")
async def api_get_current_battle(player_id: int):
    """현재 진행 중인 전투 상태 조회 (프론트 전투 UI 초기화용)"""
    pool = await get_pool()
    async with pool.acquire() as conn:
        battle = await conn.fetchrow("""
            SELECT id, monster_key, monster_name,
                   monster_hp, monster_hp_max,
                   monster_atk, monster_def, monster_agi, monster_spd,
                   turns, total_dmg_dealt, total_dmg_taken
            FROM battles
            WHERE player_id = $1 AND is_active = TRUE
            ORDER BY started_at DESC LIMIT 1
        """, player_id)
    if not battle:
        return {"active": False}
    return {"active": True, **dict(battle)}


@router.post("/battle/start")
async def api_start_battle(req: BattleStartRequest):
    result = await _start_battle(req.player_id, req.monster_key)
    if "error" in result:
        raise HTTPException(400, result["error"])
    return result


@router.post("/battle/action")
async def api_battle_action(req: BattleActionRequest):
    try:
        result = await _battle_action(req.player_id, req.action, req.item_id)
    except Exception as e:
        raise HTTPException(500, detail=str(e))
    if "error" in result:
        raise HTTPException(400, detail=result["error"])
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
