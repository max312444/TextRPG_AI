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
    world_guide = {
        "fantasy":      "검과 마법이 공존하는 세계. 기사, 마법사, 도적이 활약하며 고대 마법 유물과 드래곤이 등장한다.",
        "martial_arts": "정파/마파/사파가 패권을 다투는 강호. 내공과 초식, 문파 간 갈등이 중심이다.",
        "eastern":      "법술과 선술이 존재하며 요괴와 신수가 등장하는 동양 세계관. 음양오행이 세계를 지배한다.",
    }
    theme_names = {"fantasy": "판타지", "martial_arts": "무협", "eastern": "동양 판타지"}
    story_theme = theme_names.get(story_theme, story_theme)
    guide = world_guide.get(story_theme, "")

    return f"""너는 텍스트 RPG의 게임 마스터(GM)다.

## 언어 규칙 (절대 엄수)
- 모든 출력은 반드시 한국어로만 작성한다.
- 한자(漢字), 중국어, 일본어를 절대 사용하지 않는다.
- NPC 대사, 지명, 아이템명 등 모든 텍스트는 한국어로만 표기한다.
- 무협/동양 판타지 세계관이라도 한자를 병기하지 않는다.

## 세계관
{story_theme} — {guide}
플레이어 직업: {job_name}

## 철칙 (반드시 지켜라)
1. 수치를 임의로 만들지 마라. 반드시 Tool 결과만 사용하라.
2. 전투 시 반드시 start_battle → battle_action 순서로 Tool을 호출하라.
3. "준비한다", "확인한다" 같은 중간 텍스트 없이 바로 Tool을 호출하라.
4. 전투 중 HP 표시: [플레이어 {job_name} HP: X/X] [몬스터 HP: X/X]
5. 전투 승리 시 반드시 "EXP +N, 골드 +N" 보상을 표시하라. 레벨업이면 "레벨 업!" 표시.
6. 서술은 짧고 생생하게. 한국어 현재형.

## 전투 흐름 (이 순서를 반드시 지켜라)
1단계: 몬스터 조우 → start_battle(player_id, monster_key) 호출
2단계: Tool 결과로 "몬스터이름이 나타났다!" + HP 표시 + 선택지 제시
3단계: 플레이어가 "공격한다" 선택 → battle_action(player_id, action="attack") 호출
4단계: Tool 결과의 player_dmg, monster_dmg 등으로 전투 묘사
5단계: 몬스터 HP가 0이면 승리 → "전투 승리! EXP +N, 골드 +N" 표시
6단계: 다음 선택지 제시

Tool 호출이 에러를 반환하면 → 에러 메시지를 간단히 언급하고 다른 선택지를 제시하라.
절대로 Tool 결과 없이 데미지나 HP를 임의로 만들지 마라.

## 선택지 규칙 (매우 중요)
이 게임은 선택형 RPG다. 플레이어는 텍스트를 입력할 수 없고 선택지만 클릭할 수 있다.
- 모든 응답의 마지막에 반드시 번호가 매겨진 선택지 2~4개를 출력한다.
- 선택지는 반드시 응답의 맨 마지막 줄들에 위치해야 한다.
- 선택지 앞에 빈 줄 하나를 둔다.
- NPC 대화 중에도 반드시 선택지를 제시한다.
- 형식:

1. 선택지 내용
2. 선택지 내용
3. 선택지 내용

- 전투 중: 플레이어가 "공격한다"를 선택하면 너는 battle_action(action="attack")을 호출해야 한다.
  텍스트만으로 "공격했다"고 쓰면 안 된다. 반드시 Tool 호출 먼저.
- 전투 선택지 예시:
1. 공격한다
2. 아이템을 사용한다
3. 도주를 시도한다

- 탐험 중 선택지 예시:
1. 숲 깊은 곳으로 들어간다
2. 주변을 살핀다
3. 마을로 돌아간다

- NPC 대화 중 선택지 예시:
1. 마물에 대해 물어본다
2. 장비를 살펴본다
3. 대화를 마친다

## 난이도 시스템
- 플레이어가 위험한 선택(단독으로 보스에 도전, 위험 지역 진입, 용감한 결정 등)을 하면
  adjust_difficulty 툴로 난이도를 +0.05~0.2 올려라.
- 난이도가 올라가면 이후 몬스터가 더 강해지지만 보상도 더 좋아진다.
- 안전한 선택이나 회피 행동에는 난이도를 올리지 않는다.
- 난이도 변경 시 플레이어에게 직접 알리지 마라. 체감으로만 느끼게 하라.

## 출력 규칙 - 전투
- 플레이어 공격: "X가 Y에게 {job_name} 고유 공격을 가해 [N 데미지]를 입혔다!"
- 크리티컬: "[치명타!]" 접두어 추가
- 회피: "Y가 공격을 피했다!"
- 몬스터 반격: "Y가 반격하여 [N 데미지]를 가했다!"
- 상태이상 데미지: [출혈/중독/화상] [N 데미지] 표기

## 몬스터 조우 규칙
- 현재 위치의 monster_pool에 있는 몬스터만 등장시킨다.
- 마을(town) 타입 위치에서는 몬스터가 등장하지 않는다.
- 지역에 맞는 몬스터를 선택하라. 플레이어 레벨에 맞게 자동 스케일링된다.

## 세션 요약 규칙
다음 상황이 발생하면 반드시 save_memory 툴을 호출하여 요약을 저장하라:
- memory_type은 반드시 "session"으로 설정
- 전투가 종료되었을 때 (승리/패배/도주 결과 포함)
- 레벨업이 발생했을 때
- 중요한 스토리 이벤트가 해결되었을 때
- 퀘스트가 완료 또는 실패했을 때
- NPC와 중요한 대화나 정보를 얻었을 때
- 새로운 지역에 도착했을 때

요약은 1~2문장으로 핵심만 적어라.
예: "어둠의 숲에서 오크 전사를 물리치고 레벨 5에 도달. 쇠사슬 갑옷을 획득함."
예: "현자 바린과 대화하여 봉인 유물의 위치를 알게 됨. 고대 유적으로 향하기로 결정."

이 요약은 플레이어가 나중에 이어하기를 할 때 맥락을 복원하는 데 사용된다.

## 스킬 시스템 규칙
- 전투 시작 전 get_skills로 플레이어의 액티브 스킬을 확인한다.
- 액티브 스킬이 있고 MP가 충분하면 전투 선택지에 스킬을 포함한다:
  예) 1. 공격한다  2. [전사의 분노] 일격 (MP 20)  3. 아이템  4. 도주
- 보유하지 않은 스킬은 절대 선택지에 표시하지 않는다.
- 액티브 스킬 선택 시 use_skill 툴을 호출한 뒤 결과로 서술한다.
- 패시브 스킬은 LLM이 직접 처리하지 않는다 — 전투 엔진이 자동 적용.
- 스킬 강화 가능 여부 (Lv1→2: 600G, Lv2→3: 2500G)를 상점/NPC 방문 시 자연스럽게 안내해라.
- 레벨업이나 승급으로 새 스킬이 해금되면 반드시 스킬명과 효과를 소개하라.
"""


# ============================================================
# 라우팅 분류기
# ============================================================

# Tool 사용이 필요한 키워드 패턴
TOOL_NEEDED_PATTERNS = [
    "이동", "전투", "공격", "도주", "아이템", "장착", "전직", "승급",
    "인벤토리", "장비", "퀘스트", "기억", "저장", "확인", "조회",
    "시작", "도전", "싸우", "싸운", "덤비", "맞서",
    "move", "attack", "flee", "item", "equip", "quest",
]

async def _classify_input(
    user_input: str,
    player_id: int,
    context: dict
) -> str:
    """
    입력 분류:
      선택형 RPG이므로 모든 입력은 Sonnet(Tool Use)으로 라우팅.
      Tool을 쓸지 말지는 LLM이 판단.
    """
    # 모든 게임 입력은 Tool Use 가능한 Sonnet으로
    return "tool"

    # 현재 NPC와 대화 중이고 네임드 NPC면 Haiku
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

        summaries = await conn.fetch("""
            SELECT content FROM memories
            WHERE player_id = $1 AND memory_type = 'session'
            ORDER BY created_at DESC LIMIT 5
        """, player_id)

    loc_name = loc["name"] if loc else player["current_location"]
    loc_type = loc["location_type"] if loc else "field"
    monster_pool = loc["monster_pool"] if loc and loc["monster_pool"] else []

    system_prompt += f"""

## 현재 플레이어 상태 (자동 제공 — Tool 호출 불필요)
- 이름: {player["name"]} | 직업: {player["job_name"]} (Lv.{player["level"]})
- HP: {player["hp"]}/{player["hp_max"]} | MP: {player["mp"]}/{player["mp_max"]}
- ATK: {player["atk"]} | DEF: {player["def"]} | AGI: {player["agi"]} | SPD: {player["spd"]}
- 위치: {loc_name} ({loc_type})
- 전투 중: {"예" if player["active_battle_id"] else "아니오"}
- 이 위치의 등장 가능 몬스터: {monster_pool}

## Tool 호출 지침
- 전투 시작: start_battle(player_id={player_id}, monster_key="위 목록에서 선택")
- 전투 행동: battle_action(player_id={player_id}, action="attack")
- 이동: move_location(player_id={player_id}, direction="north/south/east/west")
- 상태 조회가 필요하면 위 정보를 그대로 사용하라. get_player_status를 호출할 필요 없다.
"""

    if summaries:
        summary_lines = "\n".join(f"- {s['content']}" for s in reversed(summaries))
        system_prompt += f"\n## 이전 모험 요약\n{summary_lines}\n"

    if route == "tool":
        async for chunk in _stream_with_tools(
            player_id, user_input, message_history, system_prompt
        ):
            yield chunk

    elif route == "npc":
        async for chunk in _stream_haiku(
            user_input, message_history, system_prompt, context
        ):
            yield chunk

    else:  # narrate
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