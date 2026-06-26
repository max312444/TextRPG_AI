"""
battle.py
전투 시스템 — Game Engine 담당 (수치 계산 전담)

핵심 원칙:
- LLM은 이 파일 결과를 받아 텍스트로만 묘사
- 수치 계산, 상태이상, 승패 판정은 여기서만 처리
- 전투 종료 판정이 날 때만 결과 반환 (is_battle_over=True)

전투 흐름:
1. start_battle()  — 전투 시작, battles 테이블 생성
2. run_turn()      — 매 턴 처리 (공격/아이템/도주)
3. _apply_victory() — 승리 처리 (EXP, 골드, 드롭)
4. _apply_defeat()  — 패배 처리
"""

import random
import json
from dataclasses import dataclass, field
from typing import Optional
from ..database import get_pool


# ============================================================
# 데이터 클래스
# ============================================================

@dataclass
class TurnResult:
    """한 턴의 전투 결과"""
    # 플레이어 → 몬스터
    player_dmg:      int  = 0
    is_crit:         bool = False
    player_dodged:   bool = False   # 몬스터 공격을 플레이어가 회피

    # 몬스터 → 플레이어
    monster_dmg:     int  = 0
    monster_dodged:  bool = False   # 플레이어 공격을 몬스터가 회피

    # 상태이상 발동 피해
    player_status_dmg:  int = 0     # 플레이어가 받은 상태이상 피해
    monster_status_dmg: int = 0     # 몬스터가 받은 상태이상 피해 (독 묻히기 등)

    # 상태이상 변화
    new_player_status:  dict = field(default_factory=dict)  # 새로 붙은 상태이상
    new_monster_status: dict = field(default_factory=dict)

    # 아이템 사용 결과
    item_used:       Optional[str] = None
    item_heal:       int = 0

    # 도주 결과
    flee_success:    bool = False

    # 플레이어 HP 상태 (턴 후)
    player_hp_after:   int = 0
    player_hp_max:     int = 0
    monster_hp_after:  int = 0
    monster_hp_max:    int = 0

    # 전투 종료 여부
    is_battle_over:  bool = False
    result:          Optional[str] = None  # "win" | "lose" | "flee"

    # 승리 보상 (is_battle_over=True + result="win" 일 때만)
    exp_gained:      int = 0
    gold_gained:     int = 0
    item_dropped:    Optional[dict] = None  # {"item_key", "name", "slot"}
    leveled_up:      bool = False
    new_level:       int = 0
    stat_points_gained: int = 0

    # 전투 누적 통계 (UI 표시용)
    total_dmg_dealt: int = 0
    total_dmg_taken: int = 0
    turn_number:     int = 0


@dataclass
class BattleState:
    """전투 중 상태 스냅샷 (DB 조회 결과)"""
    battle_id:      int
    player_id:      int
    monster_key:    str
    monster_name:   str
    monster_hp:     int
    monster_hp_max: int
    monster_atk:    int
    monster_def:    int
    monster_agi:    int
    monster_spd:    int
    monster_status: dict
    total_dmg_dealt: int
    total_dmg_taken: int
    turns:          int


# ============================================================
# 데미지 계산
# ============================================================

def _calc_damage(
    atk:      int,
    def_:     int,
    agi:      int,
    target_agi: int,
    target_status: dict,
    attacker_status: dict,
) -> tuple[int, bool, bool]:
    """
    데미지 계산
    반환: (damage, is_crit, is_dodge)
    """
    # 1. 회피 판정 (방어자 AGI 기반)
    # 빙결 상태면 회피 불가
    if "freeze" in target_status:
        dodge_chance = 0.0
    else:
        dodge_chance = min(0.35, target_agi * 0.015)

    if random.random() < dodge_chance:
        return 0, False, True   # 회피 성공

    # 2. 기본 데미지
    base = max(1, atk - def_)

    # 3. ±20% 편차
    variance = random.uniform(0.8, 1.2)
    damage = int(base * variance)

    # 4. 크리티컬 (공격자 AGI 기반)
    crit_chance = min(0.30, agi * 0.02)
    is_crit = random.random() < crit_chance
    if is_crit:
        damage = int(damage * 1.5)

    # 5. 상태이상 보정
    # 공격자 출혈 → 공격력 -15%
    if "bleeding" in attacker_status:
        damage = int(damage * 0.85)

    # 방어자 기절 → 받는 피해 +30%
    if "stun" in target_status:
        damage = int(damage * 1.3)

    # 방어자 화상 → 방어력 -20% (base 재계산)
    if "burn" in target_status:
        damage = int(damage * 1.2)

    return max(1, damage), is_crit, False


def _apply_status_effects(entity_hp: int, entity_hp_max: int, status: dict) -> tuple[int, dict, int]:
    """
    상태이상 발동 및 턴 감소
    반환: (new_hp, updated_status, total_status_dmg)
    """
    total_dmg = 0
    updated = {}

    for effect, data in status.items():
        turns_left = data.get("turns", 0)
        if turns_left <= 0:
            continue  # 만료된 것은 제거

        if effect == "bleeding":
            dmg = 5
            entity_hp = max(0, entity_hp - dmg)
            total_dmg += dmg
        elif effect == "poison":
            dmg = 3
            entity_hp = max(0, entity_hp - dmg)
            total_dmg += dmg
        elif effect == "burn":
            dmg = 4
            entity_hp = max(0, entity_hp - dmg)
            total_dmg += dmg

        # 턴 감소, 남은 턴 있으면 유지
        new_turns = turns_left - 1
        if new_turns > 0:
            updated[effect] = {"turns": new_turns}
        # 0이 되면 딕셔너리에서 제외 → 상태이상 해제

    # stun, freeze는 데미지 없이 턴만 감소
    for effect in ["stun", "freeze"]:
        if effect in status:
            turns_left = status[effect].get("turns", 0) - 1
            if turns_left > 0:
                updated[effect] = {"turns": turns_left}

    return entity_hp, updated, total_dmg


def _roll_monster_status(status_skills: list, target_status: dict) -> dict:
    """
    몬스터 상태이상 스킬 발동 여부 판정
    status_skills: [{"status": "bleeding", "chance": 0.3, "duration": 3}]
    """
    new_status = dict(target_status)
    for skill in status_skills:
        status_name = skill.get("status")
        chance      = skill.get("chance", 0)
        duration    = skill.get("duration", 2)
        if random.random() < chance:
            # 이미 걸려 있으면 더 긴 쪽으로 갱신
            existing = new_status.get(status_name, {}).get("turns", 0)
            new_status[status_name] = {"turns": max(existing, duration)}
    return new_status


# ============================================================
# 레벨 스케일링
# ============================================================

def _scale_monster_stats(monster: dict, player_level: int, difficulty: float) -> dict:
    """
    몬스터 스탯을 플레이어 레벨 + 난이도에 맞게 스케일링.
    level_range의 중간값 대비 플레이어 레벨로 배율 계산.
    difficulty(1.0=기본, 최대 2.0)는 어려운 선택 시 AI가 올림.
    """
    lr = monster["level_range"]
    if lr:
        mid_level = (lr.lower + lr.upper) / 2
    else:
        mid_level = player_level

    raw_scale = player_level / max(1, mid_level)
    scale = max(0.8, min(2.5, raw_scale * difficulty))

    return {
        "hp":  max(10,  int(monster["hp"]  * scale)),
        "atk": max(3,   int(monster["atk"] * scale)),
        "def": max(1,   int(monster["def"] * scale)),
        "agi": max(1,   int(monster["agi"] * scale)),
        "spd": max(1,   int(monster["spd"] * scale)),
    }


# ============================================================
# 전투 시작
# ============================================================

async def start_battle(player_id: int, monster_key: str) -> dict:
    """
    전투 시작
    - 기존 활성 전투 종료 (비정상 종료 처리)
    - 몬스터 정보 조회 + 플레이어 레벨/난이도 기반 스케일링
    - battles 테이블에 새 전투 생성
    """
    pool = await get_pool()

    async with pool.acquire() as conn:
        # 기존 활성 전투 강제 종료
        await conn.execute("""
            UPDATE battles SET is_active = FALSE, result = 'interrupted', ended_at = NOW()
            WHERE player_id = $1 AND is_active = TRUE
        """, player_id)

        player = await conn.fetchrow(
            "SELECT story_config_id, level, difficulty FROM players WHERE id = $1",
            player_id
        )
        if not player:
            raise ValueError(f"플레이어 {player_id}를 찾을 수 없습니다.")

        monster = await conn.fetchrow("""
            SELECT * FROM monsters
            WHERE monster_key = $1 AND story_config_id = $2
        """, monster_key, player["story_config_id"])

        if not monster:
            raise ValueError(f"몬스터 '{monster_key}'를 찾을 수 없습니다.")

        # 레벨 + 난이도 스케일링
        difficulty = player.get("difficulty") or 1.0
        scaled = _scale_monster_stats(monster, player["level"], difficulty)

        battle_id = await conn.fetchval("""
            INSERT INTO battles (
                player_id, monster_key, monster_name,
                monster_hp, monster_hp_max,
                monster_atk, monster_def, monster_agi, monster_spd,
                monster_status, is_active
            ) VALUES ($1, $2, $3, $4, $4, $5, $6, $7, $8, '{}', TRUE)
            RETURNING id
        """,
            player_id,
            monster_key,
            monster["name"],
            scaled["hp"],
            scaled["atk"],
            scaled["def"],
            scaled["agi"],
            scaled["spd"],
        )

        await conn.execute(
            "UPDATE players SET active_battle_id = $1 WHERE id = $2",
            battle_id, player_id
        )

    return {
        "battle_id":      battle_id,
        "monster_key":    monster_key,
        "monster_name":   monster["name"],
        "monster_hp":     scaled["hp"],
        "monster_hp_max": scaled["hp"],
        "monster_atk":    scaled["atk"],
        "monster_def":    scaled["def"],
        "monster_agi":    scaled["agi"],
        "monster_spd":    scaled["spd"],
        "image_key":      monster["image_key"],
        "description":    monster["description"],
        "difficulty":     round(difficulty, 2),
    }


# ============================================================
# 전투 턴 처리
# ============================================================

async def run_turn(
    player_id: int,
    action: str,           # "attack" | "use_item" | "flee"
    item_id: Optional[int] = None,
) -> TurnResult:
    """
    한 턴 처리
    action:
        "attack"   — 플레이어 공격 → 몬스터 반격
        "use_item" — 아이템 사용 → 몬스터 반격
        "flee"     — 도주 시도 (성공 시 전투 종료)
    """
    pool = await get_pool()

    # ── 현재 전투/플레이어 상태 조회 ─────────────────────
    async with pool.acquire() as conn:
        player = await conn.fetchrow("""
            SELECT p.*, b.id as battle_id,
                   b.monster_key, b.monster_name,
                   b.monster_hp, b.monster_hp_max,
                   b.monster_atk, b.monster_def,
                   b.monster_agi, b.monster_spd,
                   b.monster_status,
                   b.total_dmg_dealt, b.total_dmg_taken, b.turns,
                   b.is_active
            FROM players p
            JOIN battles b ON b.id = p.active_battle_id
            WHERE p.id = $1 AND b.is_active = TRUE
        """, player_id)

    if not player:
        raise ValueError("진행 중인 전투가 없습니다.")

    if not player["is_active"]:
        raise ValueError("이미 종료된 전투입니다.")

    # 상태 파싱
    player_status  = player["status_effects"] or {}
    monster_status = player["monster_status"] or {}

    result = TurnResult(
        player_hp_after  = player["hp"],
        player_hp_max    = player["hp_max"],
        monster_hp_after = player["monster_hp"],
        monster_hp_max   = player["monster_hp_max"],
        total_dmg_dealt  = player["total_dmg_dealt"],
        total_dmg_taken  = player["total_dmg_taken"],
        turn_number      = player["turns"] + 1,
    )

    # ── 기절 시 행동 불가 ─────────────────────────────────
    player_stunned = "stun" in player_status

    # ── 액션 처리 ─────────────────────────────────────────
    if action == "flee":
        result = await _handle_flee(player, result)
        if result.flee_success:
            return result

    elif action == "use_item" and item_id:
        result = await _handle_use_item(player_id, item_id, result)

    elif action == "attack" and not player_stunned:
        # 플레이어 → 몬스터 공격
        dmg, is_crit, monster_dodged = _calc_damage(
            atk            = player["atk"],
            def_           = player["monster_def"],
            agi            = player["agi"],
            target_agi     = player["monster_agi"],
            target_status  = monster_status,
            attacker_status= player_status,
        )
        result.player_dmg     = dmg
        result.is_crit        = is_crit
        result.monster_dodged = monster_dodged
        result.monster_hp_after = max(0, result.monster_hp_after - dmg)
        result.total_dmg_dealt  += dmg

    elif player_stunned:
        result.player_dmg = 0  # 기절 시 행동 불가

    # ── 몬스터 반격 (플레이어가 살아있고 몬스터도 살아있을 때) ──
    if result.monster_hp_after > 0 and not result.flee_success:
        monster_stunned = "stun" in monster_status
        if not monster_stunned:
            m_dmg, _, player_dodged = _calc_damage(
                atk             = player["monster_atk"],
                def_            = player["def"],
                agi             = player["monster_agi"],
                target_agi      = player["agi"],
                target_status   = player_status,
                attacker_status = monster_status,
            )
            result.monster_dmg    = m_dmg
            result.player_dodged  = player_dodged
            result.player_hp_after = max(0, result.player_hp_after - m_dmg)
            result.total_dmg_taken += m_dmg

    # ── 상태이상 발동 ─────────────────────────────────────
    # 플레이어 상태이상
    new_php, new_pstatus, p_status_dmg = _apply_status_effects(
        result.player_hp_after, player["hp_max"], player_status
    )
    result.player_hp_after   = new_php
    result.player_status_dmg = p_status_dmg
    result.total_dmg_taken  += p_status_dmg

    # 몬스터 상태이상 (독 묻히기 등 — 현재는 기본 구현)
    new_mhp, new_mstatus, m_status_dmg = _apply_status_effects(
        result.monster_hp_after, player["monster_hp_max"], monster_status
    )
    result.monster_hp_after    = new_mhp
    result.monster_status_dmg  = m_status_dmg
    result.total_dmg_dealt    += m_status_dmg

    # 몬스터 상태이상 부여 체크 (status_skills)
    async with pool.acquire() as conn:
        monster_row = await conn.fetchrow("""
            SELECT status_skills FROM monsters
            WHERE monster_key = $1
        """, player["monster_key"])

    if monster_row and monster_row["status_skills"]:
        skills = monster_row["status_skills"]
        new_mstatus = _roll_monster_status(skills, new_mstatus)

    result.new_player_status  = new_pstatus
    result.new_monster_status = new_mstatus

    # ── 승패 판정 ─────────────────────────────────────────
    if result.monster_hp_after <= 0:
        # 승리
        result.is_battle_over = True
        result.result = "win"
        result = await _apply_victory(player, result)

    elif result.player_hp_after <= 0:
        # 패배
        result.is_battle_over = True
        result.result = "lose"
        await _apply_defeat(player_id, player["battle_id"])

    # ── DB 업데이트 ───────────────────────────────────────
    await _save_turn(player, result, new_pstatus, new_mstatus)

    return result


# ============================================================
# 도주
# ============================================================

async def _handle_flee(player: dict, result: TurnResult) -> TurnResult:
    """도주 처리"""
    # 성공 확률: 35% + SPD×3%, 최소 15%, 최대 85%
    flee_chance = min(0.85, max(0.15, 0.35 + player["spd"] * 0.03))

    # 기절 상태면 도주 불가
    if "stun" in (player["status_effects"] or {}):
        flee_chance = 0.0

    success = random.random() < flee_chance

    if success:
        result.flee_success   = True
        result.is_battle_over = True
        result.result         = "flee"
        pool = await get_pool()
        async with pool.acquire() as conn:
            await conn.execute("""
                UPDATE battles
                SET is_active = FALSE, result = 'flee', ended_at = NOW()
                WHERE id = $1
            """, player["battle_id"])
            await conn.execute(
                "UPDATE players SET active_battle_id = NULL WHERE id = $1",
                player["id"]
            )
    else:
        # 도주 실패 → 몬스터 반격
        m_dmg, _, player_dodged = _calc_damage(
            atk             = player["monster_atk"],
            def_            = player["def"],
            agi             = player["monster_agi"],
            target_agi      = player["agi"],
            target_status   = player["status_effects"] or {},
            attacker_status = player["monster_status"] or {},
        )
        result.monster_dmg    = m_dmg
        result.player_dodged  = player_dodged
        result.player_hp_after = max(0, result.player_hp_after - m_dmg)
        result.total_dmg_taken += m_dmg

        # 도주 실패 후 HP 0이면 패배
        if result.player_hp_after <= 0:
            result.is_battle_over = True
            result.result = "lose"
            await _apply_defeat(player["id"], player["battle_id"])

    return result


# ============================================================
# 아이템 사용
# ============================================================

async def _handle_use_item(player_id: int, item_id: int, result: TurnResult) -> TurnResult:
    """전투 중 아이템 사용 (소비 아이템만)"""
    pool = await get_pool()

    async with pool.acquire() as conn:
        item = await conn.fetchrow("""
            SELECT * FROM inventory
            WHERE id = $1 AND player_id = $2 AND item_type = 'consumable'
        """, item_id, player_id)

        if not item:
            return result

        player_hp = await conn.fetchval(
            "SELECT hp FROM players WHERE id = $1", player_id
        )
        player_hp_max = result.player_hp_max
        heal = item["heal_amount"]
        new_hp = min(player_hp_max, player_hp + heal)

        await conn.execute(
            "UPDATE players SET hp = $1 WHERE id = $2", new_hp, player_id
        )

        # 수량 감소 / 삭제
        if item["quantity"] <= 1:
            await conn.execute("DELETE FROM inventory WHERE id = $1", item_id)
        else:
            await conn.execute(
                "UPDATE inventory SET quantity = quantity - 1 WHERE id = $1", item_id
            )

    result.item_used       = item["item_name"]
    result.item_heal       = heal
    result.player_hp_after = new_hp

    return result


# ============================================================
# 승리 처리
# ============================================================

async def _apply_victory(player: dict, result: TurnResult) -> TurnResult:
    """승리: EXP, 골드, 레벨업, 아이템 드롭"""
    pool = await get_pool()

    async with pool.acquire() as conn:
        # 몬스터 보상 조회
        monster = await conn.fetchrow("""
            SELECT exp_reward, gold_reward, drop_table, tier
            FROM monsters WHERE monster_key = $1
        """, player["monster_key"])

        if not monster:
            return result

        exp_gain  = monster["exp_reward"]
        gold_gain = monster["gold_reward"]

        # EXP, 골드 지급
        new_exp  = player["exp"] + exp_gain
        new_gold = player["gold"] + gold_gain

        # 레벨업 체크
        new_level     = player["level"]
        stat_points   = 0
        leveled_up    = False
        exp_threshold = new_level * 100

        while new_exp >= exp_threshold:
            new_exp      -= exp_threshold
            new_level    += 1
            stat_points  += 3
            exp_threshold = new_level * 100
            leveled_up    = True

        # 플레이어 업데이트
        await conn.execute("""
            UPDATE players SET
                hp = $1, exp = $2, level = $3, gold = $4,
                stat_points = stat_points + $5,
                status_effects = $6,
                active_battle_id = NULL,
                updated_at = NOW()
            WHERE id = $7
        """,
            result.player_hp_after,
            new_exp,
            new_level,
            new_gold,
            stat_points,
            json.dumps(result.new_player_status),
            player["id"],
        )

        # 전투 종료 기록
        await conn.execute("""
            UPDATE battles SET
                is_active = FALSE, result = 'win',
                total_dmg_dealt = $1, total_dmg_taken = $2,
                exp_gained = $3, gold_gained = $4,
                ended_at = NOW()
            WHERE id = $5
        """,
            result.total_dmg_dealt,
            result.total_dmg_taken,
            exp_gain,
            gold_gain,
            player["battle_id"],
        )

        # 아이템 드롭
        drop = await _roll_drop(
            player["id"],
            player["story_config_id"],
            monster["drop_table"],
            monster["tier"],
            pool,
            conn,
        )

        if drop:
            await conn.execute(
                "UPDATE battles SET item_dropped = $1 WHERE id = $2",
                drop["item_key"], player["battle_id"]
            )

    result.exp_gained         = exp_gain
    result.gold_gained        = gold_gain
    result.leveled_up         = leveled_up
    result.new_level          = new_level
    result.stat_points_gained = stat_points
    result.item_dropped       = drop

    return result


# ============================================================
# 패배 처리
# ============================================================

async def _apply_defeat(player_id: int, battle_id: int):
    """패배: HP 0 처리, 부활 포인트로 복귀 (골드/경험치 일부 손실)"""
    pool = await get_pool()

    async with pool.acquire() as conn:
        player = await conn.fetchrow(
            "SELECT level, gold, exp FROM players WHERE id = $1", player_id
        )

        # 골드 10% 손실
        gold_loss = int(player["gold"] * 0.1)
        new_gold  = max(0, player["gold"] - gold_loss)

        # HP 1로 부활 (사망 상태 아닌 기절 처리)
        await conn.execute("""
            UPDATE players SET
                hp = 1, gold = $1,
                status_effects = '{}',
                active_battle_id = NULL,
                updated_at = NOW()
            WHERE id = $2
        """, new_gold, player_id)

        await conn.execute("""
            UPDATE battles SET
                is_active = FALSE, result = 'lose', ended_at = NOW()
            WHERE id = $1
        """, battle_id)


# ============================================================
# 아이템 드롭
# ============================================================

async def _roll_drop(
    player_id: int,
    story_config_id: int,
    drop_table: list,
    tier: str,
    pool,
    conn,
) -> Optional[dict]:
    """
    몬스터 드롭 판정 — 순서대로 확률 판정, 첫 성공만 드롭.
    drop_table 엔트리 순서가 곧 우선순위 (희귀 아이템을 앞에 배치).
    boss 등급은 drop_table 실패 시에도 소비 아이템 보장 드롭.
    """
    if drop_table:
        for entry in drop_table:
            item_key = entry.get("item_key")
            chance   = entry.get("chance", 0.1)
            if random.random() < chance:
                item_def = await conn.fetchrow("""
                    SELECT * FROM item_definitions
                    WHERE item_key = $1 AND story_config_id = $2
                """, item_key, story_config_id)
                if item_def:
                    return await _add_item_to_inventory(player_id, item_def, conn)

    # boss급은 드롭 테이블 전부 실패해도 소비 아이템 보장
    if tier == "boss":
        item_def = await conn.fetchrow("""
            SELECT * FROM item_definitions
            WHERE story_config_id = $1 AND item_type = 'consumable'
            ORDER BY RANDOM() LIMIT 1
        """, story_config_id)
        if item_def:
            return await _add_item_to_inventory(player_id, item_def, conn)

    return None


async def _add_item_to_inventory(player_id: int, item_def, conn) -> dict:
    """인벤토리에 아이템 추가 (빈 슬롯이면 자동 장착)"""
    # 같은 아이템 이미 있으면 수량 증가 (소비 아이템만)
    if item_def["item_type"] == "consumable":
        existing = await conn.fetchrow("""
            SELECT id FROM inventory
            WHERE player_id = $1 AND item_key = $2
        """, player_id, item_def["item_key"])

        if existing:
            await conn.execute(
                "UPDATE inventory SET quantity = quantity + 1 WHERE id = $1",
                existing["id"]
            )
            return {
                "item_key": item_def["item_key"],
                "name":     item_def["name"],
                "slot":     None,
                "rarity":   item_def["rarity"],
            }

    # 장비 슬롯 자동 장착 여부 체크
    slot = item_def["slot"]
    is_equipped = False
    equip_index = 0

    if slot:
        # 슬롯 최대 수
        slot_limits = {"ring": 4, "necklace": 2}
        max_equip   = slot_limits.get(slot, 1)

        equipped_count = await conn.fetchval("""
            SELECT COUNT(*) FROM inventory
            WHERE player_id = $1 AND slot = $2 AND is_equipped = TRUE
        """, player_id, slot)

        if equipped_count < max_equip:
            is_equipped = True
            equip_index = equipped_count  # 0-indexed

            # 장비 스탯 플레이어에 반영
            await conn.execute("""
                UPDATE players SET
                    atk = atk + $1, def = def + $2,
                    agi = agi + $3, spd = spd + $4,
                    hp_max = hp_max + $5, mp_max = mp_max + $6,
                    updated_at = NOW()
                WHERE id = $7
            """,
                item_def["atk_bonus"], item_def["def_bonus"],
                item_def["agi_bonus"], item_def["spd_bonus"],
                item_def["hp_bonus"],  item_def["mp_bonus"],
                player_id,
            )

    await conn.execute("""
        INSERT INTO inventory (
            player_id, item_key, item_name, item_type, slot,
            quantity, is_equipped, equip_index,
            atk_bonus, def_bonus, agi_bonus, spd_bonus,
            hp_bonus, mp_bonus, heal_amount, effect
        ) VALUES ($1, $2, $3, $4, $5, 1, $6, $7, $8, $9, $10, $11, $12, $13, $14, $15)
    """,
        player_id,
        item_def["item_key"],
        item_def["name"],
        item_def["item_type"],
        slot,
        is_equipped,
        equip_index,
        item_def["atk_bonus"],
        item_def["def_bonus"],
        item_def["agi_bonus"],
        item_def["spd_bonus"],
        item_def["hp_bonus"],
        item_def["mp_bonus"],
        item_def["heal_amount"],
        json.dumps(item_def["effect"] or {}),
    )

    return {
        "item_key":    item_def["item_key"],
        "name":        item_def["name"],
        "slot":        slot,
        "rarity":      item_def["rarity"],
        "is_equipped": is_equipped,
        "atk_bonus":   item_def["atk_bonus"],
        "def_bonus":   item_def["def_bonus"],
    }


# ============================================================
# DB 저장 (턴 후)
# ============================================================

async def _save_turn(player: dict, result: TurnResult, new_pstatus: dict, new_mstatus: dict):
    """턴 결과를 DB에 저장"""
    if result.is_battle_over:
        return  # 승패 처리에서 이미 저장됨

    pool = await get_pool()
    async with pool.acquire() as conn:
        # 플레이어 HP + 상태이상 업데이트
        await conn.execute("""
            UPDATE players SET
                hp = $1,
                status_effects = $2,
                updated_at = NOW()
            WHERE id = $3
        """,
            result.player_hp_after,
            json.dumps(new_pstatus),
            player["id"],
        )

        # 전투 상태 업데이트
        await conn.execute("""
            UPDATE battles SET
                monster_hp     = $1,
                monster_status = $2,
                total_dmg_dealt = $3,
                total_dmg_taken = $4,
                turns           = turns + 1
            WHERE id = $5
        """,
            result.monster_hp_after,
            json.dumps(new_mstatus),
            result.total_dmg_dealt,
            result.total_dmg_taken,
            player["battle_id"],
        )

        # battle_logs 기록
        await conn.execute("""
            INSERT INTO battle_logs (
                battle_id, player_id, turn_number, action,
                player_dmg, is_crit, is_dodge,
                monster_dmg, status_dmg,
                player_hp_after, monster_hp_after
            ) VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11)
        """,
            player["battle_id"],
            player["id"],
            result.turn_number,
            "attack",
            result.player_dmg,
            result.is_crit,
            result.player_dodged,
            result.monster_dmg,
            result.player_status_dmg,
            result.player_hp_after,
            result.monster_hp_after,
        )
