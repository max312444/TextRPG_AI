"""
skill.py
스킬 시스템 엔진

패시브 스킬: 레벨/승급 조건 충족 시 자동 해금, 전투 엔진이 수치 반영
액티브 스킬: 전투 중 플레이어가 선택 가능 (보유 시에만 선택지에 표시)
스킬 강화:  상점/NPC 경유, 골드 또는 아이템 조건 필요

주요 함수:
  grant_job_skills(player_id, job_key, tier) → 직업/단계별 스킬 자동 지급
  get_player_skills(player_id)               → 보유 스킬 목록
  get_passive_bonuses(player_id)             → 패시브 효과 합산 ({atk_pct, ...})
  get_active_skills(player_id, mp)           → 사용 가능한 액티브 스킬 목록
  use_active_skill(player_id, skill_key)     → 액티브 스킬 발동 (MP 소모)
  upgrade_skill(player_id, skill_key, ...)   → 스킬 레벨업 (상점/NPC)
"""

from ..database import get_pool


# ============================================================
# 스킬 해금 비용 (레벨 1→2, 2→3)
# ============================================================
UPGRADE_GOLD_COST = {
    1: 600,     # Lv1 → Lv2
    2: 2500,    # Lv2 → Lv3
}


# ============================================================
# 1. 직업/단계별 스킬 자동 해금
# ============================================================

async def grant_job_skills(player_id: int, job_key: str, tier: int) -> list[str]:
    """
    직업과 현재 단계(tier)에 맞는 스킬을 자동으로 지급한다.
    이미 보유한 스킬은 건너뛴다.
    반환: 새로 지급된 skill_key 목록
    """
    pool = await get_pool()

    async with pool.acquire() as conn:
        # 현재 플레이어 레벨 조회
        player = await conn.fetchrow(
            "SELECT level FROM players WHERE id = $1", player_id
        )
        if not player:
            return []

        player_level = player["level"]

        # 해금 조건: unlock_tier <= tier AND unlock_level <= player_level
        skills_to_grant = await conn.fetch("""
            SELECT skill_key FROM skill_definitions
            WHERE job_key = $1
              AND unlock_tier <= $2
              AND unlock_level <= $3
        """, job_key, tier, player_level)

        if not skills_to_grant:
            return []

        skill_keys = [r["skill_key"] for r in skills_to_grant]
        granted = []

        for sk in skill_keys:
            try:
                await conn.execute("""
                    INSERT INTO player_skills (player_id, skill_key, skill_level)
                    VALUES ($1, $2, 1)
                    ON CONFLICT (player_id, skill_key) DO NOTHING
                """, player_id, sk)
                granted.append(sk)
            except Exception:
                pass

    return granted


# ============================================================
# 2. 레벨업 시 새 스킬 체크 (레벨 기반 해금)
# ============================================================

async def check_level_skills(player_id: int, new_level: int) -> list[str]:
    """
    레벨업 후 새로 해금되는 스킬을 체크하고 지급.
    반환: 새로 해금된 skill_key 목록
    """
    pool = await get_pool()

    async with pool.acquire() as conn:
        player = await conn.fetchrow(
            "SELECT job_key, job_tier FROM players WHERE id = $1", player_id
        )
        if not player:
            return []

        # 이번 레벨에서 새로 해금되는 스킬 (기존 보유 제외)
        new_skills = await conn.fetch("""
            SELECT sd.skill_key FROM skill_definitions sd
            WHERE sd.job_key = $1
              AND sd.unlock_tier <= $2
              AND sd.unlock_level = $3
              AND NOT EXISTS (
                  SELECT 1 FROM player_skills ps
                  WHERE ps.player_id = $4 AND ps.skill_key = sd.skill_key
              )
        """, player["job_key"], player["job_tier"], new_level, player_id)

        granted = []
        for row in new_skills:
            await conn.execute("""
                INSERT INTO player_skills (player_id, skill_key, skill_level)
                VALUES ($1, $2, 1)
                ON CONFLICT DO NOTHING
            """, player_id, row["skill_key"])
            granted.append(row["skill_key"])

    return granted


# ============================================================
# 3. 보유 스킬 전체 조회
# ============================================================

async def get_player_skills(player_id: int) -> list[dict]:
    """
    플레이어가 보유한 모든 스킬 목록을 반환.
    각 스킬에 정의 정보 + 현재 레벨 포함.
    """
    pool = await get_pool()

    async with pool.acquire() as conn:
        rows = await conn.fetch("""
            SELECT ps.skill_key, ps.skill_level,
                   sd.name, sd.description, sd.skill_type, sd.job_key,
                   sd.mp_cost, sd.max_level,
                   sd.atk_pct, sd.def_pct, sd.agi_pct, sd.spd_pct,
                   sd.hp_pct, sd.mp_pct,
                   sd.effect_type, sd.effect_value
            FROM player_skills ps
            JOIN skill_definitions sd ON sd.skill_key = ps.skill_key
            WHERE ps.player_id = $1
            ORDER BY sd.skill_type DESC, ps.skill_level DESC
        """, player_id)

    result = []
    for r in rows:
        entry = {
            "skill_key":    r["skill_key"],
            "name":         r["name"],
            "description":  r["description"],
            "skill_type":   r["skill_type"],   # 'passive' | 'active'
            "skill_level":  r["skill_level"],
            "max_level":    r["max_level"],
            "mp_cost":      r["mp_cost"],
            "effect_type":  r["effect_type"],
            "effect_value": r["effect_value"],
        }

        if r["skill_type"] == "passive":
            # 현재 레벨 기준 실제 보너스 계산
            lvl = r["skill_level"]
            entry["passive_bonus"] = {
                "atk_pct": round(r["atk_pct"] * lvl * 100, 1),
                "def_pct": round(r["def_pct"] * lvl * 100, 1),
                "agi_pct": round(r["agi_pct"] * lvl * 100, 1),
                "spd_pct": round(r["spd_pct"] * lvl * 100, 1),
                "hp_pct":  round(r["hp_pct"]  * lvl * 100, 1),
                "mp_pct":  round(r["mp_pct"]  * lvl * 100, 1),
            }
        elif r["skill_type"] == "active":
            # 현재 레벨 기준 효과값
            lvl = r["skill_level"]
            entry["active_effect"] = round(r["effect_value"] + 0.15 * (lvl - 1), 2)

        result.append(entry)

    return result


# ============================================================
# 4. 패시브 보너스 합산 (전투 엔진용)
# ============================================================

async def get_passive_bonuses(player_id: int) -> dict:
    """
    플레이어의 모든 패시브 스킬 효과를 합산하여 반환.
    반환 형식: {"atk_pct": 0.14, "def_pct": 0.06, "agi_pct": 0.0, ...}
    (전투 엔진에서 player["atk"] * (1 + bonus["atk_pct"]) 형태로 사용)
    """
    pool = await get_pool()

    async with pool.acquire() as conn:
        rows = await conn.fetch("""
            SELECT sd.atk_pct, sd.def_pct, sd.agi_pct, sd.spd_pct,
                   sd.hp_pct, sd.mp_pct, ps.skill_level
            FROM player_skills ps
            JOIN skill_definitions sd ON sd.skill_key = ps.skill_key
            WHERE ps.player_id = $1 AND sd.skill_type = 'passive'
        """, player_id)

    bonus = {"atk_pct": 0.0, "def_pct": 0.0, "agi_pct": 0.0,
             "spd_pct": 0.0, "hp_pct": 0.0, "mp_pct": 0.0}

    for r in rows:
        lvl = r["skill_level"]
        bonus["atk_pct"] += r["atk_pct"] * lvl
        bonus["def_pct"] += r["def_pct"] * lvl
        bonus["agi_pct"] += r["agi_pct"] * lvl
        bonus["spd_pct"] += r["spd_pct"] * lvl
        bonus["hp_pct"]  += r["hp_pct"]  * lvl
        bonus["mp_pct"]  += r["mp_pct"]  * lvl

    return bonus


# ============================================================
# 5. 사용 가능한 액티브 스킬 조회
# ============================================================

async def get_active_skills(player_id: int, current_mp: int) -> list[dict]:
    """
    현재 MP로 사용 가능한 액티브 스킬 목록 반환.
    전투 선택지 생성에 사용.
    """
    pool = await get_pool()

    async with pool.acquire() as conn:
        rows = await conn.fetch("""
            SELECT ps.skill_key, ps.skill_level,
                   sd.name, sd.mp_cost, sd.effect_type, sd.effect_value
            FROM player_skills ps
            JOIN skill_definitions sd ON sd.skill_key = ps.skill_key
            WHERE ps.player_id = $1 AND sd.skill_type = 'active'
        """, player_id)

    result = []
    for r in rows:
        lvl = r["skill_level"]
        effect = round(r["effect_value"] + 0.15 * (lvl - 1), 2)
        result.append({
            "skill_key":   r["skill_key"],
            "name":        r["name"],
            "skill_level": lvl,
            "mp_cost":     r["mp_cost"],
            "can_use":     current_mp >= r["mp_cost"],
            "effect_type": r["effect_type"],
            "effect_value": effect,
        })

    return result


# ============================================================
# 6. 액티브 스킬 발동
# ============================================================

async def use_active_skill(player_id: int, skill_key: str) -> dict:
    """
    액티브 스킬 발동.
    - 스킬 보유 확인
    - MP 충분 확인
    - MP 소모
    - 효과 계산 반환 (실제 데미지/힐 적용은 battle.py에서)
    """
    pool = await get_pool()

    async with pool.acquire() as conn:
        ps = await conn.fetchrow("""
            SELECT ps.skill_level, sd.name, sd.mp_cost,
                   sd.effect_type, sd.effect_value
            FROM player_skills ps
            JOIN skill_definitions sd ON sd.skill_key = ps.skill_key
            WHERE ps.player_id = $1 AND ps.skill_key = $2
        """, player_id, skill_key)

        if not ps:
            return {"success": False, "message": "해당 스킬을 보유하지 않습니다."}

        player = await conn.fetchrow(
            "SELECT mp, mp_max FROM players WHERE id = $1", player_id
        )

        if player["mp"] < ps["mp_cost"]:
            return {
                "success": False,
                "message": f"MP 부족! 필요 MP: {ps['mp_cost']}, 현재 MP: {player['mp']}",
            }

        # MP 소모
        new_mp = player["mp"] - ps["mp_cost"]
        await conn.execute(
            "UPDATE players SET mp = $1 WHERE id = $2", new_mp, player_id
        )

    lvl = ps["skill_level"]
    effect = round(ps["effect_value"] + 0.15 * (lvl - 1), 2)

    return {
        "success":      True,
        "skill_key":    skill_key,
        "name":         ps["name"],
        "mp_consumed":  ps["mp_cost"],
        "mp_after":     new_mp,
        "effect_type":  ps["effect_type"],
        "effect_value": effect,
        # battle.py에서 이 값을 데미지 배율로 사용
        # "damage_bonus": effect → atk * effect
        # "heal": effect → hp_max * effect
    }


# ============================================================
# 7. 스킬 강화 (레벨업)
# ============================================================

async def upgrade_skill(
    player_id: int,
    skill_key: str,
    cost_type: str = "gold",  # "gold" | "npc"
) -> dict:
    """
    스킬 레벨 업그레이드.
    - "gold": 골드 소모 (상점)
    - "npc": 특별 NPC 조건 (골드 + 아이템 불필요, NPC가 직접 승인)

    강화 비용:
      Lv1 → Lv2: 600G
      Lv2 → Lv3: 2500G
    """
    pool = await get_pool()

    async with pool.acquire() as conn:
        ps = await conn.fetchrow("""
            SELECT ps.skill_level, sd.name, sd.max_level
            FROM player_skills ps
            JOIN skill_definitions sd ON sd.skill_key = ps.skill_key
            WHERE ps.player_id = $1 AND ps.skill_key = $2
        """, player_id, skill_key)

        if not ps:
            return {"success": False, "message": "해당 스킬을 보유하지 않습니다."}

        current_level = ps["skill_level"]
        max_level     = ps["max_level"]

        if current_level >= max_level:
            return {
                "success": False,
                "message": f"이미 최대 레벨({max_level})입니다.",
            }

        gold_cost = UPGRADE_GOLD_COST.get(current_level, 9999)

        if cost_type == "gold":
            player = await conn.fetchrow(
                "SELECT gold FROM players WHERE id = $1", player_id
            )
            if player["gold"] < gold_cost:
                return {
                    "success": False,
                    "message": f"골드 부족! 필요: {gold_cost}G, 보유: {player['gold']}G",
                }
            # 골드 차감
            await conn.execute(
                "UPDATE players SET gold = gold - $1 WHERE id = $2",
                gold_cost, player_id
            )

        # 스킬 레벨업
        new_level = current_level + 1
        await conn.execute("""
            UPDATE player_skills SET skill_level = $1
            WHERE player_id = $2 AND skill_key = $3
        """, new_level, player_id, skill_key)

    return {
        "success":     True,
        "skill_key":   skill_key,
        "name":        ps["name"],
        "old_level":   current_level,
        "new_level":   new_level,
        "gold_spent":  gold_cost if cost_type == "gold" else 0,
        "message":     f"'{ps['name']}' Lv.{new_level}로 강화되었습니다!",
    }


# ============================================================
# 8. 전체 직업 스킬 목록 (보유 + 잠긴 스킬)
# ============================================================

async def get_all_job_skills(player_id: int) -> dict:
    """
    해당 직업의 모든 스킬(보유 + 아직 잠긴)을 반환.
    스킬 창 UI에서 목표 스킬을 미리 확인할 수 있도록 한다.
    """
    pool = await get_pool()
    async with pool.acquire() as conn:
        player = await conn.fetchrow(
            "SELECT job_key, job_tier, level FROM players WHERE id = $1", player_id
        )
        if not player:
            return {"owned": [], "locked": []}

        rows = await conn.fetch("""
            SELECT sd.skill_key, sd.name, sd.description, sd.skill_type,
                   sd.unlock_tier, sd.unlock_level, sd.max_level,
                   sd.mp_cost, sd.effect_type, sd.effect_value,
                   sd.atk_pct, sd.def_pct, sd.agi_pct, sd.spd_pct, sd.hp_pct, sd.mp_pct,
                   ps.skill_level
            FROM skill_definitions sd
            LEFT JOIN player_skills ps
              ON ps.skill_key = sd.skill_key AND ps.player_id = $1
            WHERE sd.job_key = $2
            ORDER BY sd.unlock_tier, sd.unlock_level, sd.skill_type DESC
        """, player_id, player["job_key"])

    owned  = []
    locked = []
    for r in rows:
        skill = {
            "skill_key":    r["skill_key"],
            "name":         r["name"],
            "description":  r["description"],
            "skill_type":   r["skill_type"],
            "unlock_tier":  r["unlock_tier"],
            "unlock_level": r["unlock_level"],
            "max_level":    r["max_level"],
            "mp_cost":      r["mp_cost"],
            "effect_type":  r["effect_type"],
            "effect_value": r["effect_value"],
        }
        if r["skill_level"] is not None:
            skill["skill_level"] = r["skill_level"]
            if r["skill_type"] == "passive":
                lvl = r["skill_level"]
                skill["passive_bonus"] = {
                    "atk_pct": round(r["atk_pct"] * lvl * 100, 1),
                    "def_pct": round(r["def_pct"] * lvl * 100, 1),
                    "agi_pct": round(r["agi_pct"] * lvl * 100, 1),
                    "spd_pct": round(r["spd_pct"] * lvl * 100, 1),
                    "hp_pct":  round(r["hp_pct"]  * lvl * 100, 1),
                    "mp_pct":  round(r["mp_pct"]  * lvl * 100, 1),
                }
            else:
                skill["active_effect"] = round(r["effect_value"] + 0.15 * (r["skill_level"] - 1), 2)
            owned.append(skill)
        else:
            locked.append(skill)

    return {"owned": owned, "locked": locked}
