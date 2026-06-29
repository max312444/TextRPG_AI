/**
 * api/index.js
 * FastAPI 백엔드 통신 모듈
 */

const BASE = ''  // Vite proxy 사용

// ── 플레이어 ─────────────────────────────────────────────────

export async function createPlayer({ story_config_id, name, job_key }) {
  const res = await fetch(`${BASE}/player/create`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ story_config_id, name, job_key }),
  })
  return res.json()
}

export async function getPlayerStatus(player_id) {
  const res = await fetch(`${BASE}/player/${player_id}/status`)
  return res.json()
}

export async function getInventory(player_id) {
  const res = await fetch(`${BASE}/player/${player_id}/inventory`)
  return res.json()
}

export async function distributeStats(player_id, dist) {
  const res = await fetch(`${BASE}/player/${player_id}/stats`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ player_id, ...dist }),
  })
  return res.json()
}

export async function recommendStats(player_id) {
  const res = await fetch(`${BASE}/player/${player_id}/stats/recommend`)
  return res.json()
}

// ── 세계관 목록 ──────────────────────────────────────────────

export async function getStories() {
  const res = await fetch(`${BASE}/game/stories`)
  return res.json()
}

// ── 게임 메시지 (SSE 스트리밍) ────────────────────────────────

/**
 * 게임 메시지 스트리밍
 * @param {number} player_id
 * @param {string} message
 * @param {function} onText    - 텍스트 청크 콜백 (text) => void
 * @param {function} onTool    - Tool 결과 콜백 (tool, data) => void
 * @param {function} onDone    - 완료 콜백
 */
export async function streamGameMessage(player_id, message, { onText, onTool, onDone }) {
  const res = await fetch(`${BASE}/game/message`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ player_id, message }),
  })

  const reader = res.body.getReader()
  const dec    = new TextDecoder()
  let   buffer = ''

  while (true) {
    const { done, value } = await reader.read()
    if (done) break

    buffer += dec.decode(value, { stream: true })
    const lines = buffer.split('\n')
    buffer = lines.pop()  // 마지막 불완전 라인 유보

    for (const line of lines) {
      if (!line.trim()) continue
      try {
        const parsed = JSON.parse(line)
        if (parsed.type === 'text' && onText)
          onText(parsed.data)
        else if (parsed.type === 'tool_result' && onTool)
          onTool(parsed.tool, parsed.data)
        else if (parsed.type === 'done' && onDone)
          onDone()
      } catch (e) {
        console.warn('Parse error:', line)
      }
    }
  }
}

export async function getSkills(player_id) {
  const res = await fetch(`${BASE}/player/${player_id}/skills`)
  return res.json()
}

// ── 히스토리 ─────────────────────────────────────────────────

export async function getHistory(player_id, limit = 50) {
  const res = await fetch(`${BASE}/game/${player_id}/history?limit=${limit}`)
  return res.json()
}
