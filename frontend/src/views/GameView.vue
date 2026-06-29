<template>
  <div class="game-layout">
    <!-- 왼쪽: 채팅 영역 -->
    <div class="chat-area">
      <div class="messages" ref="messagesEl">
        <div
          v-for="(msg, i) in store.messages"
          :key="i"
          class="message"
          :class="msg.role"
        >
          <span class="role-label" v-if="msg.role === 'gm'">📜 GM</span>
          <span class="role-label user-label" v-else>⚔️ {{ playerName }}</span>
          <div class="msg-body" v-html="formatMessage(msg.text)"></div>
        </div>

        <!-- 로딩 인디케이터 -->
        <div class="message gm" v-if="store.isLoading">
          <span class="role-label">📜 GM</span>
          <div class="msg-body typing">▌</div>
        </div>
      </div>

      <!-- 선택지 버튼 영역 -->
      <div class="choices-area" v-if="store.choices.length > 0 && !store.isLoading">
        <button
          v-for="choice in store.choices"
          :key="choice.number"
          class="choice-btn"
          @click="selectChoice(choice)"
        >
          <span class="choice-number">{{ choice.number }}</span>
          <span class="choice-text">{{ choice.text }}</span>
        </button>
      </div>

      <!-- 로딩 중 안내 -->
      <div class="choices-area" v-else-if="store.isLoading">
        <div class="waiting-text">GM이 상황을 묘사하고 있습니다...</div>
      </div>
    </div>

    <!-- 오른쪽: 플레이어 상태 패널 -->
    <aside class="status-panel" v-if="store.player">
      <PlayerStatus :player="store.player" />
      <button class="btn-home" @click="goHome">🏠 메인 화면</button>
    </aside>
  </div>
</template>

<script setup>
import { ref, computed, watch, onMounted, nextTick } from 'vue'
import { useRouter } from 'vue-router'
import { useGameStore } from '../stores/game.js'
import PlayerStatus from '../components/PlayerStatus.vue'

const router     = useRouter()
const store      = useGameStore()
const messagesEl = ref(null)

const playerName = computed(() =>
  store.player?.name || localStorage.getItem('player_name') || '모험가'
)

// 메시지 스크롤 자동 내리기
watch(() => store.messages, async () => {
  await nextTick()
  if (messagesEl.value) {
    messagesEl.value.scrollTop = messagesEl.value.scrollHeight
  }
}, { deep: true })

onMounted(async () => {
  const player_id = Number(localStorage.getItem('player_id'))
  if (!player_id) {
    router.push('/')
    return
  }

  const isNewGame = localStorage.getItem('is_new_game') === 'true'

  // 강제 초기화 — 이전 캐릭터 데이터 절대 남기지 않음
  store.resetGame()

  // 백엔드에서 이 캐릭터의 최신 데이터 로드
  await store.loadPlayer(player_id)

  if (isNewGame) {
    // 새 게임 — 히스토리 로드하지 않음, 바로 시작
    localStorage.removeItem('is_new_game')
    await store.sendMessage('게임을 시작한다. 현재 상황을 설명해줘.')
  } else {
    // 이어하기 — 이 캐릭터의 히스토리만 로드
    await store.loadHistory(player_id)
    if (store.messages.length === 0) {
      await store.sendMessage('게임을 시작한다. 현재 상황을 설명해줘.')
    } else if (store.choices.length === 0) {
      await store.sendMessage('이전 모험에서 이어서 계속 진행한다.')
    }
  }
})

function goHome() {
  store.resetGame()
  router.push('/')
}

function selectChoice(choice) {
  if (store.isLoading) return
  store.sendMessage(`${choice.number}. ${choice.text}`)
}

function formatMessage(text) {
  if (!text) return ''
  return text
    .replace(/\[([^\]]*HP[^\]]*)\]/g, '<span class="hl-hp">[$1]</span>')
    .replace(/\[치명타!\]/g, '<span class="hl-crit">[치명타!]</span>')
    .replace(/\[(\d+) 데미지\]/g, '<span class="hl-dmg">[$1 데미지]</span>')
    .replace(/\[(출혈|중독|화상|기절|빙결)[^\]]*\]/g, '<span class="hl-status">[$1]</span>')
    .replace(/(⚠.*오류.*|일시적.*오류.*|시스템.*처리.*|재시도.*)/g, '<span class="hl-error">$1</span>')
    .replace(/✦\s*\[에픽[^\]]*\]/g, '<span class="hl-epic">$&</span>')
    .replace(/\n/g, '<br/>')
}
</script>

<style scoped>
.game-layout {
  display: flex;
  height: 100vh;
  background: #0a0a0f;
  overflow: hidden;
}

/* ── 채팅 영역 ─────────────────────────────── */
.chat-area {
  flex: 1;
  display: flex;
  flex-direction: column;
  min-width: 0;
}

.messages {
  flex: 1;
  overflow-y: auto;
  padding: 1.5rem;
  display: flex;
  flex-direction: column;
  gap: 1rem;
}
.messages::-webkit-scrollbar { width: 6px; }
.messages::-webkit-scrollbar-track { background: transparent; }
.messages::-webkit-scrollbar-thumb { background: #2a2040; border-radius: 3px; }

.message {
  display: flex;
  flex-direction: column;
  max-width: 90%;
}
.message.user { align-self: flex-end; align-items: flex-end; }
.message.gm   { align-self: flex-start; }

.role-label {
  font-size: 0.75rem;
  color: #7755cc;
  margin-bottom: 0.3rem;
}
.role-label.user-label { color: #88aacc; }

.msg-body {
  padding: 0.8rem 1.1rem;
  border-radius: 8px;
  line-height: 1.7;
  font-size: 0.95rem;
}
.message.gm .msg-body {
  background: #14101e;
  border: 1px solid #2a2040;
  color: #e0d8c0;
  border-top-left-radius: 2px;
}
.message.user .msg-body {
  background: #1a1535;
  border: 1px solid #3a2e60;
  color: #c0d0ff;
  border-top-right-radius: 2px;
}

.typing {
  animation: blink 0.8s infinite;
  color: #7755cc;
}
@keyframes blink { 50% { opacity: 0; } }

/* ── 선택지 버튼 영역 ─────────────────────── */
.choices-area {
  display: flex;
  flex-direction: column;
  gap: 0.5rem;
  padding: 1rem 1.5rem 1.2rem;
  border-top: 1px solid #1a1530;
  background: #0d0b16;
}

.choice-btn {
  display: flex;
  align-items: center;
  gap: 0.8rem;
  width: 100%;
  padding: 0.85rem 1.2rem;
  background: #14101e;
  border: 1px solid #2a2040;
  border-radius: 8px;
  color: #d0c4e8;
  cursor: pointer;
  font-family: inherit;
  font-size: 0.95rem;
  text-align: left;
  transition: all 0.2s;
}
.choice-btn:hover {
  border-color: #d4af37;
  background: #1f1830;
  color: #f0e8d0;
  transform: translateX(4px);
}
.choice-btn:active {
  background: #2a2040;
  transform: translateX(2px);
}

.choice-number {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 26px;
  height: 26px;
  border-radius: 50%;
  background: rgba(212, 175, 55, 0.15);
  border: 1px solid rgba(212, 175, 55, 0.4);
  color: #d4af37;
  font-size: 0.82rem;
  font-weight: bold;
  flex-shrink: 0;
}

.choice-text {
  flex: 1;
}

.waiting-text {
  color: #665588;
  font-size: 0.85rem;
  text-align: center;
  padding: 0.5rem;
}

/* ── 상태 패널 ─────────────────────────────── */
.status-panel {
  width: 260px;
  border-left: 1px solid #1a1530;
  background: #0d0b16;
  overflow-y: auto;
  padding: 1.2rem;
  flex-shrink: 0;
  display: flex;
  flex-direction: column;
}

.btn-home {
  margin-top: auto;
  padding: 0.6rem;
  background: transparent;
  border: 1px solid #2a2040;
  border-radius: 6px;
  color: #8877aa;
  font-family: inherit;
  font-size: 0.82rem;
  cursor: pointer;
  transition: all 0.2s;
}
.btn-home:hover {
  border-color: #d4af37;
  color: #d4af37;
}

/* ── 메시지 내 하이라이트 ──────────────────── */
:deep(.hl-hp)     { color: #55cc88; font-weight: bold; }
:deep(.hl-crit)   { color: #ffcc00; font-weight: bold; }
:deep(.hl-dmg)    { color: #ff7766; }
:deep(.hl-status) { color: #cc88ff; }
:deep(.hl-epic)   { color: #ffaa00; font-weight: bold; text-shadow: 0 0 8px rgba(255,170,0,0.5); }
:deep(.hl-error)  { color: #555; font-size: 0.8rem; opacity: 0.4; }
</style>
