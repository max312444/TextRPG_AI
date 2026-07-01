"""
tools.py
AI Agent가 호출할 수 있는 Tool 정의 + 실행 라우터

핵심 원칙:
- LLM은 Tool을 "언제 쓸지"만 결정
- 실제 처리(수치 계산, DB 조회)는 Game Engine / DB가 담당
- LLM은 Tool 결과를 받아 텍스트로 묘사만 함

Tool 목록:
1.  get_player_status    — 플레이어 전체 상태 조회
2.  get_inventory        — 인벤토리 조회
3.  start_battle         — 전투 시작
4.  battle_action        — 전투 턴 처리
5.  use_item             — 전투 외 아이템 사용/장착
6.  move_location        — 맵 이동
7.  npc_interact         — NPC 대화 (페르소나 조회)
8.  update_npc_relation  — NPC 관계도 업데이트
9.  search_memory        — pgvector 기억 검색
10. save_memory          — 이벤트 기억 저장
11. get_asset            — 이미지 에셋 경로 조회
12. promote_job          — 직업 승급
13. event_job_transfer   — 이벤트 직업 전직
14. create_quest         — 퀘스트 생성
15. update_quest         — 퀘스트 진행/완료
"""

import json
from typing import Any
from ..database import get_pool
from ..engine.battle import start_battle, run_turn
from ..engine.game_init import promote_job
from ..engine.skill import (
    get_player_skills as _skill_get_all,
    use_active_skill as _skill_use,
    upgrade_skill as _skill_upgrade,
)
from ..memory.rag import search_memory as rag_search, save_memory as rag_save


# ============================================================
# Tool 스키마 정의 (Claude API tool_use 형식)
# ============================================================

TOOLS = [
    {
        "name": "get_player_status",
        "description": "플레이어의 현재 HP, MP, 스탯, 직업, 레벨, 골드, 상태이상, 위치 정보를 조회한다.",
        "input_schema": {
            "type": "object",
            "properties": {
                "player_id": {"type": "integer", "description": "플레이어 ID"}
            },
            "required": ["player_id"]
        }
    },
    {
        "name": "get_inventory",
        "description": "플레이어의 인벤토리(보유 아이템, 장착 장비)를 조회한다.",
        "input_schema": {
            "type": "object",
            "properties": {
                "player_id": {"type": "integer", "description": "플레이어 ID"}
            },
            "required": ["player_id"]
        }
    },
    {
        "name": "start_battle",
        "description": "몬스터와 전투를 시작한다. 조우 장면 서술 후 반드시 [공격] [아이템] [도주] 선택지를 제시한다. 전투 수치는 절대 임의로 만들지 않는다.",
        "input_schema": {
            "type": "object",
            "properties": {
                "player_id":   {"type": "integer", "description": "플레이어 ID"},
                "monster_key": {"type": "string",  "description": "몬스터 키 (예: slime, goblin)"}
            },
            "required": ["player_id", "monster_key"]
        }
    },
    {
        "name": "battle_action",
        "description": "전투 중 플레이어의 행동을 처리한다. 반드시 이 Tool 결과로만 데미지/승패를 서술한다. 턴당 1회만 호출 가능. 액티브 스킬 사용 시: use_skill 결과의 effect_value를 skill_multiplier에 전달하라.",
        "input_schema": {
            "type": "object",
            "properties": {
                "player_id": {"type": "integer", "description": "플레이어 ID"},
                "action": {
                    "type": "string",
                    "enum": ["attack", "use_item", "flee"],
                    "description": "행동 종류"
                },
                "item_id": {"type": "integer", "description": "use_item 시 사용할 인벤토리 아이템 ID"},
                "skill_multiplier": {"type": "number", "description": "액티브 스킬 사용 시 데미지 배율 (use_skill 결과의 effect_value). 일반 공격은 생략(기본 1.0)."}
            },
            "required": ["player_id", "action"]
        }
    },
    {
        "name": "use_item",
        "description": "전투 외 상황에서 아이템을 사용하거나 장비를 착/탈 한다.",
        "input_schema": {
            "type": "object",
            "properties": {
                "player_id":  {"type": "integer", "description": "플레이어 ID"},
                "item_id":    {"type": "integer", "description": "인벤토리 아이템 ID"},
                "action_type":{"type": "string",  "enum": ["use", "equip", "unequip"], "description": "행동 종류"}
            },
            "required": ["player_id", "item_id", "action_type"]
        }
    },
    {
        "name": "move_location",
        "description": "플레이어를 다른 장소로 이동시킨다. 이동 가능한 방향만 허용된다.",
        "input_schema": {
            "type": "object",
            "properties": {
                "player_id": {"type": "integer", "description": "플레이어 ID"},
                "direction": {
                    "type": "string",
                    "enum": ["north", "south", "east", "west"],
                    "description": "이동 방향"
                }
            },
            "required": ["player_id", "direction"]
        }
    },
    {
        "name": "npc_interact",
        "description": "NPC와 대화하기 위한 페르소나 정보와 관계도를 조회한다. 네임드 NPC는 페르소나 기반으로 대화하고, 일반 NPC는 상황에 맞게 자유롭게 대화한다.",
        "input_schema": {
            "type": "object",
            "properties": {
                "player_id": {"type": "integer", "description": "플레이어 ID"},
                "npc_key":   {"type": "string",  "description": "NPC 키 (예: elder_varyn, blacksmith_goran)"}
            },
            "required": ["player_id", "npc_key"]
        }
    },
    {
        "name": "update_npc_relation",
        "description": "NPC와의 대화/행동 결과에 따라 관계도를 업데이트한다.",
        "input_schema": {
            "type": "object",
            "properties": {
                "player_id":  {"type": "integer", "description": "플레이어 ID"},
                "npc_key":    {"type": "string",  "description": "NPC 키"},
                "delta":      {"type": "integer", "description": "관계도 변화량 (-10 ~ +10)"}
            },
            "required": ["player_id", "npc_key", "delta"]
        }
    },
    {
        "name": "search_memory",
        "description": "현재 상황과 관련된 과거 기억을 pgvector로 검색한다. 스토리 연속성 유지에 사용한다.",
        "input_schema": {
            "type": "object",
            "properties": {
                "player_id": {"type": "integer", "description": "플레이어 ID"},
                "query":     {"type": "string",  "description": "검색할 상황/키워드"}
            },
            "required": ["player_id", "query"]
        }
    },
    {
        "name": "save_memory",
        "description": "중요한 게임 이벤트를 기억으로 저장한다. 전투 결과, NPC 대화, 퀘스트 완료 등.",
        "input_schema": {
            "type": "object",
            "properties": {
                "player_id":   {"type": "integer", "description": "플레이어 ID"},
                "content":     {"type": "string",  "description": "저장할 이벤트 텍스트"},
                "memory_type": {
                    "type": "string",
                    "enum": ["event", "npc_talk", "quest", "session"],
                    "description": "기억 종류"
                }
            },
            "required": ["player_id", "content"]
        }
    },
    {
        "name": "get_asset",
        "description": "현재 상황에 맞는 이미지 에셋 경로를 조회한다. (몬스터, NPC, 배경 이미지)",
        "input_schema": {
            "type": "object",
            "properties": {
                "asset_key": {"type": "string", "description": "에셋 키 (예: monster_slime, npc_elder_varyn, bg_dungeon)"}
            },
            "required": ["asset_key"]
        }
    },
    {
        "name": "promote_job",
        "description": "플레이어의 직업을 다음 단계로 승급시킨다. 스토리 이벤트에서만 호출. 레벨 조건 미충족 시 실패 반환.",
        "input_schema": {
            "type": "object",
            "properties": {
                "player_id": {"type": "integer", "description": "플레이어 ID"}
            },
            "required": ["player_id"]
        }
    },
    {
        "name": "event_job_transfer",
        "description": "특수 이벤트 NPC를 통한 이벤트 직업 전직을 처리한다. 전직 조건 충족 시에만 호출.",
        "input_schema": {
            "type": "object",
            "properties": {
                "player_id":  {"type": "integer", "description": "플레이어 ID"},
                "new_job_key":{"type": "string",  "description": "전직할 직업 키 (예: vampire, dark_knight)"},
                "npc_key":    {"type": "string",  "description": "전직 트리거 NPC 키"}
            },
            "required": ["player_id", "new_job_key", "npc_key"]
        }
    },
    {
        "name": "create_quest",
        "description": "새 퀘스트를 생성한다. NPC가 의뢰하거나 스토리 이벤트로 발생할 때 호출.",
        "input_schema": {
            "type": "object",
            "properties": {
                "player_id":   {"type": "integer", "description": "플레이어 ID"},
                "title":       {"type": "string",  "description": "퀘스트 제목"},
                "description": {"type": "string",  "description": "퀘스트 설명"},
                "quest_type":  {"type": "string",  "enum": ["main", "side", "hidden"], "description": "퀘스트 종류"},
                "objectives":  {"type": "array",   "description": "완료 조건 목록"},
                "exp_reward":  {"type": "integer", "description": "완료 시 EXP 보상"},
                "gold_reward": {"type": "integer", "description": "완료 시 골드 보상"},
                "given_by_npc":{"type": "string",  "description": "의뢰한 NPC 키"}
            },
            "required": ["player_id", "title", "description"]
        }
    },
    {
        "name": "update_quest",
        "description": "퀘스트 진행 상황을 업데이트하거나 완료 처리한다.",
        "input_schema": {
            "type": "object",
            "properties": {
                "player_id": {"type": "integer", "description": "플레이어 ID"},
                "quest_id":  {"type": "integer", "description": "퀘스트 ID"},
                "status":    {"type": "string",  "enum": ["active", "completed", "failed"], "description": "새 상태"}
            },
            "required": ["player_id", "quest_id", "status"]
        }
    },
    {
        "name": "get_skills",
        "description": "플레이어가 보유한 스킬 목록을 조회한다. 전투 전 액티브 스킬 확인, 스킬 강화 전 현황 파악에 사용.",
        "input_schema": {
            "type": "object",
            "properties": {
                "player_id": {"type": "integer", "description": "플레이어 ID"}
            },
            "required": ["player_id"]
        }
    },
    {
        "name": "use_skill",
        "description": "전투 중 액티브 스킬을 발동한다. 스킬 보유 여부와 MP 확인 후 호출. 전투 중에만 사용 가능.",
        "input_schema": {
            "type": "object",
            "properties": {
                "player_id": {"type": "integer", "description": "플레이어 ID"},
                "skill_key": {"type": "string",  "description": "스킬 키 (예: warrior_rage, mage_burst)"}
            },
            "required": ["player_id", "skill_key"]
        }
    },
    {
        "name": "upgrade_skill",
        "description": "상점 또는 NPC를 통해 스킬 레벨을 올린다. 상점 구매 시 골드 소모, NPC는 특별 조건. Lv1→2: 600G, Lv2→3: 2500G.",
        "input_schema": {
            "type": "object",
            "properties": {
                "player_id": {"type": "integer", "description": "플레이어 ID"},
                "skill_key": {"type": "string",  "description": "강화할 스킬 키"},
                "cost_type": {"type": "string",  "enum": ["gold", "npc"], "description": "강화 방법: gold=골드 소모, npc=NPC 특별 조건"}
            },
            "required": ["player_id", "skill_key", "cost_type"]
        }
    },
    {
        "name": "adjust_difficulty",
        "description": "플레이어가 위험한 선택, 어려운 결정, 용감한 행동을 했을 때 난이도를 올린다. 안전한 선택이나 회피 행동 시에는 호출하지 않는다. 난이도가 올라가면 이후 몬스터가 더 강해지고 보상도 더 좋아진다.",
        "input_schema": {
            "type": "object",
            "properties": {
                "player_id": {"type": "integer", "description": "플레이어 ID"},
                "delta":     {"type": "number",  "description": "난이도 변화량. 위험한 선택: +0.05~0.15, 매우 용감한 행동: +0.2. 최소 -0.1, 최대 +0.2"},
                "reason":    {"type": "string",  "description": "난이도 변경 이유 (예: 마교 본산에 단신으로 쳐들어감)"}
            },
            "required": ["player_id", "delta", "reason"]
        }
    },
]


# ============================================================
# Tool 실행 라우터
# ============================================================

async def execute_tool(tool_name: str, tool_input: dict) -> Any:
    """Tool 이름에 따라 적절한 함수 호출"""
    handlers = {
        "get_player_status":   _get_player_status,
        "get_inventory":       _get_inventory,
        "start_battle":        _start_battle,
        "battle_action":       _battle_action,
        "use_item":            _use_item,
        "move_location":       _move_location,
        "npc_interact":        _npc_interact,
        "update_npc_relation": _update_npc_relation,
        "search_memory":       _search_memory,
        "save_memory":         _save_memory,
        "get_asset":           _get_asset,
        "promote_job":         _promote_job,
        "event_job_transfer":  _event_job_transfer,
        "create_quest":        _create_quest,
        "update_quest":        _update_quest,
        "get_skills":          _get_skills,
        "use_skill":           _use_skill,
        "upgrade_skill":       _upgrade_skill,
        "adjust_difficulty":   _adjust_difficulty,
    }

    handler = handlers.get(tool_name)
    if not handler:
        return {"error": f"알 수 없는 Tool: {tool_name}"}

    try:
        return await handler(**tool_input)
    except Exception as e:
        import traceback
        print(f"[TOOL ERROR] {tool_name}({tool_input}): {e}")
        traceback.print_exc()
        return {"error": str(e)}


# ============================================================
# 1. get_player_status
# ============================================================

async def _get_player_status(player_id: int) -> dict:
    pool = await get_pool()
    async with pool.acquire() as conn:
        p = await conn.fetchrow("""
            SELECT p.*,
                   sc.name as story_name, sc.theme
            FROM players p
            JOIN story_configs sc ON sc.id = p.story_config_id
            WHERE p.id = $1
        """, player_id)

    if not p:
        return {"error": "플레이어를 찾을 수 없습니다."}

    location_name = p["current_location"]
    async with pool.acquire() as conn:
        loc = await conn.fetchrow("""
            SELECT name FROM locations
            WHERE location_key = $1 AND story_config_id = $2
        """, p["current_location"], p["story_config_id"])
        if loc:
            location_name = loc["name"]

    return {
        "player_id":      p["id"],
        "name":           p["name"],
        "story":          p["story_name"],
        "job_key":        p["job_key"],
        "job_name":       p["job_name"],
        "job_tier":       p["job_tier"],
        "level":          p["level"],
        "exp":            p["exp"],
        "exp_next":       p["exp_next"],
        "gold":           p["gold"],
        "hp":             p["hp"],
        "hp_max":         p["hp_max"],
        "mp":             p["mp"],
        "mp_max":         p["mp_max"],
        "atk":            p["atk"],
        "def":            p["def"],
        "agi":            p["agi"],
        "spd":            p["spd"],
        "stat_points":    p["stat_points"],
        "status_effects": p["status_effects"] or {},
        "location":       location_name,
        "in_battle":      p["active_battle_id"] is not None,
        "difficulty":     round(float(p["difficulty"]) if p["difficulty"] else 1.0, 2),
    }


# ============================================================
# 2. get_inventory
# ============================================================

async def _get_inventory(player_id: int) -> dict:
    pool = await get_pool()
    async with pool.acquire() as conn:
        items = await conn.fetch("""
            SELECT * FROM inventory
            WHERE player_id = $1
            ORDER BY is_equipped DESC, acquired_at ASC
        """, player_id)

    equipped = []
    bag      = []
    for item in items:
        entry = {
            "id":          item["id"],
            "item_key":    item["item_key"],
            "name":        item["item_name"],
            "type":        item["item_type"],
            "slot":        item["slot"],
            "quantity":    item["quantity"],
            "is_equipped": item["is_equipped"],
            "atk_bonus":   item["atk_bonus"],
            "def_bonus":   item["def_bonus"],
            "agi_bonus":   item["agi_bonus"],
            "spd_bonus":   item["spd_bonus"],
            "heal_amount": item["heal_amount"],
        }
        if item["is_equipped"]:
            equipped.append(entry)
        else:
            bag.append(entry)

    return {"equipped": equipped, "bag": bag}


# ============================================================
# 3. start_battle
# ============================================================

async def _start_battle(player_id: int, monster_key: str) -> dict:
    import random as _rand
    pool = await get_pool()

    async with pool.acquire() as conn:
        player = await conn.fetchrow(
            "SELECT story_config_id, current_location, active_battle_id FROM players WHERE id = $1",
            player_id
        )
        if not player:
            return {"error": "플레이어를 찾을 수 없습니다."}

        # 이미 전투 중이면 현재 전투 상태 반환 (새 전투 시작 안 함)
        if player["active_battle_id"]:
            battle = await conn.fetchrow(
                "SELECT * FROM battles WHERE id = $1 AND is_active = TRUE",
                player["active_battle_id"]
            )
            if battle:
                return {
                    "battle_id":      battle["id"],
                    "monster_name":   battle["monster_name"],
                    "monster_hp":     battle["monster_hp"],
                    "monster_hp_max": battle["monster_hp_max"],
                    "message":        f"이미 {battle['monster_name']}과(와) 전투 중이다!",
                    "choices": ["공격한다", "아이템을 사용한다", "도주를 시도한다"],
                }

        monster = await conn.fetchrow(
            "SELECT monster_key FROM monsters WHERE monster_key = $1 AND story_config_id = $2",
            monster_key, player["story_config_id"]
        )

        # 키가 없으면 현재 위치의 몬스터 풀에서 랜덤 선택
        if not monster:
            loc = await conn.fetchrow(
                "SELECT monster_pool FROM locations WHERE location_key = $1 AND story_config_id = $2",
                player["current_location"], player["story_config_id"]
            )
            m_pool = loc["monster_pool"] if loc and loc["monster_pool"] else []
            if isinstance(m_pool, str):
                import json as _json
                m_pool = _json.loads(m_pool) if m_pool else []
            if m_pool:
                monster_key = _rand.choice(m_pool)
            else:
                return {"error": "이 위치에는 몬스터가 없습니다."}

    result = await start_battle(player_id, monster_key)
    return {
        **result,
        "message": f"{result['monster_name']}이(가) 나타났다!",
        "choices": ["공격한다", "아이템을 사용한다", "도주를 시도한다"],
    }


# ============================================================
# 4. battle_action
# ============================================================

async def _battle_action(player_id: int, action: str, item_id: int = None, skill_multiplier: float = 1.0) -> dict:
    try:
        result = await run_turn(player_id, action, item_id, skill_multiplier)
    except ValueError as e:
        return {"error": str(e)}
    except Exception as e:
        import traceback; traceback.print_exc()
        return {"error": f"전투 처리 오류: {e}"}

    # TurnResult → dict 직렬화
    output = {
        "player_dmg":        result.player_dmg,
        "is_crit":           result.is_crit,
        "player_dodged":     result.player_dodged,
        "monster_dmg":       result.monster_dmg,
        "monster_dodged":    result.monster_dodged,
        "player_status_dmg": result.player_status_dmg,
        "new_player_status": result.new_player_status,
        "new_monster_status":result.new_monster_status,
        "item_used":         result.item_used,
        "item_heal":         result.item_heal,
        "flee_success":      result.flee_success,
        "player_hp_after":   result.player_hp_after,
        "player_hp_max":     result.player_hp_max,
        "monster_hp_after":  result.monster_hp_after,
        "monster_hp_max":    result.monster_hp_max,
        "is_battle_over":    result.is_battle_over,
        "result":            result.result,
        "total_dmg_dealt":   result.total_dmg_dealt,
        "total_dmg_taken":   result.total_dmg_taken,
        "turn_number":       result.turn_number,
    }

    # 전투 종료 시 보상 정보 추가
    if result.is_battle_over and result.result == "win":
        output["reward"] = {
            "exp_gained":          result.exp_gained,
            "gold_gained":         result.gold_gained,
            "item_dropped":        result.item_dropped,
            "leveled_up":          result.leveled_up,
            "new_level":           result.new_level,
            "stat_points_gained":  result.stat_points_gained,
        }
    elif result.is_battle_over and result.result == "lose":
        output["defeat_message"] = "쓰러졌다. 골드의 일부를 잃었다."

    # 전투 중 선택지 (전투 끝나지 않았을 때만)
    if not result.is_battle_over:
        if "stun" in result.new_player_status:
            output["choices"] = ["(행동 불가 - CC 상태)", "아이템을 사용한다", "도주를 시도한다"]
        else:
            output["choices"] = ["공격한다", "아이템을 사용한다", "도주를 시도한다"]

    return output


# ============================================================
# 5. use_item (전투 외)
# ============================================================

async def _use_item(player_id: int, item_id: int, action_type: str) -> dict:
    pool = await get_pool()
    async with pool.acquire() as conn:
        item = await conn.fetchrow(
            "SELECT * FROM inventory WHERE id = $1 AND player_id = $2",
            item_id, player_id
        )
        if not item:
            return {"error": "아이템을 찾을 수 없습니다."}

        player = await conn.fetchrow(
            "SELECT hp, hp_max FROM players WHERE id = $1", player_id
        )

        if action_type == "use" and item["item_type"] == "consumable":
            heal = item["heal_amount"]
            new_hp = min(player["hp_max"], player["hp"] + heal)
            await conn.execute(
                "UPDATE players SET hp = $1 WHERE id = $2", new_hp, player_id
            )
            if item["quantity"] <= 1:
                await conn.execute("DELETE FROM inventory WHERE id = $1", item_id)
            else:
                await conn.execute(
                    "UPDATE inventory SET quantity = quantity - 1 WHERE id = $1", item_id
                )
            return {"used": item["item_name"], "healed": heal, "hp_after": new_hp}

        elif action_type == "equip" and item["slot"]:
            # 슬롯 최대 수 체크
            slot_limits = {"ring": 4, "necklace": 2}
            max_equip   = slot_limits.get(item["slot"], 1)
            equipped_count = await conn.fetchval("""
                SELECT COUNT(*) FROM inventory
                WHERE player_id = $1 AND slot = $2 AND is_equipped = TRUE
            """, player_id, item["slot"])

            if equipped_count >= max_equip:
                # 가장 오래된 장비 해제
                oldest = await conn.fetchrow("""
                    SELECT id, atk_bonus, def_bonus, agi_bonus, spd_bonus, hp_bonus, mp_bonus
                    FROM inventory
                    WHERE player_id = $1 AND slot = $2 AND is_equipped = TRUE
                    ORDER BY acquired_at ASC LIMIT 1
                """, player_id, item["slot"])
                if oldest:
                    await conn.execute(
                        "UPDATE inventory SET is_equipped = FALSE WHERE id = $1", oldest["id"]
                    )
                    await conn.execute("""
                        UPDATE players SET
                            atk = GREATEST(0, atk - $1), def = GREATEST(0, def - $2),
                            agi = GREATEST(0, agi - $3), spd = GREATEST(0, spd - $4),
                            hp_max = GREATEST(1, hp_max - $5), mp_max = GREATEST(0, mp_max - $6)
                        WHERE id = $7
                    """, oldest["atk_bonus"], oldest["def_bonus"],
                         oldest["agi_bonus"], oldest["spd_bonus"],
                         oldest["hp_bonus"],  oldest["mp_bonus"], player_id)

            # 장착
            await conn.execute(
                "UPDATE inventory SET is_equipped = TRUE WHERE id = $1", item_id
            )
            await conn.execute("""
                UPDATE players SET
                    atk = atk + $1, def = def + $2,
                    agi = agi + $3, spd = spd + $4,
                    hp_max = hp_max + $5, mp_max = mp_max + $6
                WHERE id = $7
            """, item["atk_bonus"], item["def_bonus"],
                 item["agi_bonus"], item["spd_bonus"],
                 item["hp_bonus"],  item["mp_bonus"], player_id)

            return {"equipped": item["item_name"], "slot": item["slot"]}

        elif action_type == "unequip" and item["is_equipped"]:
            await conn.execute(
                "UPDATE inventory SET is_equipped = FALSE WHERE id = $1", item_id
            )
            await conn.execute("""
                UPDATE players SET
                    atk = GREATEST(0, atk - $1), def = GREATEST(0, def - $2),
                    agi = GREATEST(0, agi - $3), spd = GREATEST(0, spd - $4),
                    hp_max = GREATEST(1, hp_max - $5), mp_max = GREATEST(0, mp_max - $6)
                WHERE id = $7
            """, item["atk_bonus"], item["def_bonus"],
                 item["agi_bonus"], item["spd_bonus"],
                 item["hp_bonus"],  item["mp_bonus"], player_id)
            return {"unequipped": item["item_name"]}

    return {"error": "처리할 수 없는 요청입니다."}


# ============================================================
# 6. move_location
# ============================================================

async def _move_location(player_id: int, direction: str) -> dict:
    pool = await get_pool()
    async with pool.acquire() as conn:
        player = await conn.fetchrow(
            "SELECT current_location, story_config_id FROM players WHERE id = $1", player_id
        )
        if not player:
            return {"error": "플레이어를 찾을 수 없습니다."}

        current = await conn.fetchrow("""
            SELECT * FROM locations
            WHERE location_key = $1 AND story_config_id = $2
        """, player["current_location"], player["story_config_id"])

        if not current:
            return {"error": "현재 위치 정보를 찾을 수 없습니다."}

        next_key = current[direction]  # north/south/east/west
        if not next_key:
            return {
                "success": False,
                "message": f"그 방향으로는 이동할 수 없습니다.",
                "available_directions": _get_available_dirs(current),
            }

        next_loc = await conn.fetchrow("""
            SELECT * FROM locations
            WHERE location_key = $1 AND story_config_id = $2
        """, next_key, player["story_config_id"])

        if not next_loc:
            return {"error": "이동할 장소를 찾을 수 없습니다."}

        await conn.execute(
            "UPDATE players SET current_location = $1, updated_at = NOW() WHERE id = $2",
            next_key, player_id
        )

    return {
        "success":   True,
        "from":      current["name"],
        "to":        next_loc["name"],
        "location_key": next_key,
        "description":  next_loc["description"],
        "location_type":next_loc["location_type"],
        "bg_image_key": next_loc["bg_image_key"],
        "available_directions": _get_available_dirs(next_loc),
        "monster_pool": next_loc["monster_pool"] or [],
    }


def _get_available_dirs(location) -> list:
    dirs = []
    for d in ["north", "south", "east", "west"]:
        if location[d]:
            dirs.append(d)
    return dirs


# ============================================================
# 7. npc_interact
# ============================================================

async def _npc_interact(player_id: int, npc_key: str) -> dict:
    pool = await get_pool()
    async with pool.acquire() as conn:
        player = await conn.fetchrow(
            "SELECT story_config_id FROM players WHERE id = $1", player_id
        )

        npc = await conn.fetchrow("""
            SELECT * FROM npc_definitions
            WHERE npc_key = $1 AND story_config_id = $2
        """, npc_key, player["story_config_id"])

        if not npc:
            # 일반 NPC — 페르소나 없음, LLM이 자유 생성
            return {
                "npc_key":  npc_key,
                "npc_type": "generic",
                "message":  "일반 NPC입니다. 세계관에 맞게 자유롭게 대화를 생성하세요.",
            }

        # 관계도 조회 (없으면 0)
        rel = await conn.fetchrow("""
            SELECT score, interaction_count FROM npc_relationships
            WHERE player_id = $1 AND npc_key = $2
        """, player_id, npc_key)

        score = rel["score"] if rel else 0

        # 비밀 공개 여부 판단
        threshold = npc["secret_threshold"] or 70
        reveal_secrets = score >= threshold
        secrets = npc["secrets"] if reveal_secrets else []

        # 관계도 카테고리
        if score >= 80:    rel_label = "매우 친밀"
        elif score >= 50:  rel_label = "친밀"
        elif score >= 20:  rel_label = "중립"
        elif score >= 0:   rel_label = "낯선 사이"
        else:              rel_label = "적대"

        # 마지막 대화 시간 업데이트
        await conn.execute("""
            INSERT INTO npc_relationships (player_id, npc_key, score, interaction_count, last_talked_at)
            VALUES ($1, $2, 0, 1, NOW())
            ON CONFLICT (player_id, npc_key) DO UPDATE
            SET interaction_count = npc_relationships.interaction_count + 1,
                last_talked_at = NOW()
        """, player_id, npc_key)

    return {
        "npc_key":          npc["npc_key"],
        "name":             npc["name"],
        "npc_type":         npc["npc_type"],
        "role":             npc["role"],
        "personality":      npc["personality"],
        "speech_style":     npc["speech_style"],
        "background":       npc["background"],
        "knowledge":        npc["knowledge"] or [],
        "secrets":          secrets,           # 관계도 충족 시만 공개
        "relationship":     rel_label,
        "relationship_score": score,
        "portrait_key":     npc["portrait_key"],
        "system_prompt_hint": (
            f"너는 {npc['name']}이다. "
            f"성격: {npc['personality']} "
            f"말투: {npc['speech_style']} "
            f"현재 플레이어와의 관계: {rel_label}({score}/100). "
            f"절대로 페르소나를 벗어나지 마라. "
            f"선택지 없이 자유 대화로 응답하라."
        )
    }


# ============================================================
# 8. update_npc_relation
# ============================================================

async def _update_npc_relation(player_id: int, npc_key: str, delta: int) -> dict:
    delta = max(-10, min(10, delta))  # -10 ~ +10 클램프
    pool = await get_pool()
    async with pool.acquire() as conn:
        await conn.execute("""
            INSERT INTO npc_relationships (player_id, npc_key, score, interaction_count)
            VALUES ($1, $2, $3, 0)
            ON CONFLICT (player_id, npc_key) DO UPDATE
            SET score = LEAST(100, GREATEST(-100, npc_relationships.score + $3))
        """, player_id, npc_key, delta)

        new_score = await conn.fetchval("""
            SELECT score FROM npc_relationships
            WHERE player_id = $1 AND npc_key = $2
        """, player_id, npc_key)

    return {"npc_key": npc_key, "delta": delta, "new_score": new_score}


# ============================================================
# 9. search_memory
# ============================================================

async def _search_memory(player_id: int, query: str) -> dict:
    memories = await rag_search(player_id, query, top_k=3)
    return {
        "memories": memories,
        "count":    len(memories),
    }


# ============================================================
# 10. save_memory
# ============================================================

async def _save_memory(player_id: int, content: str, memory_type: str = "event") -> dict:
    await rag_save(player_id, content, memory_type)
    return {"saved": True, "content": content[:50] + "..."}


# ============================================================
# 11. get_asset
# ============================================================

async def _get_asset(asset_key: str) -> dict:
    pool = await get_pool()
    async with pool.acquire() as conn:
        asset = await conn.fetchrow(
            "SELECT * FROM game_assets WHERE asset_key = $1", asset_key
        )

    if not asset or not asset["file_path"]:
        return {
            "asset_key":    asset_key,
            "file_path":    None,
            "is_generated": False,
            "message":      "이미지 아직 미생성 (텍스트만 출력)",
        }

    return {
        "asset_key":    asset["asset_key"],
        "file_path":    asset["file_path"],
        "asset_type":   asset["asset_type"],
        "is_generated": asset["is_generated"],
    }


# ============================================================
# 12. promote_job
# ============================================================

async def _promote_job(player_id: int) -> dict:
    return await promote_job(player_id)


# ============================================================
# 13. event_job_transfer
# ============================================================

async def _event_job_transfer(player_id: int, new_job_key: str, npc_key: str) -> dict:
    """이벤트 직업 전직 처리. 무직에서 전직 시 스탯 리셋 + 포인트 환급."""
    from ..engine.game_init import (
        JOB_STATS, JOB_TIER_NAMES, calc_job_stats, BASE_STATS, calc_exp_threshold
    )

    pool = await get_pool()
    async with pool.acquire() as conn:
        player = await conn.fetchrow(
            "SELECT job_key, job_tier, level, atk, def, agi, spd, hp_max, mp_max, stat_points FROM players WHERE id = $1",
            player_id
        )

        if not player:
            return {"success": False, "message": "플레이어를 찾을 수 없습니다."}

        job_def = await conn.fetchrow("""
            SELECT job_type FROM job_definitions WHERE job_key = $1
        """, new_job_key)

        if not job_def or job_def["job_type"] != "event":
            return {"success": False, "message": "이벤트 전직 가능한 직업이 아닙니다."}

        new_bonus = calc_job_stats(new_job_key, 1)
        new_job_name = JOB_TIER_NAMES[new_job_key][1]
        stat_reset = False

        if player["job_key"] == "jobless":
            # 무직 → 전직: 스탯을 BASE로 리셋하고 포인트 전부 환급
            refund_points = (player["level"] - 1) * 4
            await conn.execute("""
                UPDATE players SET
                    job_key = $1, job_tier = 1, job_name = $2,
                    atk    = $3 + $9,
                    def    = $4 + $10,
                    agi    = $5 + $11,
                    spd    = $6 + $12,
                    hp_max = $7 + $13,  hp = LEAST(hp, $7 + $13),
                    mp_max = $8 + $14,  mp = LEAST(mp, $8 + $14),
                    stat_points = $15,
                    exp_next = $16,
                    updated_at = NOW()
                WHERE id = $17
            """,
                new_job_key, new_job_name,
                BASE_STATS["atk"], BASE_STATS["def"],
                BASE_STATS["agi"], BASE_STATS["spd"],
                BASE_STATS["hp_max"], BASE_STATS["mp_max"],
                new_bonus["atk"], new_bonus["def"],
                new_bonus["agi"], new_bonus["spd"],
                new_bonus["hp_bonus"], new_bonus["mp_bonus"],
                refund_points,
                calc_exp_threshold(player["level"], 1),
                player_id,
            )
            stat_reset = True
        else:
            # 일반 전직: 기존 직업 보너스 제거 → 새 직업 보너스 적용
            old_bonus = calc_job_stats(player["job_key"], player["job_tier"])
            await conn.execute("""
                UPDATE players SET
                    job_key  = $1, job_tier = 1, job_name = $2,
                    atk    = GREATEST(1, atk    - $3  + $9),
                    def    = GREATEST(1, def    - $4  + $10),
                    agi    = GREATEST(1, agi    - $5  + $11),
                    spd    = GREATEST(1, spd    - $6  + $12),
                    hp_max = GREATEST(50, hp_max - $7  + $13),
                    mp_max = GREATEST(0,  mp_max - $8  + $14),
                    updated_at = NOW()
                WHERE id = $15
            """,
                new_job_key, new_job_name,
                old_bonus["atk"],      old_bonus["def"],
                old_bonus["agi"],      old_bonus["spd"],
                old_bonus["hp_bonus"], old_bonus["mp_bonus"],
                new_bonus["atk"],      new_bonus["def"],
                new_bonus["agi"],      new_bonus["spd"],
                new_bonus["hp_bonus"], new_bonus["mp_bonus"],
                player_id,
            )

    msg = f"'{new_job_name}'(으)로 전직했습니다!"
    if stat_reset:
        msg += f" 스탯이 초기화되었습니다. 분배 가능 포인트: {refund_points}"

    return {
        "success":      True,
        "new_job_key":  new_job_key,
        "new_job_name": new_job_name,
        "stat_reset":   stat_reset,
        "message":      msg,
        "triggered_by": npc_key,
    }


# ============================================================
# 14. create_quest
# ============================================================

async def _create_quest(
    player_id: int,
    title: str,
    description: str,
    quest_type: str = "side",
    objectives: list = None,
    exp_reward: int = 0,
    gold_reward: int = 0,
    given_by_npc: str = None,
) -> dict:
    pool = await get_pool()
    async with pool.acquire() as conn:
        player = await conn.fetchrow(
            "SELECT story_config_id FROM players WHERE id = $1", player_id
        )
        quest_id = await conn.fetchval("""
            INSERT INTO quests (
                player_id, story_config_id, title, description,
                quest_type, status, objectives, exp_reward, gold_reward, given_by_npc
            ) VALUES ($1, $2, $3, $4, $5, 'active', $6, $7, $8, $9)
            RETURNING id
        """,
            player_id,
            player["story_config_id"],
            title, description, quest_type,
            json.dumps(objectives or []),
            exp_reward, gold_reward, given_by_npc,
        )

    return {
        "quest_id":    quest_id,
        "title":       title,
        "quest_type":  quest_type,
        "exp_reward":  exp_reward,
        "gold_reward": gold_reward,
    }


# ============================================================
# 15. update_quest
# ============================================================

async def _update_quest(player_id: int, quest_id: int, status: str) -> dict:
    pool = await get_pool()
    async with pool.acquire() as conn:
        quest = await conn.fetchrow(
            "SELECT * FROM quests WHERE id = $1 AND player_id = $2", quest_id, player_id
        )
        if not quest:
            return {"error": "퀘스트를 찾을 수 없습니다."}

        import datetime
        completed_at = datetime.datetime.utcnow() if status == "completed" else None
        await conn.execute("""
            UPDATE quests SET status = $1, completed_at = $3
            WHERE id = $2
        """, status, quest_id, completed_at)

        reward = {}
        if status == "completed":
            # 보상 지급
            await conn.execute("""
                UPDATE players SET
                    exp  = exp  + $1,
                    gold = gold + $2
                WHERE id = $3
            """, quest["exp_reward"], quest["gold_reward"], player_id)
            reward = {
                "exp_gained":  quest["exp_reward"],
                "gold_gained": quest["gold_reward"],
            }

    return {
        "quest_id": quest_id,
        "title":    quest["title"],
        "status":   status,
        "reward":   reward,
    }


# ============================================================
# 16. adjust_difficulty
# ============================================================

async def _adjust_difficulty(player_id: int, delta: float, reason: str = "") -> dict:
    """난이도 배율 조정 (0.5~2.0 범위)"""
    delta = max(-0.1, min(0.2, delta))
    pool = await get_pool()
    async with pool.acquire() as conn:
        new_diff = await conn.fetchval("""
            UPDATE players
            SET difficulty = LEAST(2.0, GREATEST(0.5, COALESCE(difficulty, 1.0) + $1))
            WHERE id = $2
            RETURNING difficulty
        """, delta, player_id)

    return {
        "player_id":      player_id,
        "delta":          round(delta, 2),
        "new_difficulty": round(float(new_diff), 2),
    }


# ============================================================
# 17. get_skills
# ============================================================

async def _get_skills(player_id: int) -> dict:
    """플레이어 보유 스킬 목록 조회"""
    skills = await _skill_get_all(player_id)
    passive = [s for s in skills if s["skill_type"] == "passive"]
    active  = [s for s in skills if s["skill_type"] == "active"]
    return {
        "passive_skills": passive,
        "active_skills":  active,
        "total":          len(skills),
    }


# ============================================================
# 18. use_skill
# ============================================================

async def _use_skill(player_id: int, skill_key: str) -> dict:
    """액티브 스킬 발동 (전투 중 사용)"""
    return await _skill_use(player_id, skill_key)


# ============================================================
# 19. upgrade_skill
# ============================================================

async def _upgrade_skill(player_id: int, skill_key: str, cost_type: str = "gold") -> dict:
    """스킬 레벨업 (상점/NPC)"""
    return await _skill_upgrade(player_id, skill_key, cost_type)
    