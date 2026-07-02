<template>
  <div class="create-wrap">
    <div class="create-card">
      <h2>캐릭터 생성</h2>

      <!-- 세계관 선택 -->
      <section class="section">
        <label>세계관 선택</label>
        <div class="story-grid">
          <button
            v-for="s in stories" :key="s.id"
            class="story-btn"
            :class="{ active: form.story_config_id === s.id }"
            @click="form.story_config_id = s.id"
          >
            <span class="story-name">{{ s.name }}</span>
            <span class="story-desc">{{ s.description }}</span>
          </button>
        </div>
      </section>

      <!-- 이름 입력 -->
      <section class="section">
        <label>캐릭터 이름 <small>(비워두면 랜덤)</small></label>
        <input
          v-model="form.name"
          class="text-input"
          placeholder="이름을 입력하세요..."
          maxlength="20"
        />
      </section>

      <!-- 직업 선택 (무협은 팩션별 그룹) -->
      <section class="section" v-if="form.story_config_id">
        <label>문파 / 직업 선택 <small>(비워두면 가챠)</small></label>

        <!-- 무협: 팩션 그룹 UI -->
        <template v-if="form.story_config_id === 2">
          <div
            v-for="group in MARTIAL_FACTION_JOBS"
            :key="group.faction"
            class="faction-group"
            :class="group.cls"
          >
            <div class="faction-label">{{ group.label }}</div>
            <div class="job-grid">
              <button
                v-for="j in group.jobs" :key="j.key"
                class="job-btn"
                :class="{ active: form.job_key === j.key, [group.cls]: true }"
                @click="form.job_key = j.key"
              >
                {{ j.name }}
                <span class="job-hint" v-if="j.hint">{{ j.hint }}</span>
              </button>
            </div>
          </div>
          <!-- 가챠 (히든) -->
          <button
            class="job-btn gacha-btn"
            :class="{ active: form.job_key === null }"
            @click="form.job_key = null"
          >
            🎲 가챠 <span class="hint">히든 문파 도전</span>
          </button>
        </template>

        <!-- 판타지 / 동양 판타지: 기존 그리드 -->
        <template v-else>
          <div class="job-grid">
            <button
              class="job-btn"
              :class="{ active: form.job_key === null }"
              @click="form.job_key = null"
            >
              🎲 가챠 <span class="hint">(히든 직업 도전)</span>
            </button>
            <button
              v-for="j in availableJobs" :key="j.key"
              class="job-btn"
              :class="{ active: form.job_key === j.key }"
              @click="form.job_key = j.key"
            >
              {{ j.name }}
            </button>
          </div>
        </template>
      </section>

      <!-- 생성 버튼 -->
      <button
        class="btn-create"
        :disabled="!form.story_config_id || loading"
        @click="handleCreate"
      >
        {{ loading ? '생성 중...' : '모험을 시작한다' }}
      </button>

      <!-- 에러 -->
      <p class="error" v-if="error">{{ error }}</p>
    </div>
  </div>
</template>

<script setup>
import { ref, watch, computed } from 'vue'
import { useRouter } from 'vue-router'
import * as api from '../api/index.js'
import { useGameStore } from '../stores/game.js'

const router  = useRouter()
const store   = useGameStore()
const stories = ref([])
const loading = ref(false)
const error   = ref('')

const form = ref({
  story_config_id: null,
  name:            '',
  job_key:         null,
})

// 판타지 / 동양판타지 직업 목록
const STORY_JOBS = {
  1: [
    { key: 'warrior',  name: '전사' },
    { key: 'mage',     name: '마법사' },
    { key: 'rogue',    name: '도적' },
    { key: 'priest',   name: '성직자' },
    { key: 'knight',   name: '기사' },
    { key: 'archer',   name: '궁수' },
  ],
  3: [
    { key: 'exorcist',      name: '퇴마사' },
    { key: 'beast_tamer',   name: '어수사' },
    { key: 'spirit_dancer', name: '무희' },
    { key: 'taoist',        name: '도사' },
    { key: 'thunder_mage',  name: '뇌법사' },
    { key: 'shadow_fox',    name: '화호' },
  ],
}

// 무협 전용: 팩션별 문파 그룹
const MARTIAL_FACTION_JOBS = [
  {
    faction: '정파',
    label:   '⚔ 정파 (正派)',
    cls:     'jeongpa',
    jobs: [
      { key: 'swordsman', name: '화산파',  hint: '검법' },
      { key: 'shaman_w',  name: '무당파',  hint: '내공·태극' },
      { key: 'monk',      name: '소림파',  hint: '육체강화' },
      { key: 'scholar',   name: '제갈세가', hint: '기문진법' },
      { key: 'nangong',   name: '남궁세가', hint: '속도·검' },
      { key: 'zhongnan',  name: '종남파',  hint: '균형 검법' },
    ],
  },
  {
    faction: '사파',
    label:   '🗡 사파 (邪派)',
    cls:     'sapa',
    jobs: [
      { key: 'assassin', name: '자객단', hint: '암습·치명' },
      { key: 'wanderer', name: '낭인',   hint: '자유 강호' },
      { key: 'gaebang',  name: '개방',   hint: '타격·생존' },
    ],
  },
  {
    faction: '마교',
    label:   '🔥 마교 (魔敎)',
    cls:     'magyo',
    jobs: [
      { key: 'cheonma', name: '천마교', hint: '마공·파괴' },
    ],
  },
]

const availableJobs = computed(() =>
  form.value.story_config_id ? (STORY_JOBS[form.value.story_config_id] || []) : []
)

// 세계관 변경 시 직업 초기화
watch(() => form.value.story_config_id, () => {
  form.value.job_key = null
})

// 세계관 로드
;(async () => {
  stories.value = await api.getStories()
})()

async function handleCreate() {
  if (!form.value.story_config_id) return
  loading.value = true
  error.value   = ''

  try {
    const result = await api.createPlayer({
      story_config_id: form.value.story_config_id,
      name:            form.value.name || undefined,
      job_key:         form.value.job_key || undefined,
    })

    if (result.player_id) {
      // 프론트엔드 상태 완전 초기화
      store.resetGame()
      localStorage.clear()

      // 새 캐릭터 전용 플래그
      localStorage.setItem('player_id', result.player_id)
      localStorage.setItem('player_name', result.name)
      localStorage.setItem('is_new_game', 'true')
      router.push('/game')
    } else {
      error.value = result.detail || '생성 실패'
    }
  } catch (e) {
    error.value = '서버 연결 오류'
  } finally {
    loading.value = false
  }
}
</script>

<style scoped>
.create-wrap {
  display: flex;
  align-items: center;
  justify-content: center;
  min-height: 100vh;
  background: #0a0a0f;
  padding: 2rem;
}
.create-card {
  width: 100%;
  max-width: 640px;
  background: rgba(15, 12, 25, 0.95);
  border: 1px solid #3a2e50;
  border-radius: 12px;
  padding: 2rem;
}
h2 {
  color: #d4af37;
  font-size: 1.5rem;
  margin-bottom: 2rem;
  text-align: center;
}
.section {
  margin-bottom: 1.8rem;
}
.section > label {
  display: block;
  color: #a090c0;
  font-size: 0.9rem;
  margin-bottom: 0.7rem;
}
.section > label small { opacity: 0.6; font-size: 0.8rem; }

.story-grid, .job-grid {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 0.6rem;
}
.story-btn {
  display: flex;
  flex-direction: column;
  padding: 0.8rem;
  background: #16111f;
  border: 1px solid #2a2040;
  border-radius: 8px;
  color: #c0b0e0;
  cursor: pointer;
  transition: all 0.2s;
  text-align: left;
}
.story-btn:hover, .story-btn.active {
  border-color: #d4af37;
  background: #1f1830;
}
.story-btn.active { color: #d4af37; }
.story-name { font-weight: bold; font-size: 0.95rem; }
.story-desc { font-size: 0.7rem; opacity: 0.6; margin-top: 0.3rem; }

/* 팩션 그룹 */
.faction-group {
  margin-bottom: 1rem;
}
.faction-label {
  font-size: 0.8rem;
  font-weight: bold;
  margin-bottom: 0.5rem;
  padding: 0.25rem 0.5rem;
  border-radius: 4px;
  letter-spacing: 0.03em;
}
.faction-group.jeongpa .faction-label { color: #88aaff; background: rgba(100,150,255,0.08); border-left: 3px solid #88aaff; }
.faction-group.sapa    .faction-label { color: #ffaa55; background: rgba(255,150,50,0.08);  border-left: 3px solid #ffaa55; }
.faction-group.magyo   .faction-label { color: #ff6688; background: rgba(255,80,100,0.08);  border-left: 3px solid #ff6688; }

.job-btn {
  padding: 0.6rem 0.5rem;
  background: #16111f;
  border: 1px solid #2a2040;
  border-radius: 6px;
  color: #c0b0e0;
  cursor: pointer;
  font-family: inherit;
  font-size: 0.85rem;
  transition: all 0.15s;
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 0.15rem;
}
.job-btn:hover { background: #1a1530; }

/* 팩션별 활성 색상 */
.job-btn.jeongpa:hover, .job-btn.jeongpa.active { border-color: #88aaff; color: #aaccff; background: rgba(100,150,255,0.1); }
.job-btn.sapa:hover,    .job-btn.sapa.active    { border-color: #ffaa55; color: #ffcc88; background: rgba(255,150,50,0.1); }
.job-btn.magyo:hover,   .job-btn.magyo.active   { border-color: #ff6688; color: #ff99aa; background: rgba(255,80,100,0.1); }
.job-btn.active:not(.jeongpa):not(.sapa):not(.magyo) { border-color: #7755cc; background: #1a1530; color: #d0c0ff; }

.job-btn .job-hint { font-size: 0.68rem; opacity: 0.55; }
.job-btn .hint     { font-size: 0.72rem; opacity: 0.5; }

.gacha-btn {
  width: 100%;
  margin-top: 0.5rem;
  padding: 0.7rem;
  border-color: #d4af37;
  color: #d4af37;
  background: rgba(212,175,55,0.06);
}
.gacha-btn:hover, .gacha-btn.active { background: rgba(212,175,55,0.15); color: #ffdd66; }

.text-input {
  width: 100%;
  padding: 0.7rem 1rem;
  background: #16111f;
  border: 1px solid #2a2040;
  border-radius: 6px;
  color: #e0d8c0;
  font-family: inherit;
  font-size: 1rem;
  outline: none;
}
.text-input:focus { border-color: #7755cc; }

.btn-create {
  width: 100%;
  padding: 1rem;
  background: #d4af37;
  color: #0a0a0f;
  border: none;
  border-radius: 8px;
  font-size: 1.1rem;
  font-weight: bold;
  font-family: inherit;
  cursor: pointer;
  transition: background 0.2s;
}
.btn-create:hover:not(:disabled) { background: #f0cc55; }
.btn-create:disabled { opacity: 0.4; cursor: not-allowed; }

.error { color: #ff6666; text-align: center; margin-top: 1rem; font-size: 0.9rem; }
</style>
