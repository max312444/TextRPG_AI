"""
battle.py
전투 시스템 — Game Engine 담당 (수치 계산 전담)

상태이상 분류:
  DoT(지속 피해): bleeding(5), poison(3), burn(4)
  CC(행동 불가):  stun(행동불가), freeze(행동+회피불가), sleep(행동불가, 피격 시 해제)
  디버프:         slow(SPD-30%), defense_down(DEF-20%)
  특수:           charging(차징 중 — CC 피격 시 취소)

전투 흐름:
1. start_battle()  — 전투 시작 + 몬스터 레벨 스케일링
2. run_turn()      — 턴 처리 (attack/charge/use_item/flee)
   a. 차징 완료 체크 → 차징 공격 발동
   b. 플레이어 액션 처리
   c. 몬스터 반격 (특수기 포함)
   d. 상태이상 발동 + 턴 감소
   e. 장비 on_hit 효과 적용
   f. 승패 판정
3. _apply_victory() — EXP/골드/드롭
4. _apply_defeat()  — 패배 처리
"""

import random
import json
from dataclasses import dataclass, field
from typing import Optional
from ..database import get_pool
from ..engine.game_init import calc_exp_threshold
from ..engine.skill import get_passive_bonuses, check_level_skills


# ============================================================
# 상태이상 상수
# ============================================================

STATUS_DOT = {"bleeding", "poison", "burn"}
STATUS_CC  = {"stun", "freeze", "sleep"}

DOT_DAMAGE = {"bleeding": 5, "poison": 3, "burn": 4}

CHARGE_MULTIPLIER = 2.0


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
    데미지 계산 (빠른 전투 튜닝: 3~5턴 목표)
    반환: (damage, is_crit, is_dodge)
    """
    # 1. 회피 판정 — 최대 20%로 제한 (전투 템포 가속)
    if "freeze" in target_status:
        dodge_chance = 0.0
    else:
        dodge_chance = min(0.20, target_agi * 0.008)

    if random.random() < dodge_chance:
        return 0, False, True

    # 2. 기본 데미지 — DEF 40%만 흡수, 최소 ATK×35% 보장
    net = atk - int(def_ * 0.40)
    base = max(int(atk * 0.35), net)

    # 3. ±15% 편차
    variance = random.uniform(0.85, 1.15)
    damage = int(base * variance)

    # 4. 크리티컬 — AGI 기반 최대 25%, 배율 1.8x
    crit_chance = min(0.25, agi * 0.015)
    is_crit = random.random() < crit_chance
    if is_crit:
        damage = int(damage * 1.8)

    # 5. 상태이상 보정
    if "bleeding" in attacker_status:
        damage = int(damage * 0.85)
    if "stun" in target_status:
        damage = int(damage * 1.3)
    if "burn" in target_status:
        damage = int(damage * 1.2)

    return max(1, damage), is_crit, False


def _apply_status_effects(entity_hp: int, entity_hp_max: int, status, took_damage: bool = False) -> tuple[int, dict, int]:
    """
    상태이상 발동 및 턴 감소.
    """
    if isinstance(status, str):
        try:
            status = json.loads(status)
        except (json.JSONDecodeError, TypeError):
            status = {}
    if not isinstance(status, dict):
        status = {}

    total_dmg = 0
    updated = {}

    for effect, data in status.items():
        if isinstance(data, str):
            try:
                data = json.loads(data)
            except (json.JSONDecodeError, TypeError):
                continue
        if not isinstance(data, dict):
            continue
        turns_left = data.get("turns", 0)
        if turns_left <= 0:
            continue

        # DoT 처리
        if effect in DOT_DAMAGE:
            dmg = DOT_DAMAGE[effect]
            entity_hp = max(0, entity_hp - dmg)
            total_dmg += dmg

        # sleep: 피격 시 즉시 해제
        if effect == "sleep" and took_damage:
            continue  # 업데이트에 넣지 않음 → 해제

        # charging: CC가 걸려 있으면 취소 (CC 체크는 run_turn에서)
        if effect == "charging":
            new_turns = turns_left - 1
            if new_turns > 0:
                updated[effect] = {**data, "turns": new_turns}
            # turns가 0이 되면 다음 턴에서 발동 처리
            elif new_turns == 0:
                updated[effect] = {**data, "turns": 0}
            continue

        # 턴 감소
        new_turns = turns_left - 1
        if new_turns > 0:
            updated[effect] = {"turns": new_turns}

    return entity_hp, updated, total_dmg


def _roll_status_effects(
    skills,
    target_status,
    cc_resistance: float = 0.0,
) -> dict:
    """
    상태이상 부여 판정 (몬스터 스킬 / 장비 on_hit 공통).
    모든 입력을 안전하게 파싱.
    """
    # skills 파싱
    if isinstance(skills, str):
        try:
            skills = json.loads(skills)
        except (json.JSONDecodeError, TypeError):
            skills = []
    if not skills or not isinstance(skills, list):
        if isinstance(target_status, str):
            try:
                return json.loads(target_status)
            except (json.JSONDecodeError, TypeError):
                return {}
        return dict(target_status) if target_status else {}

    # target_status 파싱
    if isinstance(target_status, str):
        try:
            target_status = json.loads(target_status)
        except (json.JSONDecodeError, TypeError):
            target_status = {}
    if not isinstance(target_status, dict):
        target_status = {}

    new_status = dict(target_status)
    for skill in skills:
        if isinstance(skill, str):
            try:
                skill = json.loads(skill)
            except (json.JSONDecodeError, TypeError):
                continue
        if not isinstance(skill, dict):
            continue
        status_name = skill.get("status")
        if not status_name:
            continue
        chance      = skill.get("chance", 0)
        duration    = skill.get("duration", 2)

        # CC 저항 적용 (CC류만)
        if status_name in STATUS_CC and cc_resistance > 0:
            chance = chance * (1 - cc_resistance)

        if random.random() < chance:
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
        "hp":  max(10,  int(monster["hp"]  * scale * 0.65)),   # HP 35% 감소 → 3~5턴 전투
        "atk": max(3,   int(monster["atk"] * scale)),
        "def": max(1,   int(monster["def"] * scale * 0.80)),   # DEF도 완화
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
        # 기존 활성 전투 강제 종료 + 중단 시 HP 복구
        old_battle = await conn.fetchrow("""
            SELECT player_hp_at_start, player_mp_at_start
            FROM battles WHERE player_id = $1 AND is_active = TRUE
        """, player_id)

        await conn.execute("""
            UPDATE battles SET is_active = FALSE, result = 'interrupted', ended_at = NOW()
            WHERE player_id = $1 AND is_active = TRUE
        """, player_id)

        # 이전 전투가 중단됐으면 전투 시작 당시 HP/MP로 복구
        if old_battle and old_battle["player_hp_at_start"]:
            await conn.execute("""
                UPDATE players SET
                    hp = LEAST($1, hp_max),
                    mp = LEAST($2, mp_max),
                    active_battle_id = NULL
                WHERE id = $3
            """, old_battle["player_hp_at_start"], old_battle["player_mp_at_start"] or 0, player_id)

        player = await conn.fetchrow(
            "SELECT story_config_id, level, difficulty, hp, mp FROM players WHERE id = $1",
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
        difficulty = float(player["difficulty"]) if player["difficulty"] else 1.0
        scaled = _scale_monster_stats(monster, player["level"], difficulty)

        battle_id = await conn.fetchval("""
            INSERT INTO battles (
                player_id, monster_key, monster_name,
                monster_hp, monster_hp_max,
                monster_atk, monster_def, monster_agi, monster_spd,
                monster_status, is_active,
                player_hp_at_start, player_mp_at_start
            ) VALUES ($1, $2, $3, $4, $4, $5, $6, $7, $8, '{}', TRUE, $9, $10)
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
            player["hp"],
            player["mp"],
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
    action: str,                       # "attack" | "use_item" | "flee"
    item_id: Optional[int] = None,
    skill_multiplier: float = 1.0,     # 액티브 스킬 데미지 배율 (기본 1.0 = 일반 공격)
) -> TurnResult:
    """
    한 턴 처리.
    action:
        "attack"   — 일반 공격 → 몬스터 반격
        "charge"   — 차징 시작 (이번 턴 공격 안 함, 다음 턴 2배 데미지)
        "use_item" — 아이템 사용 → 몬스터 반격
        "flee"     — 도주 시도
    """
    pool = await get_pool()

    # ── 전투/플레이어 상태 + 몬스터 정의 조회 ────────────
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

        monster_def = await conn.fetchrow("""
            SELECT status_skills, cc_resistance, special_attacks
            FROM monsters WHERE monster_key = $1
        """, player["monster_key"])

        # 장착 장비의 on_hit 효과 수집
        equip_effects = await conn.fetch("""
            SELECT effect FROM inventory
            WHERE player_id = $1 AND is_equipped = TRUE AND effect != '{}'
        """, player_id)

    raw_ps = player["status_effects"]
    raw_ms = player["monster_status"]
    player_status  = json.loads(raw_ps) if isinstance(raw_ps, str) else (raw_ps or {})
    monster_status = json.loads(raw_ms) if isinstance(raw_ms, str) else (raw_ms or {})
    cc_resist      = float(monster_def["cc_resistance"] or 0) if monster_def else 0
    special_atks   = monster_def["special_attacks"] or [] if monster_def else []
    if isinstance(special_atks, str):
        special_atks = json.loads(special_atks)

    # ── 패시브 스킬 보너스 적용 ─────────────────────────────
    passive = await get_passive_bonuses(player_id)
    effective_atk = int(player["atk"] * (1 + passive["atk_pct"]))
    effective_def = int(player["def"] * (1 + passive["def_pct"]))
    effective_agi = int(player["agi"] * (1 + passive["agi_pct"]))

    result = TurnResult(
        player_hp_after  = player["hp"],
        player_hp_max    = player["hp_max"],
        monster_hp_after = player["monster_hp"],
        monster_hp_max   = player["monster_hp_max"],
        total_dmg_dealt  = player["total_dmg_dealt"],
        total_dmg_taken  = player["total_dmg_taken"],
        turn_number      = player["turns"] + 1,
    )

    player_cc = any(s in player_status for s in STATUS_CC)

    # ── 1단계: 차징 완료 체크 (이전 턴에 charge 시작 → 이번 턴 발동) ──
    charging = player_status.get("charging")
    charged_attack = False
    if charging and charging.get("turns", 1) <= 0:
        if not player_cc:
            mult = charging.get("multiplier", CHARGE_MULTIPLIER)
            dmg, is_crit, monster_dodged = _calc_damage(
                atk=int(effective_atk * mult), def_=player["monster_def"],
                agi=effective_agi, target_agi=player["monster_agi"],
                target_status=monster_status, attacker_status=player_status,
            )
            result.player_dmg = dmg
            result.is_crit = is_crit
            result.monster_dodged = monster_dodged
            result.monster_hp_after = max(0, result.monster_hp_after - dmg)
            result.total_dmg_dealt += dmg
            charged_attack = True
        # 차징 상태 제거
        player_status = {k: v for k, v in player_status.items() if k != "charging"}

    # ── 2단계: 플레이어 액션 ─────────────────────────────
    if not charged_attack:
        if action == "flee":
            result = await _handle_flee(player, result, effective_def=effective_def)
            if result.flee_success:
                return result

        elif action == "use_item" and item_id:
            result = await _handle_use_item(player_id, item_id, result)

        elif action == "attack" and not player_cc:
            dmg, is_crit, monster_dodged = _calc_damage(
                atk=int(effective_atk * skill_multiplier),
                def_=player["monster_def"],
                agi=effective_agi, target_agi=player["monster_agi"],
                target_status=monster_status, attacker_status=player_status,
            )
            result.player_dmg = dmg
            result.is_crit = is_crit
            result.monster_dodged = monster_dodged
            result.monster_hp_after = max(0, result.monster_hp_after - dmg)
            result.total_dmg_dealt += dmg

    # ── 3단계: 장비 on_hit 효과 (플레이어가 공격 성공했을 때) ──
    if result.player_dmg > 0 and not result.monster_dodged:
        on_hit_skills = []
        for row in equip_effects:
            raw_eff = row["effect"]
            if isinstance(raw_eff, str):
                eff = json.loads(raw_eff) if raw_eff and raw_eff != '{}' else {}
            elif isinstance(raw_eff, dict):
                eff = raw_eff
            else:
                eff = {}
            if "on_hit" in eff:
                on_hit_skills.append(eff["on_hit"])
        if on_hit_skills:
            monster_status = _roll_status_effects(on_hit_skills, monster_status, cc_resist)

    # ── 4단계: 몬스터 반격/특수기 ────────────────────────
    if result.monster_hp_after > 0 and not result.flee_success:
        monster_cc = any(s in monster_status for s in STATUS_CC)

        # 몬스터 차징 완료 체크
        m_charging = monster_status.get("charging")
        if m_charging and m_charging.get("turns", 1) <= 0 and not monster_cc:
            m_mult = m_charging.get("multiplier", 2.0)
            m_dmg, _, p_dodged = _calc_damage(
                atk=int(player["monster_atk"] * m_mult), def_=effective_def,
                agi=player["monster_agi"], target_agi=player["agi"],
                target_status=player_status, attacker_status=monster_status,
            )
            result.monster_dmg = m_dmg
            result.player_dodged = p_dodged
            result.player_hp_after = max(0, result.player_hp_after - m_dmg)
            result.total_dmg_taken += m_dmg
            # 차징 특수기에 상태이상이 있으면 적용
            sa_status = m_charging.get("status")
            if sa_status and not p_dodged:
                player_status = _roll_status_effects(
                    [{"status": sa_status, "chance": m_charging.get("status_chance", 0.5),
                      "duration": m_charging.get("status_duration", 2)}],
                    player_status,
                )
            monster_status = {k: v for k, v in monster_status.items() if k != "charging"}

        elif not monster_cc:
            # 특수기 발동 체크
            special_used = False
            for sa in special_atks:
                if random.random() < sa.get("trigger_chance", 0):
                    if sa.get("type") == "charge":
                        monster_status["charging"] = {
                            "turns": sa.get("charge_turns", 1),
                            "multiplier": sa.get("multiplier", 2.0),
                            "name": sa.get("name", "특수기"),
                            "status": sa.get("status"),
                            "status_chance": sa.get("status_chance", 0),
                            "status_duration": sa.get("status_duration", 2),
                        }
                        special_used = True
                    elif sa.get("type") == "instant":
                        s_mult = sa.get("multiplier", 1.3)
                        m_dmg, _, p_dodged = _calc_damage(
                            atk=int(player["monster_atk"] * s_mult), def_=effective_def,
                            agi=player["monster_agi"], target_agi=player["agi"],
                            target_status=player_status, attacker_status=monster_status,
                        )
                        result.monster_dmg = m_dmg
                        result.player_dodged = p_dodged
                        result.player_hp_after = max(0, result.player_hp_after - m_dmg)
                        result.total_dmg_taken += m_dmg
                        if sa.get("status") and not p_dodged:
                            player_status = _roll_status_effects(
                                [{"status": sa["status"], "chance": sa.get("status_chance", 0.3),
                                  "duration": sa.get("status_duration", 2)}],
                                player_status,
                            )
                        special_used = True
                    if special_used:
                        break

            # 특수기 미발동 시 일반 공격
            if not special_used:
                m_dmg, _, p_dodged = _calc_damage(
                    atk=player["monster_atk"], def_=effective_def,
                    agi=player["monster_agi"], target_agi=player["agi"],
                    target_status=player_status, attacker_status=monster_status,
                )
                result.monster_dmg = m_dmg
                result.player_dodged = p_dodged
                result.player_hp_after = max(0, result.player_hp_after - m_dmg)
                result.total_dmg_taken += m_dmg

        # 몬스터 기본 status_skills (일반 공격에 붙은 상태이상)
        if monster_def and monster_def["status_skills"] and result.monster_dmg > 0 and not result.player_dodged:
            player_status = _roll_status_effects(
                monster_def["status_skills"], player_status,
            )

    # ── 5단계: 상태이상 틱 ────────────────────────────────
    player_took_dmg = result.monster_dmg > 0 and not result.player_dodged
    new_php, new_pstatus, p_status_dmg = _apply_status_effects(
        result.player_hp_after, player["hp_max"], player_status, took_damage=player_took_dmg,
    )
    result.player_hp_after = new_php
    result.player_status_dmg = p_status_dmg
    result.total_dmg_taken += p_status_dmg

    monster_took_dmg = result.player_dmg > 0 and not result.monster_dodged
    new_mhp, new_mstatus, m_status_dmg = _apply_status_effects(
        result.monster_hp_after, player["monster_hp_max"], monster_status, took_damage=monster_took_dmg,
    )
    result.monster_hp_after = new_mhp
    result.monster_status_dmg = m_status_dmg
    result.total_dmg_dealt += m_status_dmg

    # CC가 차징을 취소
    if any(s in new_pstatus for s in STATUS_CC) and "charging" in new_pstatus:
        del new_pstatus["charging"]
    if any(s in new_mstatus for s in STATUS_CC) and "charging" in new_mstatus:
        del new_mstatus["charging"]

    result.new_player_status = new_pstatus
    result.new_monster_status = new_mstatus

    # ── 6단계: 승패 판정 ─────────────────────────────────
    if result.monster_hp_after <= 0:
        result.is_battle_over = True
        result.result = "win"
        result = await _apply_victory(player, result)
    elif result.player_hp_after <= 0:
        result.is_battle_over = True
        result.result = "lose"
        await _apply_defeat(player_id, player["battle_id"])

    await _save_turn(player, result, new_pstatus, new_mstatus, action)
    return result


# ============================================================
# 도주
# ============================================================

async def _handle_flee(player: dict, result: TurnResult, effective_def: int = None) -> TurnResult:
    """도주 처리"""
    # 성공 확률: 35% + SPD×3%, 최소 15%, 최대 85%
    flee_chance = min(0.85, max(0.15, 0.35 + player["spd"] * 0.03))

    # 기절 상태면 도주 불가
    p_status = player["status_effects"]
    if isinstance(p_status, str):
        p_status = json.loads(p_status) if p_status else {}
    p_status = p_status or {}
    if "stun" in p_status:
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
            def_            = (effective_def or player["def"]),
            agi             = player["monster_agi"],
            target_agi      = player["agi"],
            target_status   = p_status,
            attacker_status = json.loads(player["monster_status"]) if isinstance(player["monster_status"], str) else (player["monster_status"] or {}),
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

        # 레벨업 체크 (승급 단계에 따라 경험치 배율 적용)
        from ..engine.game_init import MAX_LEVEL
        new_level     = player["level"]
        job_tier      = player["job_tier"]
        stat_points   = 0
        leveled_up    = False
        exp_threshold = calc_exp_threshold(new_level, job_tier)

        while new_exp >= exp_threshold and new_level < MAX_LEVEL:
            new_exp      -= exp_threshold
            new_level    += 1
            stat_points  += 4
            exp_threshold = calc_exp_threshold(new_level, job_tier)
            leveled_up    = True

        # 플레이어 업데이트
        await conn.execute("""
            UPDATE players SET
                hp = $1, exp = $2, exp_next = $3,
                level = $4, gold = $5,
                stat_points = stat_points + $6,
                status_effects = $7,
                active_battle_id = NULL,
                updated_at = NOW()
            WHERE id = $8
        """,
            result.player_hp_after,
            new_exp,
            calc_exp_threshold(new_level, job_tier),
            new_level,
            new_gold,
            stat_points,
            json.dumps(result.new_player_status) if isinstance(result.new_player_status, dict) else '{}',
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

        # 아이템 드롭 (실패해도 승리 처리에는 영향 없음)
        drop = None
        try:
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
        except Exception as e:
            print(f"[DROP ERROR] player={player['id']}: {e}")

    result.exp_gained         = exp_gain
    result.gold_gained        = gold_gain
    result.leveled_up         = leveled_up
    result.new_level          = new_level
    result.stat_points_gained = stat_points
    result.item_dropped       = drop

    # 레벨업 시 새 스킬 해금 체크 (1회만)
    if leveled_up:
        try:
            await check_level_skills(player["id"], new_level)
        except Exception:
            pass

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
    drop_table,
    tier: str,
    pool,
    conn,
) -> Optional[dict]:
    """
    몬스터 드롭 판정 — 순서대로 확률 판정, 첫 성공만 드롭.
    boss 등급은 드롭 테이블 전부 실패해도 소비 아이템 보장.
    """
    # DB가 text 컬럼으로 저장한 경우 JSON 파싱
    if isinstance(drop_table, str):
        try:
            drop_table = json.loads(drop_table) if drop_table else []
        except (json.JSONDecodeError, TypeError):
            drop_table = []
    if not isinstance(drop_table, list):
        drop_table = []

    if drop_table:
        for entry in drop_table:
            if not isinstance(entry, dict):
                continue
            item_key = entry.get("item_key")
            chance   = entry.get("chance", 0.1)
            if random.random() < chance:
                item_def = await conn.fetchrow("""
                    SELECT * FROM item_definitions
                    WHERE item_key = $1 AND story_config_id = $2
                """, item_key, story_config_id)
                if item_def:
                    return await _add_item_to_inventory(player_id, item_def, conn)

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
    """인벤토리에 아이템 추가"""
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

    slot = item_def["slot"]
    is_equipped = False
    equip_index = 0

    if slot:
        slot_limits = {"ring": 4, "necklace": 2}
        max_equip   = slot_limits.get(slot, 1)
        equipped_count = await conn.fetchval("""
            SELECT COUNT(*) FROM inventory
            WHERE player_id = $1 AND slot = $2 AND is_equipped = TRUE
        """, player_id, slot)

        if equipped_count < max_equip:
            is_equipped = True
            equip_index = equipped_count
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
        item_def["item_key"], item_def["name"],
        item_def["item_type"], slot,
        is_equipped, equip_index,
        item_def["atk_bonus"], item_def["def_bonus"],
        item_def["agi_bonus"], item_def["spd_bonus"],
        item_def["hp_bonus"],  item_def["mp_bonus"],
        item_def["heal_amount"],
        json.dumps(item_def["effect"] or {}),
    )

    return {
        "item_key":    item_def["item_key"],
        "name":        item_def["name"],
        "slot":        slot,
        "rarity":      item_def["rarity"],
        "is_equipped": is_equipped,
    }


# ============================================================
# DB 저장 (턴 후)
# ============================================================

async def _save_turn(player: dict, result: TurnResult, new_pstatus, new_mstatus, action: str = "attack"):
    """턴 결과를 DB에 저장. 에러 시에도 최소한 HP는 저장."""
    if result.is_battle_over:
        return

    # JSON 안전 직렬화
    def safe_json(obj):
        if isinstance(obj, str):
            return obj
        if not isinstance(obj, dict):
            return '{}'
        try:
            return json.dumps(obj, ensure_ascii=False)
        except (TypeError, ValueError):
            return '{}'

    try:
        pool = await get_pool()
        async with pool.acquire() as conn:
            await conn.execute("""
                UPDATE players SET
                    hp = $1, status_effects = $2, updated_at = NOW()
                WHERE id = $3
            """,
                result.player_hp_after,
                safe_json(new_pstatus),
                player["id"],
            )

            await conn.execute("""
                UPDATE battles SET
                    monster_hp = $1, monster_status = $2,
                    total_dmg_dealt = $3, total_dmg_taken = $4,
                    turns = turns + 1
                WHERE id = $5
            """,
                result.monster_hp_after,
                safe_json(new_mstatus),
                result.total_dmg_dealt,
                result.total_dmg_taken,
                player["battle_id"],
            )

            await conn.execute("""
                INSERT INTO battle_logs (
                    battle_id, player_id, turn_number, action,
                    player_dmg, is_crit, is_dodge,
                    monster_dmg, status_dmg,
                    player_hp_after, monster_hp_after
                ) VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11)
            """,
                player["battle_id"], player["id"],
                result.turn_number, action,
                result.player_dmg, result.is_crit, result.player_dodged,
                result.monster_dmg, result.player_status_dmg,
                result.player_hp_after, result.monster_hp_after,
            )
    except Exception as e:
        print(f"[SAVE_TURN ERROR] player={player['id']}: {e}")
        import traceback
        traceback.print_exc()