"""
game_init.py
캐릭터 생성 및 게임 초기화 로직

담당:
- 직업 정의 (DB 미러 상수)
- 랜덤 이름 생성 (세계관별)
- 가챠 직업 선택
- 캐릭터 생성 + 플레이어 상태 초기화
- 시작 장비 지급 (최소)
- 이전 캐릭터 데이터 완전 격리 삭제
"""

import random
import json
from typing import Optional
from ..database import get_pool

# ============================================================
# 직업 상수 (DB job_definitions 미러)
# 승급 배율: 1단계=0.5x, 2단계=1.0x, 3단계=1.5x, 4단계=2.0x, 5단계=3.0x
# ============================================================

TIER_MULT = {1: 0.5, 2: 1.0, 3: 1.5, 4: 2.0, 5: 3.0}
TIER_LEVEL_REQ = {2: 3, 3: 7, 4: 12, 5: 20}  # 각 단계 요구 레벨

# 기본 스탯 (모든 캐릭터 공통 시작값)
BASE_STATS = {
    "hp_max": 100,
    "mp_max": 50,
    "atk": 10,
    "def": 5,
    "agi": 5,
    "spd": 5,
}

# 직업별 스탯 보너스 (2단계 기준, TIER_MULT 적용)
# 무직은 보너스 없음 — 균등 성장
JOB_STATS = {
    # ── 판타지 ─────────────────────────────────
    "warrior":     {"atk": 8,  "def": 6,  "agi": 2,  "spd": 3,  "hp_bonus": 30, "mp_bonus": 0},
    "mage":        {"atk": 4,  "def": 2,  "agi": 4,  "spd": 4,  "hp_bonus": 0,  "mp_bonus": 40},
    "rogue":       {"atk": 6,  "def": 2,  "agi": 8,  "spd": 7,  "hp_bonus": 10, "mp_bonus": 10},
    "priest":      {"atk": 2,  "def": 4,  "agi": 3,  "spd": 3,  "hp_bonus": 20, "mp_bonus": 30},
    "knight":      {"atk": 5,  "def": 10, "agi": 1,  "spd": 2,  "hp_bonus": 40, "mp_bonus": 0},
    "archer":      {"atk": 7,  "def": 2,  "agi": 6,  "spd": 6,  "hp_bonus": 10, "mp_bonus": 10},
    "berserker":   {"atk": 14, "def": 2,  "agi": 4,  "spd": 5,  "hp_bonus": 20, "mp_bonus": 0},
    "reaper":      {"atk": 12, "def": 4,  "agi": 8,  "spd": 8,  "hp_bonus": 10, "mp_bonus": 20},
    "hero":        {"atk": 10, "def": 8,  "agi": 8,  "spd": 8,  "hp_bonus": 40, "mp_bonus": 40},
    "vampire":     {"atk": 11, "def": 3,  "agi": 7,  "spd": 6,  "hp_bonus": 15, "mp_bonus": 10},
    "dark_knight": {"atk": 9,  "def": 8,  "agi": 4,  "spd": 4,  "hp_bonus": 25, "mp_bonus": 15},
    "chaos_mage":  {"atk": 13, "def": 1,  "agi": 5,  "spd": 5,  "hp_bonus": 0,  "mp_bonus": 30},
    # ── 무협 ───────────────────────────────────
    "swordsman":   {"atk": 8,  "def": 5,  "agi": 3,  "spd": 4,  "hp_bonus": 25, "mp_bonus": 5},
    "monk":        {"atk": 6,  "def": 8,  "agi": 2,  "spd": 3,  "hp_bonus": 35, "mp_bonus": 10},
    "assassin":    {"atk": 7,  "def": 2,  "agi": 9,  "spd": 8,  "hp_bonus": 5,  "mp_bonus": 10},
    "shaman_w":    {"atk": 3,  "def": 3,  "agi": 4,  "spd": 4,  "hp_bonus": 15, "mp_bonus": 35},
    "scholar":     {"atk": 4,  "def": 4,  "agi": 5,  "spd": 6,  "hp_bonus": 10, "mp_bonus": 30},
    "wanderer":    {"atk": 6,  "def": 4,  "agi": 6,  "spd": 6,  "hp_bonus": 20, "mp_bonus": 15},
    "blood_devil": {"atk": 13, "def": 3,  "agi": 5,  "spd": 5,  "hp_bonus": 15, "mp_bonus": 10},
    "ghost_king":  {"atk": 11, "def": 5,  "agi": 7,  "spd": 7,  "hp_bonus": 10, "mp_bonus": 25},
    "heaven_demon":{"atk": 10, "def": 8,  "agi": 8,  "spd": 8,  "hp_bonus": 35, "mp_bonus": 35},
    "poison_master":{"atk":10, "def": 4,  "agi": 6,  "spd": 6,  "hp_bonus": 10, "mp_bonus": 15},
    "possessed":   {"atk": 11, "def": 4,  "agi": 7,  "spd": 7,  "hp_bonus": 15, "mp_bonus": 10},
    "reborn_warrior":{"atk":10,"def": 6,  "agi": 6,  "spd": 7,  "hp_bonus": 20, "mp_bonus": 10},
    # ── 동양 판타지 ────────────────────────────
    "exorcist":    {"atk": 6,  "def": 4,  "agi": 4,  "spd": 4,  "hp_bonus": 15, "mp_bonus": 25},
    "beast_tamer": {"atk": 5,  "def": 3,  "agi": 5,  "spd": 6,  "hp_bonus": 10, "mp_bonus": 30},
    "spirit_dancer":{"atk":7,  "def": 2,  "agi": 9,  "spd": 7,  "hp_bonus": 5,  "mp_bonus": 15},
    "taoist":      {"atk": 5,  "def": 5,  "agi": 5,  "spd": 5,  "hp_bonus": 20, "mp_bonus": 20},
    "thunder_mage":{"atk": 9,  "def": 2,  "agi": 4,  "spd": 5,  "hp_bonus": 5,  "mp_bonus": 35},
    "shadow_fox":  {"atk": 6,  "def": 3,  "agi": 8,  "spd": 7,  "hp_bonus": 10, "mp_bonus": 20},
    "demon_blood": {"atk": 12, "def": 4,  "agi": 6,  "spd": 5,  "hp_bonus": 20, "mp_bonus": 15},
    "immortal_body":{"atk":8,  "def": 12, "agi": 4,  "spd": 4,  "hp_bonus": 60, "mp_bonus": 10},
    "heavenly_eye":{"atk": 9,  "def": 7,  "agi": 9,  "spd": 9,  "hp_bonus": 30, "mp_bonus": 40},
    "dragon_blood":{"atk": 11, "def": 6,  "agi": 5,  "spd": 5,  "hp_bonus": 20, "mp_bonus": 15},
    "fallen_immortal":{"atk":9,"def": 5,  "agi": 7,  "spd": 7,  "hp_bonus": 15, "mp_bonus": 20},
    "phoenix":     {"atk": 9,  "def": 5,  "agi": 6,  "spd": 8,  "hp_bonus": 20, "mp_bonus": 15},
    # ── 무직 ───────────────────────────────────
    "jobless":     {"atk": 0,  "def": 0,  "agi": 0,  "spd": 0,  "hp_bonus": 0,  "mp_bonus": 0},
}

# 직업 단계별 이름
JOB_TIER_NAMES = {
    "warrior":      {1:"수습 전사",    2:"전사",       3:"정예 전사",    4:"베테랑 전사",    5:"전설의 전사"},
    "mage":         {1:"견습 마법사",  2:"마법사",     3:"숙련 마법사",  4:"대마법사",       5:"마법의 현자"},
    "rogue":        {1:"풋내기 도적",  2:"도적",       3:"숙련 도적",    4:"암살자",         5:"그림자 군주"},
    "priest":       {1:"수련 성직자",  2:"성직자",     3:"사제",         4:"대사제",         5:"신의 사도"},
    "knight":       {1:"기사 견습생",  2:"기사",       3:"상급 기사",    4:"성기사",         5:"전설의 기사"},
    "archer":       {1:"신참 궁수",    2:"궁수",       3:"명사수",       4:"정예 사냥꾼",    5:"신궁"},
    "berserker":    {1:"미치광이",     2:"광전사",     3:"분노한 전사",  4:"전쟁의 화신",    5:"파멸의 광전사"},
    "reaper":       {1:"사신 견습",    2:"저승사자",   3:"죽음의 낫",    4:"영혼 수확자",    5:"죽음의 군주"},
    "hero":         {1:"평범한 청년",  2:"용사",       3:"영웅",         4:"전설의 용사",    5:"세계의 수호자"},
    "vampire":      {1:"피에 굶주린 자",2:"밤의 사냥꾼",3:"밤의 귀족",  4:"뱀파이어 로드",  5:"뱀파이어 엠퍼러"},
    "dark_knight":  {1:"저주받은 기사",2:"어둠의 기사",3:"심연의 기사", 4:"죽음의 군주",    5:"심연의 지배자"},
    "chaos_mage":   {1:"마법 폭주자",  2:"금지된 마법사",3:"재앙의 마법사",4:"세계를 태우는 자",5:"마법의 재앙"},
    "swordsman":    {1:"수련 검수",    2:"검수",       3:"검사",         4:"검호",           5:"검성"},
    "monk":         {1:"사미",         2:"무승",       3:"금강승",       4:"나한",           5:"불타"},
    "assassin":     {1:"풋내기 자객",  2:"자객",       3:"야행인",       4:"그림자 살수",    5:"명부의 사자"},
    "shaman_w":     {1:"견습 무당",    2:"무당",       3:"법사",         4:"천사",           5:"신의 대행자"},
    "scholar":      {1:"서생",         2:"유학자",     3:"기문술사",     4:"진법 대사",      5:"천기를 읽는 자"},
    "wanderer":     {1:"초보 낭인",    2:"낭인",       3:"강호인",       4:"협객",           5:"천하제일검"},
    "blood_devil":  {1:"혈마 입문",    2:"혈마",       3:"혈살",         4:"혈왕",           5:"마혈신군"},
    "ghost_king":   {1:"귀졸",         2:"귀왕",       3:"귀제",         4:"명왕",           5:"저승의 지배자"},
    "heaven_demon": {1:"평범한 무인",  2:"천마",       3:"무림지존",     4:"천하무적",       5:"천마신군"},
    "poison_master":{1:"독문 입문자",  2:"독수",       3:"만독불침",     4:"독제",           5:"독황"},
    "possessed":    {1:"귀신들린 무인",2:"빙의 무인",  3:"이혼합일",     4:"천년귀신 숙주",  5:"귀신과 하나된 자"},
    "reborn_warrior":{1:"무공 폐인",   2:"역경의 무인",3:"재생의 검",    4:"불굴의 검호",    5:"불세출"},
    "exorcist":     {1:"견습 퇴마사",  2:"퇴마사",     3:"법사",         4:"대법사",         5:"퇴마의 신"},
    "beast_tamer":  {1:"견습 어수사",  2:"어수사",     3:"수호자",       4:"짐승의 왕",      5:"만수의 지배자"},
    "spirit_dancer":{1:"견습 무희",    2:"무희",       3:"검무사",       4:"선무인",         5:"천무선녀"},
    "taoist":       {1:"수련 도사",    2:"도사",       3:"진인",         4:"선인",           5:"태상선군"},
    "thunder_mage": {1:"뇌법 수련생",  2:"뇌법사",     3:"천뢰술사",     4:"번개의 군주",    5:"뇌신"},
    "shadow_fox":   {1:"어린 여우",    2:"화호",       3:"구미호",       4:"요호대선",       5:"천호선녀"},
    "demon_blood":  {1:"요혈 각성",    2:"요혈인",     3:"반요",         4:"요왕 후계",      5:"요계의 지배자"},
    "immortal_body":{1:"불사 각성",    2:"불사신체",   3:"천하무적체",   4:"선체",           5:"불멸의 존재"},
    "heavenly_eye": {1:"눈 뜬 자",     2:"천안통",     3:"만지안",       4:"신안",           5:"천지를 보는 눈"},
    "dragon_blood": {1:"용의 피 각성자",2:"반룡인",    3:"용화인",       4:"진룡인",         5:"용족의 후계"},
    "fallen_immortal":{1:"타락한 선인",2:"마선",       3:"타락 진인",    4:"금지된 선인",    5:"역천의 선인"},
    "phoenix":      {1:"봉황의 가호를 받은 자",2:"봉황 무인",3:"봉황 술사",4:"봉황 화신",   5:"봉황의 현신"},
    "jobless":      {1:"무직",         2:"무직",       3:"무직",         4:"무직",           5:"경지에 오른 자"},
}

# 세계관별 선택 가능 직업 (normal 타입)
STORY_NORMAL_JOBS = {
    1: ["warrior", "mage", "rogue", "priest", "knight", "archer"],        # 판타지
    2: ["swordsman", "monk", "assassin", "shaman_w", "scholar", "wanderer"], # 무협
    3: ["exorcist", "beast_tamer", "spirit_dancer", "taoist", "thunder_mage", "shadow_fox"], # 동양
}

# 가챠 풀 (hidden 타입 — 랜덤 뽑기에서만 등장)
STORY_GACHA_JOBS = {
    1: [
        ("berserker", 30),   # hidden_c: 3%
        ("reaper",    10),   # hidden_b: 1%
        ("hero",       3),   # hidden_a: 0.3%
    ],
    2: [
        ("blood_devil", 30),
        ("ghost_king",  10),
        ("heaven_demon", 3),
    ],
    3: [
        ("demon_blood",   30),
        ("immortal_body", 10),
        ("heavenly_eye",   3),
    ],
}

# 세계관별 랜덤 이름 풀
RANDOM_NAMES = {
    1: [  # 판타지
        "아론", "에리카", "리온", "세라", "카엘", "미라", "도리안", "이사벨",
        "발타자르", "루나", "시리우스", "아스트라", "케인", "리네아", "오렌",
    ],
    2: [  # 무협
        "이풍", "검아", "혈호", "설랑", "천검", "묵화", "단운", "백연",
        "한빙", "철산", "운상", "류진", "소화", "명검", "적운",
    ],
    3: [  # 동양 판타지
        "청월", "운하", "묘연", "소령", "천안", "화무", "적하", "백선",
        "영호", "청담", "소운", "월영", "천화", "묵선", "운제",
    ],
}

# 세계관별 시작 장비 (최소화)
START_EQUIPMENT = {
    1: {  # 판타지
        "weapon": {"item_key": "starter_sword", "name": "낡은 검", "atk_bonus": 3, "def_bonus": 0, "agi_bonus": 0, "spd_bonus": 0},
        "chest":  {"item_key": "starter_cloth",  "name": "낡은 옷", "atk_bonus": 0, "def_bonus": 2, "agi_bonus": 0, "spd_bonus": 0},
    },
    2: {  # 무협
        "weapon": {"item_key": "starter_jian",  "name": "낡은 도", "atk_bonus": 3, "def_bonus": 0, "agi_bonus": 0, "spd_bonus": 0},
        "chest":  {"item_key": "starter_robe",   "name": "무명 도포", "atk_bonus": 0, "def_bonus": 2, "agi_bonus": 0, "spd_bonus": 0},
    },
    3: {  # 동양 판타지
        "weapon": {"item_key": "starter_staff",  "name": "낡은 법장", "atk_bonus": 2, "def_bonus": 0, "agi_bonus": 1, "spd_bonus": 0},
        "chest":  {"item_key": "starter_hanbok",  "name": "낡은 한복", "atk_bonus": 0, "def_bonus": 2, "agi_bonus": 0, "spd_bonus": 0},
    },
}


# ============================================================
# 스탯 계산 유틸
# ============================================================

def calc_job_stats(job_key: str, tier: int) -> dict:
    """직업 + 단계 기준 최종 보너스 스탯 반환"""
    if job_key not in JOB_STATS:
        return {"atk": 0, "def": 0, "agi": 0, "spd": 0, "hp_bonus": 0, "mp_bonus": 0}

    base = JOB_STATS[job_key]
    mult = TIER_MULT[tier]
    return {
        "atk":      int(base["atk"]      * mult),
        "def":      int(base["def"]      * mult),
        "agi":      int(base["agi"]      * mult),
        "spd":      int(base["spd"]      * mult),
        "hp_bonus": int(base["hp_bonus"] * mult),
        "mp_bonus": int(base["mp_bonus"] * mult),
    }


def get_job_name(job_key: str, tier: int) -> str:
    """직업 + 단계 → 표시 이름"""
    return JOB_TIER_NAMES.get(job_key, {}).get(tier, job_key)


def can_promote(current_tier: int, player_level: int) -> bool:
    """승급 가능 여부 체크"""
    if current_tier >= 5:
        return False
    required_level = TIER_LEVEL_REQ.get(current_tier + 1, 999)
    return player_level >= required_level


# ============================================================
# 가챠 직업 선택
# ============================================================

def gacha_job(story_config_id: int) -> str:
    """
    랜덤 직업 뽑기
    - 일반 직업 6개: 각 100 가중치 (합 600)
    - 히든C: 30 (약 3%)
    - 히든B: 10 (약 1%)
    - 히든A:  3 (약 0.3%)
    """
    normal_jobs = STORY_NORMAL_JOBS[story_config_id]
    hidden_jobs = STORY_GACHA_JOBS[story_config_id]

    pool = [(job, 100) for job in normal_jobs]
    pool += hidden_jobs  # [(job_key, weight), ...]

    total = sum(w for _, w in pool)
    roll = random.randint(1, total)

    cumulative = 0
    for job_key, weight in pool:
        cumulative += weight
        if roll <= cumulative:
            return job_key

    return normal_jobs[0]  # fallback


def random_name(story_config_id: int) -> str:
    """세계관에 맞는 랜덤 이름 반환"""
    names = RANDOM_NAMES.get(story_config_id, RANDOM_NAMES[1])
    return random.choice(names)


# ============================================================
# 캐릭터 생성 (DB 처리)
# ============================================================

async def create_player(
    story_config_id: int,
    name: Optional[str] = None,
    job_key: Optional[str] = None,
) -> dict:
    """
    새 캐릭터 생성 및 DB 저장
    반환: player dict
    """
    pool = await get_pool()

    # ── 이름 처리 ──────────────────────────────────────────
    player_name = name.strip() if name and name.strip() else random_name(story_config_id)

    # ── 직업 결정 ──────────────────────────────────────────
    if not job_key or job_key == "random":
        final_job_key = gacha_job(story_config_id)
    else:
        final_job_key = job_key

    # ── 1단계 스탯 계산 (tier=1, 0.5배) ───────────────────
    tier = 1
    job_bonus = calc_job_stats(final_job_key, tier)
    job_name  = get_job_name(final_job_key, tier)

    hp_max = BASE_STATS["hp_max"] + job_bonus["hp_bonus"]
    mp_max = BASE_STATS["mp_max"] + job_bonus["mp_bonus"]
    atk    = BASE_STATS["atk"]    + job_bonus["atk"]
    def_   = BASE_STATS["def"]    + job_bonus["def"]
    agi    = BASE_STATS["agi"]    + job_bonus["agi"]
    spd    = BASE_STATS["spd"]    + job_bonus["spd"]

    # ── 시작 위치 조회 ─────────────────────────────────────
    async with pool.acquire() as conn:
        story = await conn.fetchrow(
            "SELECT start_location FROM story_configs WHERE id = $1",
            story_config_id
        )
        start_location = story["start_location"] if story else "f_village"

    # ── 플레이어 INSERT ────────────────────────────────────
    async with pool.acquire() as conn:
        player_id = await conn.fetchval("""
            INSERT INTO players (
                story_config_id, name,
                job_key, job_tier, job_name,
                level, exp, exp_next, gold,
                hp, hp_max, mp, mp_max,
                atk, def, agi, spd,
                stat_points, status_effects,
                current_location, is_dead
            ) VALUES (
                $1, $2,
                $3, $4, $5,
                1, 0, 100, 10,
                $6, $6, $7, $7,
                $8, $9, $10, $11,
                0, '{}',
                $12, FALSE
            ) RETURNING id
        """,
            story_config_id, player_name,
            final_job_key, tier, job_name,
            hp_max, mp_max,
            atk, def_, agi, spd,
            start_location,
        )

    # ── 시작 장비 지급 ─────────────────────────────────────
    await _give_start_equipment(player_id, story_config_id, atk, def_)

    is_gacha = not job_key or job_key == "random"
    is_hidden = final_job_key not in STORY_NORMAL_JOBS.get(story_config_id, []) and final_job_key != "jobless"

    # 세계관 이름 조회
    async with pool.acquire() as conn:
        story_row = await conn.fetchrow(
            "SELECT name FROM story_configs WHERE id = $1", story_config_id
        )
    story_name = story_row["name"] if story_row else "알 수 없음"

    msg = f"'{job_name}' 직업으로 모험을 시작합니다!"
    if is_gacha and is_hidden:
        msg = f"[히든 직업!] '{job_name}'을(를) 뽑았습니다!"
    elif is_gacha:
        msg = f"'{job_name}'을(를) 뽑았습니다!"

    return {
        "player_id":  player_id,
        "name":       player_name,
        "job_key":    final_job_key,
        "job_name":   job_name,
        "is_gacha":   is_gacha,
        "story_name": story_name,
        "message":    msg,
    }


async def _give_start_equipment(player_id: int, story_config_id: int, player_atk: int, player_def: int):
    """시작 장비 지급 (무기 1 + 옷 1, 최소 스펙)"""
    pool = await get_pool()
    equip = START_EQUIPMENT.get(story_config_id, START_EQUIPMENT[1])

    items_to_insert = [
        (equip["weapon"], "weapon", True),
        (equip["chest"],  "chest",  True),
    ]

    async with pool.acquire() as conn:
        for item, slot, is_equipped in items_to_insert:
            await conn.execute("""
                INSERT INTO inventory (
                    player_id, item_key, item_name, item_type, slot,
                    quantity, is_equipped, equip_index,
                    atk_bonus, def_bonus, agi_bonus, spd_bonus
                ) VALUES ($1, $2, $3, 'equipment', $4, 1, $5, 0, $6, $7, 0, 0)
            """,
                player_id,
                item["item_key"],
                item["name"],
                slot,
                is_equipped,
                item["atk_bonus"],
                item["def_bonus"],
            )

        # 장비 스탯을 players에 반영
        weapon = equip["weapon"]
        chest  = equip["chest"]
        total_atk = weapon["atk_bonus"] + chest["atk_bonus"]
        total_def = weapon["def_bonus"] + chest["def_bonus"]

        await conn.execute("""
            UPDATE players
            SET atk = atk + $1, def = def + $2
            WHERE id = $3
        """, total_atk, total_def, player_id)


# ============================================================
# 캐릭터 삭제 (완전 초기화 — player_id 기준)
# ============================================================

async def delete_player(player_id: int):
    """
    플레이어와 연관된 모든 데이터 삭제
    ON DELETE CASCADE로 대부분 자동 처리되지만 명시적으로도 실행
    """
    pool = await get_pool()
    async with pool.acquire() as conn:
        # CASCADE 설정으로 연관 테이블 자동 삭제:
        # inventory, battles, battle_logs, game_messages,
        # memories, npc_relationships, quests
        await conn.execute("DELETE FROM players WHERE id = $1", player_id)


# ============================================================
# 직업 승급
# ============================================================

async def promote_job(player_id: int) -> dict:
    """
    직업 승급 처리
    - 레벨 요건 체크
    - 스탯 델타 적용 (이전 단계 → 다음 단계 차이만큼)
    - job_tier, job_name 업데이트
    반환: {"success": bool, "message": str, "new_tier": int, "stat_delta": dict}
    """
    pool = await get_pool()

    async with pool.acquire() as conn:
        player = await conn.fetchrow(
            "SELECT job_key, job_tier, level, hp, hp_max, mp, mp_max FROM players WHERE id = $1",
            player_id
        )

    if not player:
        return {"success": False, "message": "플레이어를 찾을 수 없습니다."}

    current_tier = player["job_tier"]
    level        = player["level"]
    job_key      = player["job_key"]

    if current_tier >= 5:
        return {"success": False, "message": "이미 최고 단계입니다."}

    next_tier = current_tier + 1
    req_level = TIER_LEVEL_REQ.get(next_tier, 999)

    if level < req_level:
        return {
            "success": False,
            "message": f"레벨이 부족합니다. (현재 {level} / 필요 {req_level})"
        }

    # 스탯 델타 계산
    old_bonus  = calc_job_stats(job_key, current_tier)
    new_bonus  = calc_job_stats(job_key, next_tier)
    delta_atk  = new_bonus["atk"]      - old_bonus["atk"]
    delta_def  = new_bonus["def"]      - old_bonus["def"]
    delta_agi  = new_bonus["agi"]      - old_bonus["agi"]
    delta_spd  = new_bonus["spd"]      - old_bonus["spd"]
    delta_hp   = new_bonus["hp_bonus"] - old_bonus["hp_bonus"]
    delta_mp   = new_bonus["mp_bonus"] - old_bonus["mp_bonus"]

    new_job_name = get_job_name(job_key, next_tier)

    async with pool.acquire() as conn:
        await conn.execute("""
            UPDATE players SET
                job_tier = $1,
                job_name = $2,
                atk    = atk    + $3,
                def    = def    + $4,
                agi    = agi    + $5,
                spd    = spd    + $6,
                hp_max = hp_max + $7,
                mp_max = mp_max + $8,
                hp     = LEAST(hp  + $7, hp_max + $7),
                mp     = LEAST(mp  + $8, mp_max + $8),
                updated_at = NOW()
            WHERE id = $9
        """,
            next_tier, new_job_name,
            delta_atk, delta_def, delta_agi, delta_spd,
            delta_hp, delta_mp,
            player_id
        )

    return {
        "success":   True,
        "message":   f"직업이 '{new_job_name}'으로 승급했습니다!",
        "new_tier":  next_tier,
        "new_name":  new_job_name,
        "stat_delta": {
            "atk": delta_atk, "def": delta_def,
            "agi": delta_agi, "spd": delta_spd,
            "hp":  delta_hp,  "mp":  delta_mp,
        }
    }


# ============================================================
# 레벨업 스탯 분배
# ============================================================

async def distribute_stat_points(player_id: int, distribution: dict) -> dict:
    """
    레벨업 포인트 수동 분배
    distribution 예시: {"hp_max": 1, "atk": 2}  (합계 = stat_points)
    반환: {"success": bool, "message": str}
    """
    pool = await get_pool()

    allowed_stats = {"hp_max", "mp_max", "atk", "def", "agi", "spd"}
    if not all(k in allowed_stats for k in distribution):
        return {"success": False, "message": "잘못된 스탯입니다."}

    total_points = sum(distribution.values())
    if total_points <= 0:
        return {"success": False, "message": "분배할 포인트가 없습니다."}

    async with pool.acquire() as conn:
        player = await conn.fetchrow(
            "SELECT stat_points FROM players WHERE id = $1", player_id
        )
        if not player or player["stat_points"] < total_points:
            return {"success": False, "message": f"포인트가 부족합니다. (보유: {player['stat_points'] if player else 0})"}

        # 동적 UPDATE 생성
        set_clauses = []
        values = []
        idx = 1
        for stat, amount in distribution.items():
            if amount > 0:
                set_clauses.append(f"{stat} = {stat} + ${idx}")
                values.append(amount)
                idx += 1

        set_clauses.append(f"stat_points = stat_points - ${idx}")
        values.append(total_points)
        idx += 1
        values.append(player_id)

        query = f"UPDATE players SET {', '.join(set_clauses)}, updated_at = NOW() WHERE id = ${idx}"
        await conn.execute(query, *values)

    return {"success": True, "message": f"스탯 포인트 {total_points}개를 분배했습니다."}


async def recommend_stat_points(player_id: int) -> dict:
    """
    레벨업 스탯 분배 추천
    전투 패턴 분석 기반
    반환: {"recommendation": dict, "reason": str}
    """
    pool = await get_pool()

    async with pool.acquire() as conn:
        # 최근 5번 전투 통계 조회
        recent = await conn.fetchrow("""
            SELECT
                AVG(total_dmg_taken) as avg_taken,
                AVG(total_dmg_dealt) as avg_dealt,
                COUNT(*) as battle_count
            FROM battles
            WHERE player_id = $1 AND result IS NOT NULL
            ORDER BY started_at DESC
            LIMIT 5
        """, player_id)

        player = await conn.fetchrow(
            "SELECT job_key, stat_points, def, agi, mp, mp_max FROM players WHERE id = $1",
            player_id
        )

    if not player or player["stat_points"] <= 0:
        return {"recommendation": {}, "reason": "분배할 포인트가 없습니다."}

    points = player["stat_points"]
    job_key = player["job_key"]
    rec = {}
    reason = ""

    # 전투 데이터 있으면 패턴 분석
    if recent and recent["battle_count"] and recent["battle_count"] > 0:
        avg_taken = float(recent["avg_taken"] or 0)
        avg_dealt = float(recent["avg_dealt"] or 0)

        if avg_taken > avg_dealt * 0.8:
            rec = {"def": min(2, points), "hp_max": max(0, points - 2)}
            reason = "최근 전투에서 피해를 많이 받았습니다. DEF를 올리는 것을 추천합니다."
        else:
            rec = {"atk": min(2, points), "agi": max(0, points - 2)}
            reason = "공격 효율이 좋습니다. ATK와 AGI를 올리는 것을 추천합니다."
    else:
        # 전투 데이터 없으면 직업 특성 기반 추천
        job_recs = {
            "warrior":  {"atk": 2, "def": 1},
            "mage":     {"atk": 2, "mp_max": 1},
            "rogue":    {"agi": 2, "atk": 1},
            "priest":   {"mp_max": 2, "def": 1},
            "knight":   {"def": 2, "hp_max": 1},
            "archer":   {"atk": 1, "agi": 1, "spd": 1},
            "jobless":  {"atk": 1, "def": 1, "agi": 1},
        }
        default_rec = {"atk": 1, "def": 1, "agi": 1}
        base_rec = job_recs.get(job_key, default_rec)

        # 3포인트로 조정
        rec_items = list(base_rec.items())
        rec = {}
        remaining = points
        for stat, amt in rec_items:
            if remaining <= 0:
                break
            alloc = min(amt, remaining)
            rec[stat] = alloc
            remaining -= alloc

        reason = f"'{get_job_name(job_key, 1)}' 직업 특성에 맞게 추천합니다."

    return {"recommendation": rec, "reason": reason}
