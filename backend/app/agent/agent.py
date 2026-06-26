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
        "판타지":    "검과 마법이 공존하는 세계. 기사, 마법사, 도적이 활약하며 고대 마법 유물과 드래곤이 등장한다.",
        "무협":      "정파/마파/사파가 패권을 다투는 강호. 내공과 초식, 문파 간 갈등이 중심이다.",
        "동양판타지":"법술과 선술이 존재하며 요괴와 신수가 등장하는 동양 세계관. 음양오행이 세계를 지배한다.",
    }
    guide = world_guide.get(story_theme, "")

    return f"""너는 텍스트 RPG의 게임 마스터(GM)다.

## 세계관
{story_theme} — {guide}
플레이어 직업: {job_name}

## 철칙
1. 수치(데미지, HP, 확률)는 절대 임의로 만들지 않는다. 반드시 Tool 결과를 사용한다.
2. 전투가 완전히 끝나기 전까지 '전투 종료' 메시지를 출력하지 않는다.
3. 전투 중에는 턴마다 플레이어 HP / 몬스터 HP를 항상 표시한다.
   형식: [플레이어 {job_name} HP: X/X] [몬스터 HP: X/X]
4. 전투가 끝나면 획득 EXP, 골드, 드롭 아이템을 함께 출력한다.
   드롭 아이템이 rare/epic 등급이면 특별한 연출을 넣어라.
   예: "✦ [에픽 아이템!] 성검 엑스칼리스를 획득했다!"
5. 선택지는 명확하고 번호를 붙여 제시한다.
   예시) 1. 공격한다  2. 아이템을 사용한다  3. 도주를 시도한다
6. 네임드 NPC와 대화 시 선택지 없이 자유 대화 형식으로 응답한다.
7. 모든 서술은 현재형(한국어)으로 작성한다.
8. 불필요하게 길게 서술하지 않는다. 핵심 상황을 생생하게 묘사하라.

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
      "tool"   → Claude Sonnet (Tool Use 필요)
      "npc"    → Claude Haiku (네임드 NPC 대화)
      "narrate"→ Groq (일반 서술)
    """
    lower = user_input.lower()

    # 전투 중이면 무조건 Sonnet (정확한 수치 처리)
    if context.get("in_battle"):
        return "tool"

    # Tool 키워드 포함 시
    if any(kw in lower for kw in TOOL_NEEDED_PATTERNS):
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

    # 오래된 순 정렬
    rows = list(reversed(rows))
    return [{"role": r["role"], "content": r["content"]} for r in rows]
