/**
 * stores/game.js
 * Pinia 전역 게임 상태
 *
 * 핵심 원칙:
 * - player 데이터는 항상 백엔드에서 fetch (캐시 금지)
 * - 캐릭터 생성/전환 시 반드시 resetGame() 호출
 * - 선택지(choices)는 GM 응답 텍스트에서 파싱
 */

import { defineStore } from 'pinia'
import { ref, computed } from 'vue'
import * as api from '../api/index.js'

export const useGameStore = defineStore('game', () => {
  // ── 상태 ─────────────────────────────────────────────────────
  const player    = ref(null)
  const messages  = ref([])      // { role: 'user'|'gm', text: '' }
  const choices   = ref([])      // [{ number: 1, text: '...' }, ...]
  const isLoading = ref(false)

  const inBattle = computed(() => player.value?.in_battle ?? false)

  // ── 완전 초기화 (캐릭터 생성/전환 시 필수) ─────────────────
  function resetGame() {
    player.value   = null
    messages.value = []
    choices.value  = []
    isLoading.value = false
  }

  // ── 플레이어 로드 (항상 백엔드에서 최신 데이터) ─────────────
  async function loadPlayer(player_id) {
    const data = await api.getPlayerStatus(player_id)
    player.value = data
    return data
  }

  // ── 백엔드 히스토리 로드 ────────────────────────────────────
  async function loadHistory(player_id) {
    const history = await api.getHistory(player_id, 50)
    messages.value = history.map(h => ({
      role: h.role === 'assistant' ? 'gm' : 'user',
      text: h.content,
    }))
    // 마지막 GM 메시지에서 선택지 파싱 시도
    if (messages.value.length > 0) {
      const lastGm = [...messages.value].reverse().find(m => m.role === 'gm')
      if (lastGm) {
        const parsed = _parseChoices(lastGm.text)
        if (parsed.length >= 2) {
          lastGm.text = _removeChoicesFromText(lastGm.text, parsed)
          choices.value = parsed
        }
      }
    }
  }

  // ── 메시지 전송 (선택지 클릭 시 호출) ──────────────────────
  async function sendMessage(text) {
    if (!player.value || isLoading.value) return
    if (!text.trim()) return

    // 이전 선택지 제거
    choices.value = []

    // 사용자 메시지 표시
    messages.value.push({ role: 'user', text })

    // GM 응답 버퍼
    let gmText = ''
    messages.value.push({ role: 'gm', text: '' })
    const gmIdx = messages.value.length - 1

    isLoading.value = true

    try {
      await api.streamGameMessage(player.value.player_id, text, {
        onText(chunk) {
          gmText += chunk
          messages.value[gmIdx].text = gmText
        },
        onTool(tool, data) {
          // 전투 중 플레이어 상태 실시간 반영
          if (data.player_hp_after !== undefined && player.value) {
            player.value.hp = data.player_hp_after
          }
          if (data.new_player_status !== undefined && player.value) {
            player.value.status_effects = data.new_player_status
          }
        },
        async onDone() {
          // GM 응답 완료 → 선택지 파싱
          const parsed = _parseChoices(gmText)
          if (parsed.length >= 2) {
            // 메시지에서 선택지 텍스트 제거 (버튼으로만 표시)
            messages.value[gmIdx].text = _removeChoicesFromText(gmText, parsed)
            choices.value = parsed
          } else {
            // 선택지를 파싱 못했으면 "계속" 폴백
            choices.value = [{ number: 1, text: '계속 진행한다' }]
          }

          // 최신 플레이어 상태 동기화
          await loadPlayer(player.value.player_id)
          isLoading.value = false
        },
      })
    } catch (e) {
      isLoading.value = false
      choices.value = [{ number: 1, text: '계속 진행한다' }]
    }
  }

  // ── 선택지 파싱 유틸 ────────────────────────────────────────

  function _parseChoices(text) {
    const lines = text.trim().split('\n')
    const found = []

    // 끝에서부터 연속된 번호 라인 탐색
    for (let i = lines.length - 1; i >= 0; i--) {
      const match = lines[i].trim().match(/^(\d+)\.\s+(.+)/)
      if (match) {
        found.unshift({ number: parseInt(match[1]), text: match[2].trim() })
      } else if (found.length > 0) {
        break
      }
    }

    return found.length >= 2 ? found : []
  }

  function _removeChoicesFromText(text, parsedChoices) {
    const lines = text.trim().split('\n')
    // 끝에서 선택지 라인 수만큼 제거
    let removeCount = 0
    for (let i = lines.length - 1; i >= 0; i--) {
      const match = lines[i].trim().match(/^(\d+)\.\s+(.+)/)
      if (match) {
        removeCount++
      } else if (removeCount > 0) {
        break
      }
    }
    return lines.slice(0, lines.length - removeCount).join('\n').trimEnd()
  }

  return {
    player, messages, choices, isLoading,
    inBattle,
    resetGame, loadPlayer, loadHistory, sendMessage,
  }
})
