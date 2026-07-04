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

      <!-- 직업 선택 (모든 세계관 팩션별 그룹) -->
      <section class="section" v-if="form.story_config_id">
        <label>진영 / 직업 선택 <small>(비워두면 가챠)</small></label>

        <div
          v-for="group in currentFactionJobs"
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

        <!-- 가챠 (히든 직업 도전) -->
        <button
          class="job-btn gacha-btn"
          :class="{ active: form.job_key === null }"
          @click="form.job_key = null"
        >
          🎲 가챠 <span class="hint">히든 직업 도전</span>
        </button>

        <!-- 개발자: 히든 직업 직접 선택 -->
        <div v-if="devUnlocked && devHiddenGroup" class="faction-group hidden-dev" style="margin-top:1rem">
          <div class="faction-label">{{ devHiddenGroup.label }}</div>
          <div class="job-grid">
            <button
              v-for="j in devHiddenGroup.jobs" :key="j.key"
              class="job-btn hidden-dev"
              :class="{ active: form.job_key === j.key }"
              @click="form.job_key = j.key"
            >
              {{ j.name }}
              <span class="job-hint" v-if="j.hint">{{ j.hint }}</span>
            </button>
          </div>
        </div>
      </section>

      <!-- 비밀 코드 입력 (반투명·숨김) -->
      <input
        v-model="devCode"
        type="password"
        class="dev-input"
        :class="{ unlocked: devUnlocked }"
        placeholder="· · ·"
        autocomplete="off"
        maxlength="10"
      />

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
const devCode = ref('')

const devUnlocked = computed(() => devCode.value === 'DEV3124')

const form = ref({
  story_config_id: null,
  name:            '',
  job_key:         null,
})

// ── 판타지 진영별 직업 ─────────────────────────────────
const FANTASY_FACTION_JOBS = [
  {
    faction: '왕국',
    label:   '⚜ 왕국 (Kingdom)',
    cls:     'kingdom',
    jobs: [
      { key: 'knight', name: '성기사단',    hint: '방어·명예' },
      { key: 'priest', name: '빛의 성직자', hint: '치유·신성' },
      { key: 'mage',   name: '왕립 마법사', hint: '마법·지식' },
    ],
  },
  {
    faction: '길드',
    label:   '⚔ 모험가 길드',
    cls:     'guild',
    jobs: [
      { key: 'warrior', name: '용병',        hint: '전투·생존' },
      { key: 'archer',  name: '숲의 사냥꾼', hint: '속도·사냥' },
    ],
  },
  {
    faction: '어둠',
    label:   '🌑 어둠의 조합',
    cls:     'darkcult',
    jobs: [
      { key: 'rogue', name: '그림자 도적', hint: '암습·독' },
    ],
  },
]

// ── 동양 판타지 계(界)별 직업 ─────────────────────────
const EASTERN_FACTION_JOBS = [
  {
    faction: '선계',
    label:   '🌸 선계 (仙界)',
    cls:     'sungye',
    jobs: [
      { key: 'taoist',        name: '청운 도사', hint: '도술·수련' },
      { key: 'spirit_dancer', name: '선녀 무희', hint: '춤·선술' },
      { key: 'thunder_mage',  name: '뇌법 선인', hint: '천둥·번개' },
    ],
  },
  {
    faction: '인간계',
    label:   '🌿 인간계 (人界)',
    cls:     'ingan',
    jobs: [
      { key: 'exorcist',    name: '퇴마사', hint: '퇴마·결계' },
      { key: 'beast_tamer', name: '어수사', hint: '짐승·자연' },
    ],
  },
  {
    faction: '요계',
    label:   '🦊 요계 (妖界)',
    cls:     'yokai',
    jobs: [
      { key: 'shadow_fox', name: '구미호', hint: '변신·유혹' },
    ],
  },
]

// ── 무협 전용: 팩션별 문파 그룹 ──────────────────────
const MARTIAL_FACTION_JOBS = [
  {
    faction: '정파',
    label:   '⚔ 정파 (正派) — 구파일방',
    cls:     'jeongpa',
    jobs: [
      { key: 'swordsman', name: '화산파',   hint: '매화검법·속도' },
      { key: 'shaman_w',  name: '무당파',   hint: '태극·내공' },
      { key: 'monk',      name: '소림파',   hint: '금강불괴·체술' },
      { key: 'scholar',   name: '제갈세가', hint: '기문진법·전략' },
      { key: 'nangong',   name: '남궁세가', hint: '쾌검·속도' },
      { key: 'zhongnan',  name: '종남파',   hint: '균형·전천후' },
      { key: 'gaebang',   name: '개방',     hint: '항룡십팔장·강타' },
    ],
  },
  {
    faction: '사파',
    label:   '🗡 사파 (邪派)',
    cls:     'sapa',
    jobs: [
      { key: 'assassin',   name: '자객단',   hint: '암습·치명' },
      { key: 'wanderer',   name: '낭인',     hint: '자유 강호' },
      { key: 'tang_family', name: '사천당가', hint: '독술·암기' },
    ],
  },
  {
    faction: '마교',
    label:   '🔥 마교 (魔敎)',
    cls:     'magyo',
    jobs: [
      { key: 'cheonma', name: '마교', hint: '마공·파괴' },
    ],
  },
]

const currentFactionJobs = computed(() => {
  switch (form.value.story_config_id) {
    case 1: return FANTASY_FACTION_JOBS
    case 2: return MARTIAL_FACTION_JOBS
    case 3: return EASTERN_FACTION_JOBS
    default: return []
  }
})

// ── 히든 직업 (DEV 전용) ──────────────────────────────
const DEV_HIDDEN = {
  1: {
    label: '🔓 [DEV] 히든 직업',
    cls:   'hidden-dev',
    jobs: [
      { key: 'hero',        name: '용사',         hint: '선택받은 자' },
      { key: 'berserker',   name: '광전사',        hint: '광기·파괴충동' },
      { key: 'dark_knight', name: '저주받은 기사', hint: '저주·죽음의 힘' },
      { key: 'chaos_mage',  name: '마법 폭주자',   hint: '금지마법·혼돈' },
      { key: 'reaper',      name: '저승사자',      hint: '죽음을 다루는 자' },
      { key: 'vampire',     name: '피에 굶주린 자', hint: '불멸·흡혈' },
    ],
  },
  2: {
    label: '🔓 [DEV] 히든 직업',
    cls:   'hidden-dev',
    jobs: [
      { key: 'heaven_demon',   name: '천마신교',       hint: '백만대산·절대마공' },
      { key: 'cheongcheon',    name: '창천검종',       hint: '1인전승·절세검법' },
      { key: 'ghost_king',     name: '귀왕문',         hint: '귀왕음공·공포' },
      { key: 'blood_devil',    name: '혈교',           hint: '혈공·금지비전' },
      { key: 'possessed',      name: '귀신들린 무인',  hint: '빙의·혼돈' },
      { key: 'reborn_warrior', name: '무공 폐인',      hint: '절망에서 각성' },
    ],
  },
  3: {
    label: '🔓 [DEV] 히든 직업',
    cls:   'hidden-dev',
    jobs: [
      { key: 'heavenly_eye',   name: '천안통',            hint: '모든 것을 꿰뚫는 눈' },
      { key: 'phoenix',        name: '봉황의 가호',        hint: '봉황·불사재생' },
      { key: 'dragon_blood',   name: '용혈 각성자',        hint: '용의 혈맥 각성' },
      { key: 'immortal_body',  name: '불사신체',           hint: '죽지 않는 몸' },
      { key: 'demon_blood',    name: '요혈인',             hint: '요족의 피' },
      { key: 'fallen_immortal', name: '타락한 선인',       hint: '금단을 넘은 선인' },
    ],
  },
}

const devHiddenGroup = computed(() => DEV_HIDDEN[form.value.story_config_id] ?? null)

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
/* 무협 */
.faction-group.jeongpa  .faction-label { color: #88aaff; background: rgba(100,150,255,0.08); border-left: 3px solid #88aaff; }
.faction-group.sapa     .faction-label { color: #ffaa55; background: rgba(255,150,50,0.08);  border-left: 3px solid #ffaa55; }
.faction-group.magyo    .faction-label { color: #ff6688; background: rgba(255,80,100,0.08);  border-left: 3px solid #ff6688; }
/* 판타지 */
.faction-group.kingdom  .faction-label { color: #d4af37; background: rgba(212,175,55,0.08);  border-left: 3px solid #d4af37; }
.faction-group.guild    .faction-label { color: #88cc77; background: rgba(100,200,80,0.08);   border-left: 3px solid #88cc77; }
.faction-group.darkcult .faction-label { color: #cc3355; background: rgba(200,50,80,0.08);   border-left: 3px solid #cc3355; }
/* 동양 판타지 */
.faction-group.sungye   .faction-label { color: #88ccff; background: rgba(100,180,255,0.08); border-left: 3px solid #88ccff; }
.faction-group.ingan    .faction-label { color: #ffcc88; background: rgba(255,180,80,0.08);  border-left: 3px solid #ffcc88; }
.faction-group.yokai    .faction-label { color: #cc66ff; background: rgba(180,80,255,0.08);  border-left: 3px solid #cc66ff; }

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

/* 팩션별 활성 색상 — 무협 */
.job-btn.jeongpa:hover,  .job-btn.jeongpa.active  { border-color: #88aaff; color: #aaccff; background: rgba(100,150,255,0.1); }
.job-btn.sapa:hover,     .job-btn.sapa.active     { border-color: #ffaa55; color: #ffcc88; background: rgba(255,150,50,0.1); }
.job-btn.magyo:hover,    .job-btn.magyo.active    { border-color: #ff6688; color: #ff99aa; background: rgba(255,80,100,0.1); }
/* 판타지 */
.job-btn.kingdom:hover,  .job-btn.kingdom.active  { border-color: #d4af37; color: #ffe066; background: rgba(212,175,55,0.12); }
.job-btn.guild:hover,    .job-btn.guild.active    { border-color: #88cc77; color: #aaffaa; background: rgba(100,200,80,0.1); }
.job-btn.darkcult:hover, .job-btn.darkcult.active { border-color: #cc3355; color: #ff6688; background: rgba(200,50,80,0.12); }
/* 동양 판타지 */
.job-btn.sungye:hover,   .job-btn.sungye.active   { border-color: #88ccff; color: #bbddff; background: rgba(100,180,255,0.1); }
.job-btn.ingan:hover,    .job-btn.ingan.active    { border-color: #ffcc88; color: #ffddaa; background: rgba(255,180,80,0.1); }
.job-btn.yokai:hover,    .job-btn.yokai.active    { border-color: #cc66ff; color: #ee99ff; background: rgba(180,80,255,0.12); }
/* 팩션 없는 경우 기본 */
.job-btn.active:not([class*="jeongpa"]):not([class*="sapa"]):not([class*="magyo"]):not([class*="kingdom"]):not([class*="guild"]):not([class*="darkcult"]):not([class*="sungye"]):not([class*="ingan"]):not([class*="yokai"]) {
  border-color: #7755cc; background: #1a1530; color: #d0c0ff;
}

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

/* 개발자 히든 직업 */
.faction-group.hidden-dev .faction-label { color: #d4af37; background: rgba(212,175,55,0.06); border-left: 3px solid #d4af37; }
.job-btn.hidden-dev:hover,
.job-btn.hidden-dev.active { border-color: #d4af37; color: #ffdd66; background: rgba(212,175,55,0.12); }

/* 비밀 코드 입력 */
.dev-input {
  display: block;
  width: 100%;
  padding: 0.35rem 0;
  margin-bottom: 0.8rem;
  background: transparent;
  border: none;
  border-bottom: 1px solid rgba(255,255,255,0.06);
  color: rgba(255,255,255,0.12);
  font-family: monospace;
  font-size: 0.65rem;
  letter-spacing: 0.2em;
  text-align: center;
  outline: none;
  opacity: 0.4;
  transition: opacity 0.4s, border-color 0.4s, color 0.4s;
  box-sizing: border-box;
}
.dev-input:hover  { opacity: 0.65; border-color: rgba(255,255,255,0.1); }
.dev-input:focus  { opacity: 0.8;  border-color: rgba(255,255,255,0.18); color: rgba(255,255,255,0.25); }
.dev-input.unlocked {
  border-color: rgba(212,175,55,0.35);
  color: rgba(212,175,55,0.45);
  opacity: 0.7;
}
</style>
