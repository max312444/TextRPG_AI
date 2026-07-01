"""
schemas.py
API 요청/응답 Pydantic 스키마
"""

from typing import Optional, Any
from pydantic import BaseModel, Field


# ============================================================
# 플레이어 생성
# ============================================================

class CreatePlayerRequest(BaseModel):
    story_config_id: int            = Field(..., description="세계관 ID (1=판타지, 2=무협, 3=동양판타지)")
    name:            Optional[str]  = Field(None, description="캐릭터 이름 (없으면 랜덤)")
    job_key:         Optional[str]  = Field(None, description="직업 키 (없으면 가챠)")

class CreatePlayerResponse(BaseModel):
    player_id:  int
    name:       str
    job_name:   str
    job_key:    str
    is_gacha:   bool
    story_name: str
    message:    str


# ============================================================
# 게임 메시지 (채팅 입력/출력)
# ============================================================

class GameMessageRequest(BaseModel):
    player_id: int
    message:   str = Field(..., max_length=500)

class GameMessageResponse(BaseModel):
    player_id: int
    response:  str     # 스트리밍 응답이 아닌 경우 사용


# ============================================================
# 스탯 분배
# ============================================================

class StatDistributionRequest(BaseModel):
    player_id:    int
    atk:          int = 0
    def_:         int = Field(0, alias="def")
    agi:          int = 0
    spd:          int = 0
    hp_bonus:     int = 0
    mp_bonus:     int = 0

    class Config:
        populate_by_name = True


# ============================================================
# 직업 승급
# ============================================================

class PromoteJobResponse(BaseModel):
    success:      bool
    new_job_name: Optional[str]
    new_tier:     Optional[int]
    message:      str


# ============================================================
# 전투
# ============================================================

class BattleStartRequest(BaseModel):
    player_id:   int
    monster_key: str

class BattleActionRequest(BaseModel):
    player_id: int
    action:    str = Field(..., pattern="^(attack|use_item|flee)$")
    item_id:   Optional[int] = None


# ============================================================
# 아이템 사용
# ============================================================

class UseItemRequest(BaseModel):
    player_id:   int
    item_id:     int
    action_type: str = Field(..., pattern="^(use|equip|unequip)$")


# ============================================================
# 이동
# ============================================================

class MoveLocationRequest(BaseModel):
    player_id: int
    direction: str = Field(..., pattern="^(north|south|east|west)$")


# ============================================================
# NPC 관계
# ============================================================

class NpcRelationRequest(BaseModel):
    player_id: int
    npc_key:   str
    delta:     int = Field(..., ge=-10, le=10)


# ============================================================
# 기억
# ============================================================

class SaveMemoryRequest(BaseModel):
    player_id:   int
    content:     str
    memory_type: str = "event"


# ============================================================
# 퀘스트
# ============================================================

class CreateQuestRequest(BaseModel):
    player_id:    int
    title:        str
    description:  str
    quest_type:   str = "side"
    objectives:   list[Any] = []
    exp_reward:   int = 0
    gold_reward:  int = 0
    given_by_npc: Optional[str] = None

class UpdateQuestRequest(BaseModel):
    player_id: int
    quest_id:  int
    status:    str = Field(..., pattern="^(active|completed|failed)$")


# ============================================================
# 공통 응답
# ============================================================

class ExploreRequest(BaseModel):
    player_id: int

class SuccessResponse(BaseModel):
    success: bool = True
    message: str  = "OK"

class ErrorResponse(BaseModel):
    success: bool = False
    error:   str
