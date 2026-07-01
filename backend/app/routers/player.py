"""
routers/player.py
플레이어 관련 REST API 엔드포인트

POST /player/create          — 캐릭터 생성
GET  /player/{id}/status     — 상태 조회
GET  /player/{id}/inventory  — 인벤토리 조회
POST /player/{id}/stats      — 스탯 수동 분배
GET  /player/{id}/stats/recommend — 스탯 추천
POST /player/{id}/promote    — 직업 승급
DELETE /player/{id}          — 캐릭터 삭제
"""

from fastapi import APIRouter, HTTPException
from ..schemas import (
    CreatePlayerRequest, CreatePlayerResponse,
    StatDistributionRequest, PromoteJobResponse,
    SuccessResponse, ErrorResponse,
)
from ..engine.game_init import (
    create_player, delete_player,
    promote_job, distribute_stat_points, recommend_stat_points,
)
from ..agent.tools import _get_player_status, _get_inventory
from ..engine.skill import get_player_skills, get_all_job_skills

router = APIRouter(prefix="/player", tags=["player"])


@router.post("/create", response_model=CreatePlayerResponse)
async def api_create_player(req: CreatePlayerRequest):
    """
    새 캐릭터 생성.
    - job_key 없으면 가챠 (일반직 100 + 히든 가중치)
    - name 없으면 세계관 랜덤 이름
    """
    result = await create_player(
        story_config_id=req.story_config_id,
        name=req.name,
        job_key=req.job_key,
    )
    return CreatePlayerResponse(**result)


@router.get("/{player_id}/status")
async def api_get_status(player_id: int):
    status = await _get_player_status(player_id)
    if "error" in status:
        raise HTTPException(404, status["error"])
    return status


@router.get("/{player_id}/inventory")
async def api_get_inventory(player_id: int):
    return await _get_inventory(player_id)


@router.post("/{player_id}/stats")
async def api_distribute_stats(player_id: int, req: StatDistributionRequest):
    """스탯 수동 분배 (stat_points 소진)"""
    distribution = {
        k: v for k, v in {
            "atk":    req.atk,
            "def":    req.def_,
            "agi":    req.agi,
            "spd":    req.spd,
            "hp_max": req.hp_bonus,
            "mp_max": req.mp_bonus,
        }.items() if v > 0
    }
    result = await distribute_stat_points(player_id, distribution)
    if not result.get("success"):
        raise HTTPException(400, result.get("message", "분배 실패"))
    return result


@router.get("/{player_id}/stats/recommend")
async def api_recommend_stats(player_id: int):
    """직업/전투 패턴 기반 스탯 추천"""
    return await recommend_stat_points(player_id)


@router.post("/{player_id}/promote", response_model=PromoteJobResponse)
async def api_promote_job(player_id: int):
    """직업 승급 (레벨 조건 충족 시)"""
    result = await promote_job(player_id)
    return PromoteJobResponse(**result)


@router.get("/{player_id}/skills")
async def api_get_skills(player_id: int):
    """보유 스킬 목록 조회 (패시브/액티브 분리)"""
    skills = await get_player_skills(player_id)
    return {
        "passive_skills": [s for s in skills if s["skill_type"] == "passive"],
        "active_skills":  [s for s in skills if s["skill_type"] == "active"],
    }


@router.get("/{player_id}/skills/all")
async def api_get_all_skills(player_id: int):
    """직업 전체 스킬 목록 (보유 + 잠긴 스킬) — 스킬 창 UI용"""
    return await get_all_job_skills(player_id)


@router.delete("/{player_id}", response_model=SuccessResponse)
async def api_delete_player(player_id: int):
    """캐릭터 삭제 (CASCADE로 연관 데이터 전부 삭제)"""
    await delete_player(player_id)
    return SuccessResponse(message="캐릭터가 삭제되었습니다.")
