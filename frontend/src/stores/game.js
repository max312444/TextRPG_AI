/**
 * stores/game.js
 * Pinia 전역 게임 상태
 */

import { defineStore } from 'pinia'
import { ref, computed } from 'vue'
import * as api from '../api/index.js'

export const useGameStore = defineStore('game', () => {
  // ── 상태 ─────────────────────────────────────────────────────
  const player   = ref(null)
  const messages = ref([])   // { role: 'user'|'gm', text: '' }
  const isLoading = ref(false)
  const currentInput = ref('')

  // 전투 중 여부
  const inBattle = computed(() => player.value?.in_battle ?? false)

  // ── 액션 ─────────────────────────────────────────────────────

  async function loadPlayer(player_id) {
    const data = await api.getPlayerStatus(player_id)
    player.value = data
    return data
  }

  async function sendMessage(text) {
    if (!player.value || isLoading.value) return
    if (!text.trim()) return

    // 사용자 메시지 즉시 표시
    messages.value.push({ role: 'user', text })
    currentInput.value = ''

    // GM 응답 버퍼
    let gmText = ''
    messages.value.push({ role: 'gm', text: '' })
    const gmIdx = messages.value.length - 1

    isLoading.value = true

    await api.streamGameMessage(player.value.player_id, text, {
      onText(chunk) {
        gmText += chunk
        messages.value[gmIdx].text = gmText
      },
      onTool(tool, data) {
        // Tool 실행 결과로 플레이어 상태 갱신
        if (tool === 'get_player_status' || tool === 'battle_action') {
          if (data.player_hp_after !== undefined) {
            player.value.hp = data.player_hp_after
          }
          if (data.new_player_status !== undefined) {
            player.value.status_effects = data.new_player_status
          }
        }
      },
      async onDone() {
        // 최신 상태 동기화
        await loadPlayer(player.value.player_id)
        isLoading.value = false
      },
    })
  }

  function clearMessages() {
    messages.value = []
  }

  return {
    player, messages, isLoading, currentInput,
    inBattle,
    loadPlayer, sendMessage, clearMessages,
  }
})
