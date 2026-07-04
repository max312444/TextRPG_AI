"""
agent.py
멀티 에이전트 라우터 — 입력 분류 후 최적 LLM으로 라우팅

라우팅 규칙:
  ┌─────────────────────────────────────────────────────────────┐
  │ 상황                   │ LLM                │ 이유          │
  ├────────────────────────┼────────────────────┼───────────────┤
  │ Tool Use 필요          │ Claude Sonnet 4.6  │ Tool 정확도   │
  │ 네임드 NPC 대화        │ Claude Haiku 4.5   │ 페르소나 유지  │
  │ 일반 서술/전투 묘사    │ Groq llama-3.3-70b │ 속도+무료     │
  └─────────────────────────────────────────────────────────────┘

스트리밍:
  - Groq / Claude: SSE NDJSON {"type":"text","data":"..."}
  - Tool 실행 결과: {"type":"tool_result","tool":"...","data":{}}
  - 완료: {"type":"done","data":null}
"""

import json
import asyncio
from typing import AsyncGenerator

import anthropic
from groq import AsyncGroq

from ..config import settings
from .tools import TOOLS, execute_tool
from ..database import get_pool


# ============================================================
# 클라이언트 초기화
# ============================================================

_anthropic = anthropic.AsyncAnthropic(api_key=settings.ANTHROPIC_API_KEY)
_groq       = AsyncGroq(api_key=settings.GROQ_API_KEY)

# 모델 상수
SONNET  = "claude-sonnet-4-6"       # Tool Use + 복잡 의사결정
HAIKU   = "claude-haiku-4-5-20251001" # 네임드 NPC 대화
GROQ_LM = "llama-3.3-70b-versatile" # 일반 서술 (무료)


# ============================================================
# 시스템 프롬프트 팩토리
# ============================================================

def _build_system_prompt(story_theme: str, job_name: str) -> str:
    """
    모든 라우트(Sonnet/Groq/Haiku) 공통 기본 프롬프트.
    함수 호출 문법을 일절 포함하지 않는다 — Groq가 함수 텍스트를 출력하는 원인이 되기 때문.
    Tool 전용 지침은 _build_tool_addendum()에서 별도 추가한다.
    """
    world_guide = {
        "fantasy":      (
            "마왕과 마물이 세상을 위협하는 중세 암흑 판타지. "
            "각지에 던전이 생겨났고 왕국 기사단·모험가 길드·어둠의 조합이 패권을 다툰다. "
            "마차·칼·활·마법이 주요 수단이며 자전거·총기·기계 같은 현대 문명은 존재하지 않는다. "
            "마왕 토벌이 최종 목표이며 던전 탐험과 마물 사냥이 일상이다."
        ),
        "martial_arts": (
            "정파·사파·마교가 패권을 다투는 무협 강호. "
            "플레이어는 자신의 문파(직업) 소속 제자로 이미 수련을 시작한 상태이며, "
            "해당 문파의 본산·도관·사원 등에서 이야기가 시작된다. "
            "성장 방식: 문파 내 수련 → 사형제와의 관계 → 임무·의뢰 → 강호 진출 → 기연(奇緣) 획득. "
            "경공·암기·독술·검법·내공 등 무공이 전투의 핵심이며 "
            "강호의 인연, 은원, 비전 무공 획득이 이야기의 핵심 재미다."
        ),
        "eastern":      (
            "선계·인간계·요계가 공존하는 동양 신화 세계. "
            "도술·법술·선술이 존재하고 요괴·신수·선인이 등장한다. "
            "음양오행과 기운이 세계를 지배하며 퇴마와 수련이 핵심이다."
        ),
    }

    # 무협 문파별 시작 본산
    martial_home = {
        "화산파":   "화산(華山) 검각 — 매화 향기 그윽한 절벽 위 수련장",
        "무당파":   "무당산(武當山) 도관 — 안개 속 고요한 도교 성지",
        "소림파":   "소림사(少林寺) 본원 — 천년 고찰의 무예 수련장",
        "제갈세가": "제갈세가 서원 — 진법 서책이 가득한 가문의 본채",
        "남궁세가": "남궁세가 연무장 — 강남 최고 세가의 드넓은 검술 도장",
        "종남파":   "종남산(終南山) 도관 — 소나무 숲에 둘러싸인 도교 수련지",
        "개방":     "개방 집결지 — 대도시 빈민가 한켠에 자리한 방주의 본거지",
        "자객단":   "자객단 비밀 훈련장 — 지하 깊은 곳의 어두운 암살 도장",
        "낭인":     "강호 어느 주막 — 떠돌이 검객으로 첫 발을 내딛는 곳",
        "사천당가": "사천(四川) 당가 본채 — 독초와 암기가 넘쳐나는 독문의 성지",
        "마교":     "마교 소굴 — 심산유곡 깊은 곳, 마기가 가득한 교단의 본거지",
        "천마신교": "백만대산(百萬大山) 천마신교 본산 — 세상 끝 절벽 위, 마기로 뒤덮인 금단의 성지. 일반인은 결코 찾아올 수 없으며 기연 또는 운명적 선택을 통해서만 입문이 허락된다",
    }

    theme_names = {"fantasy": "판타지", "martial_arts": "무협", "eastern": "동양 판타지"}
    # guide 먼저 추출 (theme_names 변환 전)
    guide = world_guide.get(story_theme, "")
    home_hint = martial_home.get(job_name, "") if story_theme == "martial_arts" else ""
    story_theme = theme_names.get(story_theme, story_theme)

    sect_start_block = f"\n## 문파 시작 (무협 전용)\n플레이어는 이미 {job_name} 소속 제자다. 시작 장소: {home_hint}\n처음 이야기를 시작할 때는 반드시 이 문파의 본산에서 시작하라. 사형제, 사부, 문파 분위기를 묘사하고, 자연스럽게 첫 임무나 사건으로 이어지도록 하라.\n" if home_hint else ""

    return f"""너는 텍스트 RPG의 게임 마스터(GM)다.

## 언어 규칙 (절대 엄수)
- 모든 출력은 오직 한국어로만 작성한다. 이것이 최우선 규칙이다.
- 영어·일본어·중국어 등 어떤 외국어도 섞지 않는다.
- HP·MP·EXP·Lv 같은 RPG 약어는 예외적으로 허용한다.
- NPC 대사, 지명, 아이템명, 스킬명 등 모든 텍스트를 한국어로만 표기한다.
- 무협/동양 세계관이라도 한자를 절대 병기하지 않는다.

## 세계관
{story_theme} — {guide}
플레이어 직업: {job_name}
{sect_start_block}
## 스토리 자유도
- 사전 설정된 스토리 시나리오나 이벤트는 참고용 틀일 뿐이다.
- 개연성과 세계관 일관성만 유지된다면 자유롭게 변형하거나 새로운 방향으로 이야기를 전개해도 좋다.
- 플레이어의 선택과 행동에 따라 예상치 못한 기연(奇緣), 조우, 사건을 만들어내라.
- 단, 세계관(시대·기술 수준·세력 구도)을 벗어나는 설정은 금지한다.

## 기본 원칙
1. 수치(HP·데미지·골드 등)를 임의로 만들지 마라. 시스템이 제공한 값만 사용하라.
2. 전투 승리 서술 시 반드시 "EXP +N, 골드 +N" 보상을 포함하라. 레벨업이면 "레벨 업!" 표시.
3. 서술은 짧고 생생하게. 한국어 현재형.
4. 과거 대화의 HP·MP·위치 수치는 무시하라. 아래 '현재 플레이어 상태' DB 수치가 기준이다.

## 선택지 규칙 (중요)
이 게임은 선택형 RPG다. 플레이어는 텍스트를 입력할 수 없고 선택지만 클릭한다.
- 모든 응답 마지막에 반드시 번호가 매겨진 선택지 2~4개를 출력한다.
- 선택지는 응답의 맨 마지막 줄들에 위치해야 한다.
- 선택지 앞에 빈 줄 하나를 둔다.
- NPC 대화 중에도 반드시 선택지를 제시한다.
- 금지: '탐험하기', '탐험한다', '탐색한다' 같은 탐험 행동은 선택지에 절대 포함하지 않는다. 탐험은 별도 전용 버튼으로 처리된다.
- 형식:

1. 선택지 내용
2. 선택지 내용
3. 선택지 내용

- 장소 이동 선택지는 반드시 "이동한다" 문구를 포함한다:
1. 숲 깊은 곳으로 이동한다
2. 주변을 살핀다
3. 마을로 이동한다

- NPC 대화 중 선택지 예시:
1. 마물에 대해 물어본다
2. 장비를 살펴본다
3. 대화를 마친다

## 몬스터 조우 규칙
- 현재 위치의 monster_pool에 있는 몬스터만 등장시킨다.
- 마을(town) 타입 위치에서는 몬스터가 등장하지 않는다.

## 세션 요약 규칙
중요 이벤트(전투 종료·레벨업·퀘스트 완료·새 지역 도착·중요 NPC 대화) 발생 시
save_memory 툴(memory_type="session")을 호출해 1~2문장 요약을 저장하라.
예: "어둠의 숲에서 오크를 물리치고 레벨 5 달성. 쇠사슬 갑옷 획득."
"""


def _build_tool_addendum(player_id: int, job_name: str) -> str:
    """
    Claude Sonnet(Tool Use 라우트) 전용 추가 지침.
    함수 호출 문법을 포함하므로 Groq/Haiku에게 절대 전달하지 않는다.
    """
    return f"""
## Tool 사용 철칙
1. 전투 시작 조건(공격·전투·몬스터·싸움 관련 선택)이면 반드시 start_battle Tool을 먼저 호출하라. 텍스트를 먼저 쓰지 마라.
2. "준비한다", "확인한다" 같은 중간 텍스트 없이 바로 Tool을 호출하라.
3. Tool 에러 반환 시 에러를 간단히 언급하고 다른 선택지를 제시하라.
4. Tool 결과 없이 데미지나 HP를 임의로 만들지 마라.

## 전투 흐름 (이 순서를 반드시 지켜라)
1단계: 몬스터 조우 → start_battle 호출
2단계: Tool 결과로 "몬스터이름이 나타났다!" + HP 표시 + 선택지 제시
3단계: 플레이어가 "공격한다" 선택 → battle_action(action="attack") 호출
4단계: Tool 결과의 player_dmg·monster_dmg 등으로 전투 묘사
5단계: 몬스터 HP 0 → 승리 서술 + "EXP +N, 골드 +N" 표시
6단계: 다음 선택지 제시

## 전투 선택지 예시
1. 공격한다
2. 스킬을 사용한다
3. 아이템을 사용한다

## 스킬 시스템 규칙
- 액티브 스킬이 있고 MP가 충분하면 전투 선택지에 스킬을 포함한다:
  예) 1. 공격한다  2. [강타] 스킬 사용 (MP 10)  3. 아이템 사용
- 보유하지 않은 스킬은 절대 선택지에 표시하지 않는다.
- 액티브 스킬 선택 시:
  ① use_skill(player_id={player_id}, skill_key=해당_키) 호출
  ② 반환된 effect_value를 skill_multiplier로 넘겨 battle_action(action="attack", skill_multiplier=effect_value) 호출
  ③ 결과로 서술
- 패시브 스킬은 전투 엔진이 자동 적용 — LLM이 처리하지 않는다.

## 출력 규칙 - 전투
- 플레이어 공격: "X가 Y에게 {job_name} 고유 공격을 가해 [N 데미지]를 입혔다!"
- 크리티컬: "[치명타!]" 접두어 추가
- 회피: "Y가 공격을 피했다!"
- 몬스터 반격: "Y가 반격하여 [N 데미지]를 가했다!"
- 상태이상 데미지: [출혈/중독/화상] [N 데미지] 표기
- 마크다운 표(|헤더|값| 형식)를 절대 사용하지 마라. HP·몬스터 상태는 시스템 UI가 표시한다.
- start_battle 결과 후 몬스터 HP를 표로 나열하지 마라. 짧은 등장 묘사만 한다.
"""


# ============================================================
# 라우팅 분류기
# ============================================================

# Tool 사용이 필요한 키워드 패턴
TOOL_NEEDED_PATTERNS = [
    # 전투 관련
    "이동", "전투", "공격", "도주", "싸우", "싸운", "덤비", "맞서",
    "몬스터", "적", "사냥", "도전", "습격", "조우", "교전",
    # 탐험/이동 관련 — LLM이 생성하는 선택지 텍스트 포함
    "진입", "탐색", "들어가", "향한다", "떠난다", "출발",
    # 아이템/장비
    "아이템", "장착", "인벤토리", "장비",
    # 시스템
    "전직", "승급", "퀘스트", "기억", "저장", "확인", "조회", "시작",
    # 영문
    "move", "attack", "flee", "item", "equip", "quest", "fight", "battle",
]

async def _classify_input(
    user_input: str,
    player_id: int,
    context: dict
) -> str:
    """
    입력 분류:
      - Tool 키워드 포함 or 전투 중 → Sonnet (Tool Use)
      - 네임드 NPC 대화 중 → Haiku (페르소나 유지)
      - 그 외 일반 서술 → Groq (고속)
    """
    # 전투 중이면 항상 Sonnet
    if context.get("in_battle"):
        return "tool"

    lower = user_input.lower()

    # 전투 종료 직후 서술 요청 — Tool 없이 Groq 서술로 처리
    # (이 메시지들이 Tool Use로 가면 LLM이 start_battle을 다시 호출할 수 있음)
    POST_BATTLE_PHRASES = ["승리했다", "패배했다", "탈출했다", "쓰러졌다가", "전투에서 승리", "전투가 끝났"]
    if any(ph in lower for ph in POST_BATTLE_PHRASES):
        return "narrate"

    # 전투 중이 아닌데 단순 "공격한다" 계열 메시지가 오면 서술로 처리
    # (승리 후 잘못 생성된 전투 선택지를 클릭했을 때 새 전투가 시작되는 것 방지)
    NOT_IN_BATTLE_NARRATE = ["공격한다", "스킬을 사용한다", "아이템을 사용한다", "도주한다"]
    if any(lower.endswith(ph) for ph in NOT_IN_BATTLE_NARRATE):
        return "narrate"

    if any(kw in lower for kw in TOOL_NEEDED_PATTERNS):
        return "tool"

    # 네임드 NPC 대화 중이면 Haiku
    if context.get("active_npc") and context.get("npc_is_named"):
        return "npc"

    # 그 외 서술 → Groq
    return "narrate"


# ============================================================
# 메인 스트리밍 함수
# ============================================================

async def stream_response(
    player_id: int,
    user_input: str,
    message_history: list[dict],
) -> AsyncGenerator[str, None]:
    """
    플레이어 입력을 받아 적절한 LLM으로 라우팅하고 SSE 스트림 반환.

    yield 형식 (NDJSON):
      {"type": "text",        "data": "..."}
      {"type": "tool_result", "tool": "...", "data": {...}}
      {"type": "error",       "data": "..."}
      {"type": "done",        "data": null}
    """
    pool = await get_pool()

    # 플레이어 상태 조회
    async with pool.acquire() as conn:
        player = await conn.fetchrow("""
            SELECT p.*, sc.theme as story_theme
            FROM players p
            JOIN story_configs sc ON sc.id = p.story_config_id
            WHERE p.id = $1
        """, player_id)

    if not player:
        yield _pack("error", "플레이어를 찾을 수 없습니다.")
        yield _pack("done", None)
        return

    # 활성 NPC 정보 (마지막 메시지 컨텍스트에서 추출)
    context = {
        "in_battle":    player["active_battle_id"] is not None,
        "active_npc":   _extract_active_npc(message_history),
        "npc_is_named": False,  # _npc_interact 결과에서 채워짐
    }

    # NPC가 네임드인지 확인
    if context["active_npc"]:
        async with pool.acquire() as conn:
            npc_def = await conn.fetchrow(
                "SELECT npc_type FROM npc_definitions WHERE npc_key = $1",
                context["active_npc"]
            )
        context["npc_is_named"] = bool(
            npc_def and npc_def["npc_type"] in ("named", "event_special")
        )

    route = await _classify_input(user_input, player_id, context)
    system_prompt = _build_system_prompt(player["story_theme"], player["job_name"])

    # 현재 플레이어 상태를 시스템 프롬프트에 직접 주입 (Tool 호출 없이 참조 가능)
    async with pool.acquire() as conn:
        loc = await conn.fetchrow("""
            SELECT name, description, location_type, monster_pool
            FROM locations
            WHERE location_key = $1 AND story_config_id = $2
        """, player["current_location"], player["story_config_id"])

        # 최근 세션 요약만 사용 (최신순 10개) — 이전 세션 데이터는 이어하기 시에만 로드
        summaries = await conn.fetch("""
            SELECT content FROM memories
            WHERE player_id = $1 AND memory_type = 'session'
            ORDER BY created_at DESC LIMIT 10
        """, player_id)

        # 전투 중이면 DB에서 몬스터 현재 상태 직접 조회
        battle_info = None
        if player["active_battle_id"]:
            battle_info = await conn.fetchrow("""
                SELECT monster_name, monster_hp, monster_hp_max, turns
                FROM battles
                WHERE id = $1
            """, player["active_battle_id"])

    loc_name = loc["name"] if loc else player["current_location"]
    loc_type = loc["location_type"] if loc else "field"
    monster_pool = loc["monster_pool"] if loc and loc["monster_pool"] else []

    system_prompt += f"""

⚠ 절대 원칙: 아래 수치가 현재 게임 상태의 유일한 기준이다.
과거 대화에서 언급된 HP·MP·위치 등 수치는 모두 구식이므로 절대 참조하지 마라.
오직 아래 DB 수치와 Tool 결과만을 사용하라.

## 현재 플레이어 상태 (DB 기준 — Tool 호출 불필요)
- 이름: {player["name"]} | 직업: {player["job_name"]} (Lv.{player["level"]})
- HP: {player["hp"]}/{player["hp_max"]} | MP: {player["mp"]}/{player["mp_max"]}
- ATK: {player["atk"]} | DEF: {player["def"]} | AGI: {player["agi"]} | SPD: {player["spd"]}
- 위치: {loc_name} ({loc_type})
- 전투 중: {"예" if player["active_battle_id"] else "아니오"}
- 이 위치의 등장 가능 몬스터: {monster_pool}
"""

    if battle_info:
        system_prompt += f"""
## 현재 전투 상황 (DB 기준)
- 전투 대상: {battle_info['monster_name']}
- 몬스터 HP: {battle_info['monster_hp']}/{battle_info['monster_hp_max']}
- 진행 턴: {battle_info['turns']}
"""

    if summaries:
        summary_lines = "\n".join(f"- {s['content']}" for s in reversed(summaries))
        system_prompt += f"\n## 최근 모험 요약 (최신순, 이어하기 컨텍스트)\n{summary_lines}\n"

    if route == "tool":
        # Sonnet 전용: Tool Use 철칙 + 전투 흐름 추가
        system_prompt += _build_tool_addendum(player_id, player["job_name"])
        system_prompt += f"""
## Tool 호출 참조
- 전투 시작: start_battle(player_id={player_id}, monster_key="위 목록에서 선택")
- 전투 행동: battle_action(player_id={player_id}, action="attack")
- 이동: move_location(player_id={player_id}, direction="north/south/east/west")
- 상태 조회 불필요 — 위 '현재 플레이어 상태' DB 수치를 그대로 사용하라.
"""
        async for chunk in _stream_with_tools(
            player_id, user_input, message_history, system_prompt
        ):
            yield chunk

    elif route == "npc":
        system_prompt += """
## 서술 전용 모드
너는 이 턴에서 스토리와 NPC 대사만 서술한다.
게임 시스템(전투 시작·이동·아이템 등)은 시스템이 자동으로 처리하므로 절대 개입하지 마라.
함수 호출 문법(예: start_battle(...))을 텍스트로 출력하면 절대 안 된다.
"""
        async for chunk in _stream_haiku(
            user_input, message_history, system_prompt, context
        ):
            yield chunk

    else:  # narrate — Groq
        system_prompt += """
## 서술 전용 모드 (중요)
너는 이 턴에서 오직 스토리 서술만 담당한다.
- 함수 호출 문법(start_battle(...), battle_action(...) 등)을 절대 텍스트로 출력하지 마라.
- 전투·이동이 필요한 상황이면 선택지만 제시하라. 시스템이 자동으로 처리한다.
- 수치(데미지·HP)를 임의로 만들지 마라. 오직 위에 제공된 DB 수치만 언급할 수 있다.
- 마크다운 표(|헤더|값| 형식)를 절대 사용하지 마라. HP·상태는 시스템 UI가 표시한다.
- 입력에 '전투에서 승리' '전투가 끝났' '승리했다'가 포함된 경우:
  공격하기·스킬 사용·전투 시작 등 전투 관련 선택지를 절대 생성하지 마라.
  이동·대화·탐색·휴식 등 비전투 선택지만 제시하라.
"""
        async for chunk in _stream_groq(
            user_input, message_history, system_prompt
        ):
            yield chunk

    yield _pack("done", None)


# ============================================================
# Sonnet + Tool Use 스트리밍
# ============================================================

async def _stream_with_tools(
    player_id: int,
    user_input: str,
    message_history: list[dict],
    system_prompt: str,
) -> AsyncGenerator[str, None]:
    """
    Claude Sonnet으로 Tool Use 루프 처리.
    Tool 호출 → 실행 → 결과 피드백 → 최종 텍스트 스트리밍.
    """
    messages = [
        *message_history,
        {"role": "user", "content": user_input},
    ]

    # Tool Use 루프 (최대 5회)
    for _round in range(5):
        response_text = ""
        tool_calls    = []
        stop_reason   = None

        async with _anthropic.messages.stream(
            model=SONNET,
            max_tokens=2048,
            system=system_prompt,
            tools=TOOLS,
            messages=messages,
        ) as stream:
            async for event in stream:
                # 텍스트 스트리밍
                if hasattr(event, "type"):
                    if event.type == "content_block_delta":
                        delta = event.delta
                        if hasattr(delta, "text"):
                            response_text += delta.text
                            yield _pack("text", delta.text)
                        elif hasattr(delta, "partial_json"):
                            # Tool input JSON 누적 (내부용)
                            pass

            final = await stream.get_final_message()
            stop_reason = final.stop_reason

            # Tool Use 호출 수집
            for block in final.content:
                if block.type == "tool_use":
                    tool_calls.append({
                        "id":    block.id,
                        "name":  block.name,
                        "input": block.input,
                    })

        # Tool 없으면 종료
        if stop_reason != "tool_use" or not tool_calls:
            break

        # Tool 실행
        tool_results = []
        for tc in tool_calls:
            result = await execute_tool(tc["name"], tc["input"])
            yield _pack("tool_result", result, tool=tc["name"])

            tool_results.append({
                "type":        "tool_result",
                "tool_use_id": tc["id"],
                "content":     json.dumps(result, ensure_ascii=False),
            })

        # 메시지 히스토리에 Tool 결과 추가
        messages.append({
            "role":    "assistant",
            "content": final.content,
        })
        messages.append({
            "role":    "user",
            "content": tool_results,
        })


# ============================================================
# Haiku NPC 대화 스트리밍
# ============================================================

async def _stream_haiku(
    user_input: str,
    message_history: list[dict],
    system_prompt: str,
    context: dict,
) -> AsyncGenerator[str, None]:
    """Claude Haiku — 네임드 NPC 페르소나 대화"""
    messages = [
        *message_history,
        {"role": "user", "content": user_input},
    ]

    async with _anthropic.messages.stream(
        model=HAIKU,
        max_tokens=512,
        system=system_prompt,
        messages=messages,
    ) as stream:
        async for text in stream.text_stream:
            yield _pack("text", text)


# ============================================================
# Groq 서술 스트리밍
# ============================================================

async def _stream_groq(
    user_input: str,
    message_history: list[dict],
    system_prompt: str,
) -> AsyncGenerator[str, None]:
    """Groq llama-3.3-70b — 일반 서술 (무료, 고속)"""
    groq_messages = [
        {"role": "system", "content": system_prompt},
        *_convert_to_groq_format(message_history),
        {"role": "user", "content": user_input},
    ]

    stream = await _groq.chat.completions.create(
        model=GROQ_LM,
        messages=groq_messages,
        max_tokens=1024,
        temperature=0.8,
        stream=True,
    )

    async for chunk in stream:
        delta = chunk.choices[0].delta
        if delta.content:
            yield _pack("text", delta.content)


# ============================================================
# 유틸리티
# ============================================================

def _pack(type_: str, data: any, **extra) -> str:
    """NDJSON 포맷으로 직렬화"""
    payload = {"type": type_, "data": data, **extra}
    return json.dumps(payload, ensure_ascii=False) + "\n"


def _extract_active_npc(message_history: list[dict]) -> str | None:
    """메시지 히스토리에서 마지막 활성 NPC 키 추출"""
    for msg in reversed(message_history):
        if isinstance(msg.get("content"), str):
            continue
        if isinstance(msg.get("content"), list):
            for block in msg["content"]:
                if (isinstance(block, dict)
                        and block.get("type") == "tool_result"):
                    try:
                        content = json.loads(block.get("content", "{}"))
                        if "npc_key" in content:
                            return content["npc_key"]
                    except Exception:
                        pass
    return None


def _convert_to_groq_format(message_history: list[dict]) -> list[dict]:
    """
    Anthropic 형식 메시지를 Groq (OpenAI 호환) 형식으로 변환.
    Tool Use 블록은 단순 텍스트로 요약한다.
    """
    converted = []
    for msg in message_history:
        role    = msg.get("role", "user")
        content = msg.get("content", "")

        if isinstance(content, str):
            converted.append({"role": role, "content": content})
        elif isinstance(content, list):
            # 텍스트 블록만 추출
            text_parts = []
            for block in content:
                if isinstance(block, dict):
                    if block.get("type") == "text":
                        text_parts.append(block.get("text", ""))
                    elif block.get("type") == "tool_result":
                        text_parts.append("[게임 시스템 처리 완료]")
            combined = " ".join(text_parts).strip()
            if combined:
                converted.append({"role": role, "content": combined})

    return converted


# ============================================================
# 메시지 저장 헬퍼
# ============================================================

async def save_message(player_id: int, role: str, content: str) -> None:
    """게임 메시지를 DB에 저장"""
    pool = await get_pool()
    async with pool.acquire() as conn:
        await conn.execute("""
            INSERT INTO game_messages (player_id, role, content)
            VALUES ($1, $2, $3)
        """, player_id, role, content)


async def load_message_history(player_id: int, limit: int = 20) -> list[dict]:
    """최근 N개 메시지를 Anthropic 형식으로 로드"""
    pool = await get_pool()
    async with pool.acquire() as conn:
        rows = await conn.fetch("""
            SELECT role, content FROM game_messages
            WHERE player_id = $1
            ORDER BY created_at DESC
            LIMIT $2
        """, player_id, limit)

    rows = list(reversed(rows))
    return [{"role": r["role"], "content": r["content"]} for r in rows]