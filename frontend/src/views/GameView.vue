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
        <div class="message gm" v-if="store.isLoading && !hasActiveGm">
          <span class="role-label">📜 GM</span>
          <div class="msg-body typing">▌</div>
        </div>
      </div>

      <!-- 입력 -->
      <div class="input-area">
        <input
          ref="inputEl"
          v-model="inputText"
          class="msg-input"
          placeholder="행동을 입력하세요... (예: 1, 북쪽으로 이동, 노인에게 말을 걸다)"
          @keydown.enter.prevent="send"
          :disabled="store.isLoading"
        />
        <button class="send-btn" @click="send" :disabled="store.isLoading || !inputText.trim()">
          전송
        </button>
      </div>
    </div>

    <!-- 오른쪽: 플레이어 상태 패널 -->
    <aside class="status-panel" v-if="store.player">
      <PlayerStatus :player="store.player" />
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
const inputEl    = ref(null)
const inputText  = ref('')

const playerName = computed(() =>
  localStorage.getItem('player_name') || '모험가'
)

const hasActiveGm = computed(() =>
  store.messages.length > 0 &&
  store.messages[store.messages.length - 1].role === 'gm'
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
  await store.loadPlayer(player_id)
  // 첫 시작 메시지
  if (store.messages.length === 0) {
    await store.sendMessage('게임을 시작한다. 현재 상황을 설명해줘.')
  }
  inputEl.value?.focus()
})

async function send() {
  const text = inputText.value.trim()
  if (!text || store.isLoading) return
  inputText.value = ''
  await store.sendMessage(text)
  inputEl.value?.focus()
}

function formatMessage(text) {
  // HP/몬스터 HP 색상 강조
  return text
    .replace(/\[([^\]]*HP[^\]]*)\]/g, '<span class="hl-hp">[$1]</span>')
    .replace(/\[치명타!\]/g, '<span class="hl-crit">[치명타!]</span>')
    .replace(/\[(\d+) 데미지\]/g, '<span class="hl-dmg">[$1 데미지]</span>')
    .replace(/\[(출혈|중독|화상|기절|빙결)[^\]]*\]/g, '<span class="hl-status">[$1]</span>')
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

/* ── 입력 영역 ─────────────────────────────── */
.input-area {
  display: flex;
  gap: 0.6rem;
  padding: 1rem 1.5rem;
  border-top: 1px solid #1a1530;
  background: #0d0b16;
}
.msg-input {
  flex: 1;
  padding: 0.7rem 1rem;
  background: #14101e;
  border: 1px solid #2a2040;
  border-radius: 6px;
  color: #e0d8c0;
  font-family: inherit;
  font-size: 0.95rem;
  outline: none;
}
.msg-input:focus { border-color: #7755cc; }
.msg-input:disabled { opacity: 0.5; }
.send-btn {
  padding: 0.7rem 1.4rem;
  background: #7755cc;
  color: white;
  border: none;
  border-radius: 6px;
  font-family: inherit;
  font-size: 0.95rem;
  cursor: pointer;
  transition: background 0.2s;
}
.send-btn:hover:not(:disabled) { background: #9977ee; }
.send-btn:disabled { opacity: 0.4; cursor: not-allowed; }

/* ── 상태 패널 ─────────────────────────────── */
.status-panel {
  width: 260px;
  border-left: 1px solid #1a1530;
  background: #0d0b16;
  overflow-y: auto;
  padding: 1.2rem;
  flex-shrink: 0;
}

/* ── 메시지 내 하이라이트 ──────────────────── */
:deep(.hl-hp)     { color: #55cc88; font-weight: bold; }
:deep(.hl-crit)   { color: #ffcc00; font-weight: bold; }
:deep(.hl-dmg)    { color: #ff7766; }
:deep(.hl-status) { color: #cc88ff; }
</style>
