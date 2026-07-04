<template>
  <div class="game-root">

    <!-- ══════════════════════════════════════════════════
         전투 화면 (전투 중일 때 전체 영역 오버레이)
    ══════════════════════════════════════════════════ -->
    <transition name="battle-slide">
      <div class="battle-screen" v-if="store.inBattle && store.currentBattle">

        <!-- 몬스터 영역 -->
        <div class="monster-zone">
          <div class="monster-card">
            <div class="monster-portrait">
              <PixelSprite
                :sprite-key="monsterSpriteKey"
                :size="80"
                :animated="true"
              />
            </div>
            <div class="monster-info">
              <div class="monster-name">{{ store.currentBattle.monster_name }}</div>
              <div class="hp-row">
                <span class="hp-label">HP</span>
                <div class="hp-bar-wrap">
                  <div class="hp-bar monster" :style="{ width: monsterHpPct + '%' }"
                       :class="{ 'hp-critical': monsterHpPct < 25 }"></div>
                </div>
                <span class="hp-text">{{ store.currentBattle.monster_hp }}/{{ store.currentBattle.monster_hp_max }}</span>
              </div>
            </div>
          </div>
        </div>

        <!-- 전투 이펙트 영역 -->
        <div class="battle-fx-zone" style="position:relative">
          <!-- 배경 스프라이트 (반투명 워터마크) -->
          <PixelSprite
            v-if="store.currentBattle"
            :sprite-key="monsterSpriteKey"
            :size="180"
            :animated="false"
            :extra-style="{
              position: 'absolute',
              top: '50%',
              left: '50%',
              transform: 'translate(-50%, -50%)',
              opacity: '0.07',
              pointerEvents: 'none',
            }"
          />
          <transition name="dmg-pop" mode="out-in">
            <div class="battle-fx" :key="fxKey" v-if="store.lastTurnResult">
              <div class="fx-dealt" v-if="store.lastTurnResult.player_dmg > 0">
                <span class="fx-crit" v-if="store.lastTurnResult.is_crit">💥 CRIT!</span>
                <span class="fx-num">-{{ store.lastTurnResult.player_dmg }}</span>
              </div>
              <div class="fx-taken" v-if="store.lastTurnResult.monster_dmg > 0">
                <span class="fx-taken-num">💔 -{{ store.lastTurnResult.monster_dmg }}</span>
              </div>
              <div class="fx-dodge" v-if="store.lastTurnResult.player_dodged">✨ 회피!</div>
              <div class="fx-miss"  v-if="store.lastTurnResult.monster_dodged">빗나감!</div>
            </div>
          </transition>
        </div>

        <!-- 플레이어 HP 영역 -->
        <div class="player-battle-zone">
          <div class="player-battle-info" v-if="store.player">
            <span class="pb-name">{{ store.player.name }}</span>
            <div class="hp-row">
              <span class="hp-label">HP</span>
              <div class="hp-bar-wrap">
                <div class="hp-bar player" :style="{ width: playerHpPct + '%' }"
                     :class="{ 'hp-critical': playerHpPct < 25 }"></div>
              </div>
              <span class="hp-text">{{ store.player.hp }}/{{ store.player.hp_max }}</span>
            </div>
            <div class="mp-row" v-if="store.player.mp_max > 0">
              <span class="hp-label mp-l">MP</span>
              <div class="hp-bar-wrap">
                <div class="hp-bar mp" :style="{ width: playerMpPct + '%' }"></div>
              </div>
              <span class="hp-text">{{ store.player.mp }}/{{ store.player.mp_max }}</span>
            </div>
          </div>
          <div class="turn-badge">{{ store.currentBattle.turns }}턴</div>
        </div>

        <!-- 전투 액션 버튼 (도주 없음 — HP=0만 종료 조건) -->
        <div class="battle-btn-row">
          <button class="bbtn attack"
            @click="doBattle('attack')"
            :disabled="store.battleLoading">
            <span class="bbtn-icon">⚔️</span>
            <span class="bbtn-label">공격</span>
          </button>
          <button class="bbtn skill"
            @click="doBattle('attack')"
            :disabled="store.battleLoading">
            <span class="bbtn-icon">🔮</span>
            <span class="bbtn-label">스킬</span>
          </button>
          <button class="bbtn item"
            @click="doBattle('use_item')"
            :disabled="store.battleLoading">
            <span class="bbtn-icon">💊</span>
            <span class="bbtn-label">아이템</span>
          </button>
        </div>

        <!-- 전투 로그 (최근 3줄) -->
        <div class="battle-log" ref="battleLogEl">
          <div
            v-for="(msg, i) in battleMessages"
            :key="i"
            class="blog-line"
          >{{ msg }}</div>
        </div>

      </div>
    </transition>

    <!-- ══════════════════════════════════════════════════
         탐험 화면 (비전투 상태)
    ══════════════════════════════════════════════════ -->
    <div class="explore-screen" v-if="!store.inBattle">

      <!-- GM 서술 채팅 영역 -->
      <div class="gm-chat" ref="messagesEl">
        <div v-for="(msg, i) in store.messages" :key="i"
             class="chat-msg" :class="msg.role">
          <div class="chat-label" v-if="msg.role === 'gm'">📜 GM</div>
          <div class="chat-label user-lbl" v-else>⚔️ {{ playerName }}</div>
          <div class="chat-body"
               :class="msg.type === 'system' ? 'msg-system' : msg.type === 'error' ? 'msg-error' : ''"
               v-html="formatMsg(msg.text)"></div>
        </div>
        <div class="chat-msg gm" v-if="store.isLoading">
          <div class="chat-label">📜 GM</div>
          <div class="chat-body typing">▌</div>
        </div>
      </div>

      <!-- 탐험 액션바 -->
      <div class="action-bar">
        <!-- 탐험 버튼 (LLM 없이 즉시 랜덤 조우) -->
        <button class="action-btn explore-btn"
          @click="doExplore"
          :disabled="store.isExploring || store.isLoading"
          title="LLM 없이 즉시 탐험 (랜덤 조우)"
        >
          <span>⚔</span>
          <span>{{ store.isExploring ? '탐험 중...' : '탐험하기' }}</span>
        </button>

        <!-- LLM 선택지 버튼들 -->
        <template v-if="store.choices.length > 0 && !store.isLoading">
          <button
            v-for="choice in store.choices"
            :key="choice.number"
            class="action-btn choice-btn"
            @click="selectChoice(choice)"
          >
            <span class="choice-num">{{ choice.number }}</span>
            <span>{{ choice.text }}</span>
          </button>
        </template>

        <div class="loading-hint" v-else-if="store.isLoading">
          GM이 상황을 묘사하고 있습니다...
        </div>
      </div>
    </div>

    <!-- ══════════════════════════════════════════════════
         우측: 플레이어 상태 패널 (항상 표시)
    ══════════════════════════════════════════════════ -->
    <aside class="side-panel" v-if="store.player">
      <PlayerStatus :player="store.player" @player-updated="store.loadPlayer(store.player.player_id)" />
      <button class="home-btn" @click="goHome">🏠 메인</button>
    </aside>

    <!-- ══════════════════════════════════════════════════
         게임 오버 오버레이 (플레이어 HP = 0)
    ══════════════════════════════════════════════════ -->
    <transition name="gameover-fade">
      <div class="gameover-overlay" v-if="store.gameOver">
        <div class="gameover-box">
          <div class="gameover-skull">💀</div>
          <div class="gameover-title">GAME OVER</div>
          <div class="gameover-sub">{{ store.player?.name ?? '모험가' }}은(는) 쓰러졌다...</div>
          <div class="gameover-hint">잠시 후 메인 화면으로 돌아갑니다</div>
          <div class="gameover-bar-wrap">
            <div class="gameover-bar" :style="{ width: gameOverProgress + '%' }"></div>
          </div>
        </div>
      </div>
    </transition>

  </div>
</template>

<script setup>
import { ref, computed, watch, onMounted, nextTick } from 'vue'
import { useRouter } from 'vue-router'
import { useGameStore } from '../stores/game.js'
import PlayerStatus from '../components/PlayerStatus.vue'
import PixelSprite from '../components/PixelSprite.vue'
import { resolveSprite } from '../assets/sprites.js'

const router     = useRouter()
const store      = useGameStore()
const messagesEl = ref(null)
const battleLogEl= ref(null)
const fxKey      = ref(0)   // transition key for damage pop

const playerName = computed(() =>
  store.player?.name || localStorage.getItem('player_name') || '모험가'
)

// HP 퍼센트
const monsterHpPct = computed(() => {
  if (!store.currentBattle) return 0
  return Math.max(0, Math.min(100,
    (store.currentBattle.monster_hp / store.currentBattle.monster_hp_max) * 100
  ))
})
const playerHpPct = computed(() =>
  store.player
    ? Math.max(0, Math.min(100, (store.player.hp / store.player.hp_max) * 100))
    : 0
)
const playerMpPct = computed(() =>
  store.player && store.player.mp_max > 0
    ? Math.max(0, Math.min(100, (store.player.mp / store.player.mp_max) * 100))
    : 0
)

// 몬스터 스프라이트 키
const monsterSpriteKey = computed(() =>
  resolveSprite(store.currentBattle?.monster_key ?? '')
)

// 몬스터 이모지 (이름 기반 간단 매핑)
const monsterEmoji = computed(() => {
  const name = store.currentBattle?.monster_name ?? ''
  if (name.includes('드래곤') || name.includes('용')) return '🐲'
  if (name.includes('늑대') || name.includes('이리')) return '🐺'
  if (name.includes('고블린')) return '👺'
  if (name.includes('오크') || name.includes('오우거')) return '👹'
  if (name.includes('슬라임')) return '🫧'
  if (name.includes('해골') || name.includes('언데드') || name.includes('스켈레톤')) return '💀'
  if (name.includes('뱀') || name.includes('독')) return '🐍'
  if (name.includes('박쥐')) return '🦇'
  if (name.includes('거미')) return '🕷️'
  if (name.includes('요괴') || name.includes('귀신')) return '👻'
  if (name.includes('좀비')) return '🧟'
  if (name.includes('악마') || name.includes('데몬')) return '😈'
  return '⚔️'
})

// 전투 로그용 메시지 (최근 5개)
const battleMessages = computed(() => {
  return store.messages
    .filter(m => m.role === 'gm')
    .slice(-5)
    .map(m => m.text.replace(/<[^>]*>/g, '').slice(0, 60))
})

// lastTurnResult 바뀌면 데미지 이펙트 트리거
watch(() => store.lastTurnResult, (v) => {
  if (v) fxKey.value++
})

// ── 게임 오버 감지 → 3초 뒤 메인으로 ───────────────────────
const GAMEOVER_DURATION = 3000  // ms
const gameOverProgress  = ref(0)
let _goTimer = null

watch(() => store.gameOver, (isOver) => {
  if (!isOver) return
  gameOverProgress.value = 0
  const start = Date.now()
  const tick = () => {
    const elapsed = Date.now() - start
    gameOverProgress.value = Math.min(100, (elapsed / GAMEOVER_DURATION) * 100)
    if (elapsed < GAMEOVER_DURATION) {
      _goTimer = requestAnimationFrame(tick)
    } else {
      store.resetGame()
      router.push('/')
    }
  }
  _goTimer = requestAnimationFrame(tick)
})

// 채팅 스크롤
watch(() => store.messages, async () => {
  await nextTick()
  if (messagesEl.value) {
    messagesEl.value.scrollTop = messagesEl.value.scrollHeight
  }
  if (battleLogEl.value) {
    battleLogEl.value.scrollTop = battleLogEl.value.scrollHeight
  }
}, { deep: true })

onMounted(async () => {
  const player_id = Number(localStorage.getItem('player_id'))
  if (!player_id) { router.push('/'); return }

  const isNewGame = localStorage.getItem('is_new_game') === 'true'
  store.resetGame()
  await store.loadPlayer(player_id)

  if (isNewGame) {
    localStorage.removeItem('is_new_game')
    const p = store.player
    let startMsg = '게임을 시작한다. 현재 상황과 주변 환경을 짧게 설명해줘.'
    if (p?.story_config_id === 2) {
      // 무협: 문파 본산에서 제자로 시작
      startMsg = `게임을 시작한다. 나는 막 ${p.job_name}에 입문한 신입 제자다. 문파 본산의 분위기와 첫날의 상황을 생생하게 묘사해줘.`
    } else if (p?.story_config_id === 3) {
      // 동양 판타지: 수련지에서 시작
      startMsg = `게임을 시작한다. 나는 ${p.job_name} 수련을 막 시작한 초보 수련자다. 현재 있는 수련지의 분위기와 상황을 묘사해줘.`
    }
    await store.sendMessage(startMsg)
  } else {
    await store.loadHistory(player_id)
    if (store.messages.length === 0) {
      await store.sendMessage('게임을 이어한다. 현재 상황을 간단히 설명해줘.')
    } else if (store.choices.length === 0 && !store.inBattle) {
      await store.sendMessage('현재 상황과 선택지를 알려줘.')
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

async function doExplore() {
  await store.explore()
}

async function doBattle(action) {
  await store.executeBattleTurn(action)
}

function formatMsg(text) {
  if (!text) return ''
  return text
    .replace(/\[([^\]]*HP[^\]]*)\]/g, '<span class="hl-hp">[$1]</span>')
    .replace(/치명타!/g, '<span class="hl-crit">치명타!</span>')
    .replace(/\[(\d+) 데미지\]/g, '<span class="hl-dmg">[$1 데미지]</span>')
    .replace(/🏆.*전투 승리.*/g, '<span class="hl-win">$&</span>')
    .replace(/\n/g, '<br/>')
}
</script>

<style scoped>
/* ── 루트 레이아웃 ─────────────────────────── */
.game-root {
  display: flex;
  height: 100vh;
  background: #07070f;
  overflow: hidden;
  position: relative;
}

/* ══════════════════════════════════════════
   전투 화면
══════════════════════════════════════════ */
.battle-screen {
  flex: 1;
  display: flex;
  flex-direction: column;
  background: linear-gradient(180deg, #0d0510 0%, #0a0a18 100%);
  overflow: hidden;
}

/* 몬스터 존 */
.monster-zone {
  flex: 0 0 auto;
  padding: 1.2rem 1.5rem 0.5rem;
  background: linear-gradient(180deg, #110820 0%, transparent 100%);
}
.monster-card {
  display: flex;
  align-items: center;
  gap: 1.2rem;
  background: rgba(255,255,255,0.03);
  border: 1px solid rgba(255,80,60,0.2);
  border-radius: 12px;
  padding: 0.9rem 1.2rem;
}
.monster-portrait {
  width: 88px;
  height: 88px;
  background: rgba(255,80,60,0.05);
  border: 1px solid rgba(255,80,60,0.2);
  border-radius: 10px;
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
  overflow: hidden;
}
.monster-info { flex: 1; }
.monster-name {
  font-size: 1.1rem;
  font-weight: bold;
  color: #ff7755;
  margin-bottom: 0.5rem;
}
.hp-row {
  display: flex;
  align-items: center;
  gap: 0.5rem;
}
.hp-label {
  font-size: 0.72rem;
  color: #664444;
  font-weight: bold;
  width: 20px;
  flex-shrink: 0;
}
.mp-l { color: #334488; }
.hp-bar-wrap {
  flex: 1;
  height: 8px;
  background: #1a0e1e;
  border-radius: 4px;
  overflow: hidden;
}
.hp-bar {
  height: 100%;
  border-radius: 4px;
  transition: width 0.5s cubic-bezier(0.4, 0, 0.2, 1);
}
.hp-bar.monster  { background: linear-gradient(90deg, #bb2200, #ff5533); }
.hp-bar.player   { background: linear-gradient(90deg, #1a9944, #44cc77); }
.hp-bar.mp       { background: linear-gradient(90deg, #1144bb, #4488ff); }
.hp-bar.hp-critical { background: linear-gradient(90deg, #880000, #cc1100); animation: pulse-hp 0.6s infinite alternate; }
@keyframes pulse-hp { from { opacity:0.8 } to { opacity:1 } }
.hp-text {
  font-size: 0.75rem;
  color: #886666;
  width: 60px;
  text-align: right;
  flex-shrink: 0;
}

/* 이펙트 존 */
.battle-fx-zone {
  flex: 1;
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 0.5rem;
  min-height: 80px;
}
.battle-fx {
  text-align: center;
}
.fx-dealt { margin-bottom: 0.3rem; }
.fx-num {
  font-size: 2.2rem;
  font-weight: 900;
  color: #ffcc22;
  text-shadow: 0 0 20px rgba(255,200,0,0.6);
  display: block;
}
.fx-crit {
  font-size: 0.85rem;
  color: #ff9900;
  font-weight: bold;
  letter-spacing: 0.1em;
  display: block;
  margin-bottom: 0.2rem;
}
.fx-taken-num {
  font-size: 1.4rem;
  font-weight: bold;
  color: #ff5533;
  text-shadow: 0 0 12px rgba(255,80,40,0.5);
}
.fx-dodge { font-size: 1rem; color: #88ccff; font-weight: bold; }
.fx-miss  { font-size: 0.9rem; color: #666699; }

/* 이펙트 트랜지션 */
.dmg-pop-enter-active { transition: all 0.25s ease-out; }
.dmg-pop-leave-active { transition: all 0.3s ease-in; }
.dmg-pop-enter-from  { opacity: 0; transform: scale(0.5) translateY(20px); }
.dmg-pop-leave-to    { opacity: 0; transform: scale(1.1) translateY(-10px); }

/* 플레이어 존 */
.player-battle-zone {
  padding: 0.5rem 1.5rem 0.3rem;
  display: flex;
  align-items: center;
  gap: 1rem;
}
.player-battle-info { flex: 1; }
.pb-name {
  font-size: 0.82rem;
  color: #88aa66;
  font-weight: bold;
  display: block;
  margin-bottom: 0.3rem;
}
.mp-row { margin-top: 0.3rem; }
.turn-badge {
  font-size: 0.72rem;
  color: #443355;
  white-space: nowrap;
}

/* 전투 버튼 */
.battle-btn-row {
  display: flex;
  gap: 0.5rem;
  padding: 0.6rem 1rem;
  background: rgba(0,0,0,0.4);
  border-top: 1px solid rgba(255,80,60,0.15);
}
.bbtn {
  flex: 1;
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 0.2rem;
  padding: 0.7rem 0.3rem;
  border: 1px solid;
  border-radius: 8px;
  cursor: pointer;
  transition: all 0.12s;
  font-size: 0.8rem;
}
.bbtn:disabled { opacity: 0.35; cursor: not-allowed; }
.bbtn-icon { font-size: 1.3rem; line-height: 1; }
.bbtn-label { font-weight: bold; color: #ccc; }

.bbtn.attack {
  background: rgba(180,30,20,0.25);
  border-color: rgba(220,60,40,0.5);
}
.bbtn.attack:not(:disabled):hover {
  background: rgba(220,50,30,0.45);
  border-color: #ff5533;
  transform: translateY(-2px);
  box-shadow: 0 4px 12px rgba(220,60,40,0.3);
}
.bbtn.skill {
  background: rgba(80,40,160,0.25);
  border-color: rgba(120,80,220,0.5);
}
.bbtn.skill:not(:disabled):hover {
  background: rgba(100,60,200,0.4);
  border-color: #9966ff;
  transform: translateY(-2px);
}
.bbtn.item {
  background: rgba(20,80,30,0.25);
  border-color: rgba(40,140,60,0.5);
}
.bbtn.item:not(:disabled):hover {
  background: rgba(30,110,50,0.4);
  border-color: #44bb66;
  transform: translateY(-2px);
}
.bbtn.flee {
  background: rgba(20,30,80,0.25);
  border-color: rgba(50,80,180,0.4);
}
.bbtn.flee:not(:disabled):hover {
  background: rgba(30,50,120,0.4);
  border-color: #5577cc;
  transform: translateY(-2px);
}

/* 전투 로그 */
.battle-log {
  flex: 0 0 auto;
  max-height: 80px;
  overflow-y: auto;
  padding: 0.4rem 1rem;
  background: rgba(0,0,0,0.5);
  border-top: 1px solid rgba(255,255,255,0.04);
}
.blog-line {
  font-size: 0.75rem;
  color: #776699;
  line-height: 1.5;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
.blog-line:last-child { color: #9988bb; }

/* 전투 화면 슬라이드 트랜지션 */
.battle-slide-enter-active,
.battle-slide-leave-active {
  transition: all 0.3s ease;
}
.battle-slide-enter-from {
  opacity: 0;
  transform: translateY(30px);
}
.battle-slide-leave-to {
  opacity: 0;
  transform: translateY(-20px);
}

/* ══════════════════════════════════════════
   탐험 화면
══════════════════════════════════════════ */
.explore-screen {
  flex: 1;
  display: flex;
  flex-direction: column;
  overflow: hidden;
}

/* GM 채팅 */
.gm-chat {
  flex: 1;
  overflow-y: auto;
  padding: 1.2rem 1.4rem;
  display: flex;
  flex-direction: column;
  gap: 0.9rem;
}
.gm-chat::-webkit-scrollbar { width: 5px; }
.gm-chat::-webkit-scrollbar-thumb { background: #1e1830; border-radius: 3px; }

.chat-msg {
  display: flex;
  flex-direction: column;
  gap: 0.25rem;
  max-width: 90%;
}
.chat-msg.user { align-self: flex-end; align-items: flex-end; }
.chat-msg.gm   { align-self: flex-start; }

.chat-label {
  font-size: 0.7rem;
  color: #5544aa;
  font-weight: bold;
}
.user-lbl { color: #5566aa; }

.chat-body {
  background: #0e0d1c;
  border: 1px solid #1a1735;
  border-radius: 8px;
  padding: 0.65rem 0.9rem;
  font-size: 0.88rem;
  line-height: 1.7;
  color: #c0b0e8;
}
.chat-msg.user .chat-body {
  background: #111828;
  border-color: #1e2e50;
  color: #8899cc;
}
.typing    { color: #5544aa; animation: blink 0.9s infinite; }
.msg-system { opacity: 0.42; font-size: 0.8rem; border-color: transparent; background: transparent; padding: 0.2rem 0.5rem; }
.msg-error  { opacity: 0.28; font-size: 0.75rem; border-color: transparent; background: transparent; padding: 0.2rem 0.5rem; }
@keyframes blink { 0%,100%{opacity:1} 50%{opacity:0} }

/* 액션바 */
.action-bar {
  padding: 0.7rem 1rem;
  background: #09090f;
  border-top: 1px solid #12102a;
  display: flex;
  flex-wrap: wrap;
  gap: 0.45rem;
  align-items: center;
}

.action-btn {
  display: flex;
  align-items: center;
  gap: 0.4rem;
  padding: 0.5rem 0.9rem;
  border-radius: 6px;
  font-size: 0.85rem;
  font-weight: bold;
  cursor: pointer;
  transition: all 0.12s;
  border: 1px solid;
}
.action-btn:disabled { opacity: 0.35; cursor: not-allowed; }

/* 탐험 버튼 — 특별히 강조 */
.explore-btn {
  background: linear-gradient(135deg, rgba(180,60,20,0.3), rgba(140,30,10,0.4));
  border-color: rgba(220,80,40,0.6);
  color: #ff9977;
  font-size: 0.9rem;
  padding: 0.6rem 1.2rem;
}
.explore-btn:not(:disabled):hover {
  background: linear-gradient(135deg, rgba(220,70,30,0.5), rgba(180,40,20,0.6));
  border-color: #ff6644;
  transform: translateY(-1px);
  box-shadow: 0 3px 10px rgba(220,80,40,0.25);
}

/* 일반 선택지 버튼 */
.choice-btn {
  background: #0e0d1c;
  border-color: #211f40;
  color: #aaa0cc;
}
.choice-btn:hover {
  background: #161430;
  border-color: #4433aa;
  color: #ccc0ee;
  transform: translateY(-1px);
}
.choice-num {
  display: inline-flex;
  width: 18px;
  height: 18px;
  align-items: center;
  justify-content: center;
  background: #221f50;
  border-radius: 50%;
  font-size: 0.68rem;
  color: #7766cc;
  flex-shrink: 0;
}
.loading-hint {
  font-size: 0.78rem;
  color: #332255;
  font-style: italic;
}

/* ══════════════════════════════════════════
   사이드 패널
══════════════════════════════════════════ */
.side-panel {
  width: 210px;
  min-width: 210px;
  background: #08080f;
  border-left: 1px solid #12102a;
  padding: 0.9rem 0.8rem;
  overflow-y: auto;
  display: flex;
  flex-direction: column;
  gap: 0.7rem;
}
.home-btn {
  margin-top: auto;
  padding: 0.45rem;
  background: #0e0d1c;
  border: 1px solid #1a1835;
  border-radius: 5px;
  color: #443366;
  font-size: 0.78rem;
  cursor: pointer;
  transition: all 0.12s;
  text-align: center;
}
.home-btn:hover { background: #161430; color: #7755cc; }

/* ── 하이라이트 ─────────────────────────── */
:deep(.hl-hp)   { color: #44dd88; font-weight: bold; }
:deep(.hl-crit) { color: #ff9900; font-weight: bold; }
:deep(.hl-dmg)  { color: #ff6644; font-weight: bold; }
:deep(.hl-win)  { color: #ffdd44; font-weight: bold; }

/* ── 게임 오버 오버레이 ────────────────────────── */
.gameover-overlay {
  position: fixed;
  inset: 0;
  background: rgba(0, 0, 0, 0.85);
  display: flex;
  align-items: center;
  justify-content: center;
  z-index: 9999;
}
.gameover-box {
  text-align: center;
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 0.8rem;
}
.gameover-skull {
  font-size: 4rem;
  animation: skull-pulse 0.8s infinite alternate;
}
@keyframes skull-pulse {
  from { transform: scale(1);    opacity: 0.8; }
  to   { transform: scale(1.08); opacity: 1;   }
}
.gameover-title {
  font-size: 3rem;
  font-weight: 900;
  color: #cc1100;
  letter-spacing: 0.15em;
  text-shadow: 0 0 30px rgba(200,20,0,0.6);
}
.gameover-sub {
  font-size: 1.1rem;
  color: #aa8888;
}
.gameover-hint {
  font-size: 0.8rem;
  color: #554444;
  margin-top: 0.5rem;
}
.gameover-bar-wrap {
  width: 200px;
  height: 4px;
  background: #221111;
  border-radius: 2px;
  overflow: hidden;
  margin-top: 0.3rem;
}
.gameover-bar {
  height: 100%;
  background: #cc2200;
  border-radius: 2px;
  transition: width 0.1s linear;
}

/* 게임 오버 트랜지션 */
.gameover-fade-enter-active { transition: opacity 0.4s ease; }
.gameover-fade-leave-active { transition: opacity 0.3s ease; }
.gameover-fade-enter-from, .gameover-fade-leave-to { opacity: 0; }
</style>
