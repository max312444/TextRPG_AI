/**
 * stores/game.js
 * Pinia 전역 게임 상태
 *
 * 전투 원칙:
 * - 전투 중 행동(공격/아이템/도주)은 LLM을 거치지 않고 /game/battle/action 직접 호출
 * - LLM은 전투 시작 서술 + 전투 종료(승/패) 서술만 담당
 * - currentBattle, lastTurnResult 로 전투 UI 상태 관리
 */

import { defineStore } from 'pinia'
import { ref, computed } from 'vue'
import * as api from '../api/index.js'

export const useGameStore = defineStore('game', () => {
  // ── 상태 ─────────────────────────────────────────────────────
  const player         = ref(null)
  const messages       = ref([])      // { role: 'user'|'gm', text: '' }
  const choices        = ref([])      // [{ number: 1, text: '...' }, ...]
  const isLoading      = ref(false)

  // 전투 전용 상태
  const currentBattle  = ref(null)    // { monster_name, monster_hp, monster_hp_max, ... }
  const lastTurnResult = ref(null)    // TurnResult JSON
  const battleLoading  = ref(false)
  const gameOver       = ref(false)   // 플레이어 HP=0 → 게임 오버

  const inBattle = computed(() => !!currentBattle.value)

  // ── 완전 초기화 (캐릭터 생성/전환 시 필수) ─────────────────
  function resetGame() {
    player.value        = null
    messages.value      = []
    choices.value       = []
    isLoading.value     = false
    currentBattle.value = null
    lastTurnResult.value= null
    battleLoading.value = false
    gameOver.value      = false
  }

  // ── 플레이어 로드 (항상 백엔드에서 최신 데이터) ─────────────
  async function loadPlayer(player_id) {
    const data = await api.getPlayerStatus(player_id)
    player.value = data

    // 전투 중이면 현재 전투 상태도 로드
    if (data.in_battle) {
      const battle = await api.getCurrentBattle(player_id)
      if (battle.active) {
        currentBattle.value = battle
      }
    } else {
      currentBattle.value = null
    }

    return data
  }

  // ── 백엔드 히스토리 로드 ────────────────────────────────────
  async function loadHistory(player_id) {
    const history = await api.getHistory(player_id, 50)
    messages.value = history.map(h => ({
      role: h.role === 'assistant' ? 'gm' : 'user',
      text: h.content,
    }))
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

  // ── LLM 메시지 전송 (탐험/NPC/서술 전용) ───────────────────
  async function sendMessage(text) {
    if (!player.value || isLoading.value) return
    if (!text.trim()) return

    choices.value = []
    messages.value.push({ role: 'user', text })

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
          // start_battle 결과 → 전투 UI 활성화
          if (tool === 'start_battle' && data.battle_id) {
            currentBattle.value = {
              id:               data.battle_id,
              monster_name:     data.monster_name,
              monster_hp:       data.monster_hp,
              monster_hp_max:   data.monster_hp_max,
              monster_atk:      data.monster_atk,
              monster_def:      data.monster_def,
              monster_agi:      data.monster_agi,
              monster_spd:      data.monster_spd,
              turns:            0,
            }
            if (player.value) player.value.in_battle = true
          }
          // 전투 종료 결과 (승/패) 반영
          if (data.player_hp_after !== undefined && player.value) {
            player.value.hp = data.player_hp_after
          }
          if (data.new_player_status !== undefined && player.value) {
            player.value.status_effects = data.new_player_status
          }
        },
        async onDone() {
          try {
            const parsed = _parseChoices(gmText)
            if (parsed.length >= 2) {
              messages.value[gmIdx].text = _removeChoicesFromText(gmText, parsed)
              choices.value = parsed
            } else {
              choices.value = [{ number: 1, text: '계속 진행한다' }]
            }
            await loadPlayer(player.value.player_id)
          } finally {
            isLoading.value = false
          }
        },
      })
    } catch (e) {
      isLoading.value = false
      choices.value = [{ number: 1, text: '계속 진행한다' }]
    }
  }

  // ── 탐험 (랜덤 조우 직접 판정, LLM 없음) ────────────────────
  async function explore() {
    if (!player.value || battleLoading.value || store_isExploring.value) return
    store_isExploring.value = true

    try {
      const result = await api.explore(player.value.player_id)

      if (result.type === 'battle') {
        const b = result.battle
        currentBattle.value = {
          id:              b.battle_id ?? b.id,
          monster_name:    b.monster_name,
          monster_hp:      b.monster_hp,
          monster_hp_max:  b.monster_hp_max,
          monster_atk:     b.monster_atk,
          monster_def:     b.monster_def,
          monster_agi:     b.monster_agi,
          monster_spd:     b.monster_spd,
          turns:           b.turns ?? 0,
        }
        if (player.value) player.value.in_battle = true
        lastTurnResult.value = null
        // 조우 로그
        messages.value.push({ role: 'gm', text: `⚔️ ${b.monster_name}이(가) 나타났다!`, type: 'system' })
      } else {
        // 안전 탐험 — 짧은 이벤트 메시지
        messages.value.push({ role: 'gm', text: `🌲 ${result.message}`, type: 'system' })
        // 짧게 선택지 재제공
        if (choices.value.length === 0) {
          choices.value = [
            { number: 1, text: '계속 탐험한다' },
            { number: 2, text: '마을로 돌아간다' },
          ]
        }
      }
    } catch (e) {
      console.error('explore error:', e)
    } finally {
      store_isExploring.value = false
    }
  }

  const store_isExploring = ref(false)

  // ── 전투 턴 실행 (LLM 우회, 직접 API 호출) ──────────────────
  async function executeBattleTurn(action, item_id = null) {
    if (!player.value || battleLoading.value || !currentBattle.value) return
    battleLoading.value = true

    try {
      const result = await api.battleAction(player.value.player_id, action, item_id)
      lastTurnResult.value = result

      // 전투 로그 메시지 생성 (클라이언트 사이드, LLM 없음)
      const logText = _buildBattleLog(result, action)
      messages.value.push({ role: 'gm', text: logText, type: 'system' })

      // 몬스터 HP 업데이트
      if (currentBattle.value) {
        currentBattle.value.monster_hp = result.monster_hp_after
        currentBattle.value.turns = result.turn_number
      }

      // 플레이어 HP 업데이트
      if (player.value) {
        player.value.hp = result.player_hp_after
        if (result.new_player_status) {
          player.value.status_effects = result.new_player_status
        }
      }

      // 전투 종료 처리
      if (result.is_battle_over) {
        currentBattle.value = null
        await loadPlayer(player.value.player_id)

        if (result.result === 'win') {
          const winMsg = _buildVictoryLog(result)
          messages.value.push({ role: 'gm', text: winMsg, type: 'system' })
          await sendMessage('전투에서 승리했다. 전투는 완전히 끝났다. 승리 후 상황을 짧게 서술하고, 이동·대화·휴식 같은 비전투 선택지 2~3개를 제시해줘. 공격·스킬 사용 등 전투 선택지는 절대 포함하지 마라.')
        } else if (result.result === 'lose') {
          // HP 0 → 게임 오버 플래그. 컴포넌트에서 감지해 메인으로 이동.
          gameOver.value = true
        }
      }
    } catch (e) {
      console.error('Battle action error:', e)
      // 에러 후 DB 상태와 동기화 — 배틀이 이미 끝났으면 전투 화면 해제
      if (player.value?.player_id) {
        await loadPlayer(player.value.player_id)
      }
      if (!currentBattle.value) {
        // 배틀이 끝난 상태: 조용히 탐험 화면으로
        await sendMessage('승리했다. 주변 상황을 묘사하고 다음 선택지를 알려줘.')
      } else {
        messages.value.push({ role: 'gm', text: '⚠️ 잠시 오류가 발생했습니다. 다시 시도해주세요.', type: 'error' })
      }
    } finally {
      battleLoading.value = false
    }
  }

  // ── 전투 로그 텍스트 생성 ────────────────────────────────────
  function _buildBattleLog(result, action) {
    const lines = []

    if (action === 'use_item' && result.item_used) {
      lines.push(`💊 ${result.item_used} 사용 → HP +${result.item_heal}`)
    } else if (result.player_dmg > 0) {
      const crit = result.is_crit ? '[치명타!] ' : ''
      lines.push(`⚔️ ${crit}[${result.player_dmg} 데미지]를 입혔다!`)
    } else if (result.monster_dodged) {
      lines.push('⚔️ 공격했지만 상대가 회피했다!')
    }

    if (result.monster_dmg > 0) {
      const dodge = result.player_dodged ? ' (회피!)' : ''
      lines.push(`💔 반격! [${result.monster_dmg} 데미지]를 받았다!${dodge}`)
    } else if (result.player_dodged) {
      lines.push('✨ 상대의 공격을 회피했다!')
    }

    if (result.player_status_dmg > 0) {
      lines.push(`🩸 상태이상 [${result.player_status_dmg} 데미지]`)
    }

    lines.push(`HP ${result.player_hp_after}/${result.player_hp_max} | 상대 HP ${result.monster_hp_after}/${result.monster_hp_max}`)
    return lines.join('\n')
  }

  function _buildVictoryLog(result) {
    // API 응답에서 보상은 result.reward 하위에 있음
    const r = result.reward || result
    const lines = ['🏆 전투 승리!', `✨ EXP +${r.exp_gained ?? 0}  💰 골드 +${r.gold_gained ?? 0}`]
    if (r.leveled_up) lines.push(`🎉 레벨 업! → Lv.${r.new_level}`)
    if (r.item_dropped) lines.push(`📦 아이템 획득: ${r.item_dropped.name}`)
    return lines.join('\n')
  }

  // ── 선택지 파싱 유틸 ────────────────────────────────────────
  function _parseChoices(text) {
    const lines = text.trim().split('\n')
    const found = []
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
    currentBattle, lastTurnResult, battleLoading,
    gameOver,
    isExploring: store_isExploring,
    inBattle,
    resetGame, loadPlayer, loadHistory, sendMessage, executeBattleTurn, explore,
  }
})
