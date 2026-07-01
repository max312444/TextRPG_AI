<template>
  <div class="status">
    <div class="name-row">
      <span class="player-name">{{ player.name }}</span>
      <span class="lv">Lv.{{ player.level }}</span>
    </div>
    <div class="job-name">{{ player.job_name }}</div>
    <div class="story-name">[ {{ player.story }} ]</div>

    <!-- HP -->
    <div class="stat-block">
      <div class="bar-label">
        <span>HP</span>
        <span>{{ player.hp }} / {{ player.hp_max }}</span>
      </div>
      <div class="bar">
        <div class="bar-fill hp" :style="{ width: hpPct + '%' }"></div>
      </div>
    </div>

    <!-- MP -->
    <div class="stat-block" v-if="player.mp_max > 0">
      <div class="bar-label">
        <span>MP</span>
        <span>{{ player.mp }} / {{ player.mp_max }}</span>
      </div>
      <div class="bar">
        <div class="bar-fill mp" :style="{ width: mpPct + '%' }"></div>
      </div>
    </div>

    <!-- EXP -->
    <div class="stat-block">
      <div class="bar-label">
        <span>EXP</span>
        <span>{{ player.exp }} / {{ player.exp_next }}</span>
      </div>
      <div class="bar">
        <div class="bar-fill exp" :style="{ width: expPct + '%' }"></div>
      </div>
    </div>

    <hr class="divider" />

    <!-- 스탯 그리드 -->
    <div class="stats-grid">
      <div class="stat-item" :class="statClass('atk')">⚔ ATK <b>{{ player.atk }}</b></div>
      <div class="stat-item" :class="statClass('def')">🛡 DEF <b>{{ player.def }}</b></div>
      <div class="stat-item" :class="statClass('agi')">🌀 AGI <b>{{ player.agi }}</b></div>
      <div class="stat-item" :class="statClass('spd')">💨 SPD <b>{{ player.spd }}</b></div>
    </div>

    <!-- 스탯 포인트 버튼 -->
    <button
      v-if="player.stat_points > 0"
      class="stat-points-btn"
      @click="openStatModal"
    >
      ✨ 포인트 분배 <b>{{ player.stat_points }}점</b>
    </button>

    <!-- 골드 / 위치 -->
    <div class="gold">💰 {{ player.gold?.toLocaleString() }} G</div>
    <div class="location">📍 {{ player.location }}</div>

    <!-- 상태이상 -->
    <div class="status-effects" v-if="hasStatus">
      <div
        v-for="(val, key) in player.status_effects"
        :key="key"
        class="status-tag"
        :class="key"
      >
        {{ STATUS_LABELS[key] || key }} {{ val.turns }}턴
      </div>
    </div>

    <!-- 전투 중 표시 -->
    <div class="in-battle" v-if="player.in_battle">⚔ 전투 중</div>

    <!-- 스킬 섹션 -->
    <div class="skills-section">
      <hr class="divider" />
      <div class="skills-header">
        <span class="skills-title">⚡ 보유 스킬</span>
        <button class="skill-all-btn" @click="openSkillModal">전체 보기</button>
      </div>
      <div
        v-for="s in skills.passive_skills"
        :key="s.skill_key"
        class="skill-item"
        @click="selectSkill(s)"
      >
        <span class="skill-badge passive">패</span>
        <span class="skill-name">{{ s.name }}</span>
        <span class="skill-lv">Lv.{{ s.skill_level }}</span>
      </div>
      <div
        v-for="s in skills.active_skills"
        :key="s.skill_key"
        class="skill-item"
        @click="selectSkill(s)"
      >
        <span class="skill-badge active">활</span>
        <span class="skill-name">{{ s.name }}</span>
        <span class="skill-lv">Lv.{{ s.skill_level }}</span>
        <span class="skill-mp">MP {{ s.mp_cost }}</span>
      </div>
      <div v-if="!skills.passive_skills?.length && !skills.active_skills?.length" class="no-skill">
        스킬 없음
      </div>
    </div>
  </div>

  <!-- ══════════════════════════════════════
       스탯 분배 모달
  ══════════════════════════════════════ -->
  <Teleport to="body">
    <div v-if="showStatModal" class="modal-overlay" @click.self="closeStatModal">
      <div class="modal stat-modal">
        <div class="modal-header">
          <span>✨ 스탯 포인트 분배</span>
          <button class="modal-close" @click="closeStatModal">✕</button>
        </div>
        <div class="modal-body">
          <div class="points-left">
            남은 포인트: <b class="pt-num">{{ remainingPoints }}</b>
          </div>
          <div class="stat-row" v-for="(stat, key) in statInputs" :key="key">
            <span class="stat-label">{{ stat.label }}</span>
            <span class="stat-current">{{ player[key] }}</span>
            <div class="stat-controls">
              <button class="ctrl-btn" @click="decStat(key)" :disabled="stat.added <= 0">−</button>
              <span class="stat-added" :class="{ positive: stat.added > 0 }">+{{ stat.added }}</span>
              <button class="ctrl-btn" @click="incStat(key)" :disabled="remainingPoints <= 0">+</button>
            </div>
            <span class="stat-after">→ {{ player[key] + stat.added }}</span>
          </div>
        </div>
        <div class="modal-footer">
          <button class="btn-cancel" @click="closeStatModal">취소</button>
          <button class="btn-confirm" @click="confirmStats" :disabled="totalAdded === 0 || statLoading">
            {{ statLoading ? '적용 중...' : '확인' }}
          </button>
        </div>
      </div>
    </div>
  </Teleport>

  <!-- ══════════════════════════════════════
       스킬 정보 모달 (단일 스킬)
  ══════════════════════════════════════ -->
  <Teleport to="body">
    <div v-if="selectedSkill" class="modal-overlay" @click.self="selectedSkill = null">
      <div class="modal skill-detail-modal">
        <div class="modal-header">
          <span>
            <span class="skill-badge" :class="selectedSkill.skill_type">
              {{ selectedSkill.skill_type === 'active' ? '활' : '패' }}
            </span>
            {{ selectedSkill.name }}
            <span class="skill-lv-badge">Lv.{{ selectedSkill.skill_level }}</span>
          </span>
          <button class="modal-close" @click="selectedSkill = null">✕</button>
        </div>
        <div class="modal-body">
          <p class="skill-desc">{{ selectedSkill.description }}</p>
          <div class="skill-stats">
            <div v-if="selectedSkill.skill_type === 'active'">
              <div class="skill-stat-row">💠 MP 소모: <b>{{ selectedSkill.mp_cost }}</b></div>
              <div class="skill-stat-row">⚔ 대미지 배율: <b>{{ selectedSkill.active_effect ?? selectedSkill.effect_value }}x</b></div>
              <div class="skill-stat-row">📈 최대 레벨: <b>Lv.{{ selectedSkill.max_level }}</b></div>
            </div>
            <div v-else-if="selectedSkill.passive_bonus">
              <div v-for="(val, k) in filteredBonus(selectedSkill.passive_bonus)" :key="k" class="skill-stat-row">
                {{ BONUS_LABELS[k] }}: <b>+{{ val }}%</b>
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>
  </Teleport>

  <!-- ══════════════════════════════════════
       전체 스킬 목록 모달 (보유 + 잠긴)
  ══════════════════════════════════════ -->
  <Teleport to="body">
    <div v-if="showSkillModal" class="modal-overlay" @click.self="showSkillModal = false">
      <div class="modal all-skill-modal">
        <div class="modal-header">
          <span>📖 스킬 목록 — {{ player.job_name }}</span>
          <button class="modal-close" @click="showSkillModal = false">✕</button>
        </div>
        <div class="modal-body skill-list-body">
          <div v-if="allSkillsLoading" class="loading-msg">로딩 중...</div>
          <template v-else>
            <!-- 보유 스킬 -->
            <div class="skill-section-title">보유 스킬</div>
            <div
              v-for="s in allSkills.owned"
              :key="s.skill_key"
              class="all-skill-row owned"
              @click="previewSkill(s)"
            >
              <span class="skill-badge" :class="s.skill_type">{{ s.skill_type === 'active' ? '활' : '패' }}</span>
              <span class="all-skill-name">{{ s.name }}</span>
              <span class="all-skill-lv">Lv.{{ s.skill_level }}</span>
              <span v-if="s.skill_type === 'active'" class="all-skill-mp">MP {{ s.mp_cost }}</span>
              <span class="all-skill-tier">T{{ s.unlock_tier }}</span>
            </div>
            <div v-if="!allSkills.owned?.length" class="no-skill">없음</div>

            <!-- 잠긴 스킬 -->
            <div class="skill-section-title locked-title">미해금 스킬</div>
            <div
              v-for="s in allSkills.locked"
              :key="s.skill_key"
              class="all-skill-row locked"
              @click="previewSkill(s)"
            >
              <span class="skill-badge locked">{{ s.skill_type === 'active' ? '활' : '패' }}</span>
              <span class="all-skill-name">{{ s.name }}</span>
              <span class="all-skill-unlock">Lv.{{ s.unlock_level }} / T{{ s.unlock_tier }}</span>
              <span class="lock-icon">🔒</span>
            </div>
            <div v-if="!allSkills.locked?.length" class="no-skill">없음</div>
          </template>
        </div>
      </div>
    </div>
  </Teleport>

  <!-- 스킬 미리보기 (전체 목록에서 클릭) -->
  <Teleport to="body">
    <div v-if="previewedSkill" class="modal-overlay" @click.self="previewedSkill = null">
      <div class="modal skill-detail-modal">
        <div class="modal-header">
          <span>
            <span class="skill-badge" :class="previewedSkill.skill_type === 'active' ? 'active' : 'passive'">
              {{ previewedSkill.skill_type === 'active' ? '활' : '패' }}
            </span>
            {{ previewedSkill.name }}
            <span v-if="previewedSkill.skill_level" class="skill-lv-badge">Lv.{{ previewedSkill.skill_level }}</span>
            <span v-else class="lock-badge">🔒 Lv.{{ previewedSkill.unlock_level }} / T{{ previewedSkill.unlock_tier }}에 해금</span>
          </span>
          <button class="modal-close" @click="previewedSkill = null">✕</button>
        </div>
        <div class="modal-body">
          <p class="skill-desc">{{ previewedSkill.description }}</p>
          <div class="skill-stats">
            <div v-if="previewedSkill.skill_type === 'active'">
              <div class="skill-stat-row">💠 MP 소모: <b>{{ previewedSkill.mp_cost }}</b></div>
              <div class="skill-stat-row">⚔ 대미지 배율: <b>{{ previewedSkill.active_effect ?? previewedSkill.effect_value }}x</b></div>
              <div class="skill-stat-row">📈 최대 레벨: <b>Lv.{{ previewedSkill.max_level }}</b></div>
            </div>
          </div>
        </div>
      </div>
    </div>
  </Teleport>
</template>

<script setup>
import { ref, computed, watch, reactive } from 'vue'
import { getSkills, getAllSkills, distributeStats } from '../api/index.js'

const props = defineProps({
  player: { type: Object, required: true }
})

const emit = defineEmits(['player-updated'])

// ── 스킬 데이터 ──────────────────────────────────────────────
const skills    = ref({ passive_skills: [], active_skills: [] })
const allSkills = ref({ owned: [], locked: [] })
const allSkillsLoading = ref(false)

async function loadSkills() {
  if (props.player?.player_id) {
    try {
      skills.value = await getSkills(props.player.player_id)
    } catch {}
  }
}

watch(() => props.player?.player_id, loadSkills, { immediate: true })
watch(() => props.player?.level, loadSkills)

// ── 스텟 분배 모달 ───────────────────────────────────────────
const showStatModal = ref(false)
const statLoading   = ref(false)

const statInputs = reactive({
  atk: { label: '⚔ ATK', added: 0 },
  def: { label: '🛡 DEF', added: 0 },
  agi: { label: '🌀 AGI', added: 0 },
  spd: { label: '💨 SPD', added: 0 },
})

const totalAdded      = computed(() => Object.values(statInputs).reduce((s, v) => s + v.added, 0))
const remainingPoints = computed(() => (props.player.stat_points || 0) - totalAdded.value)

function openStatModal() {
  Object.values(statInputs).forEach(v => { v.added = 0 })
  showStatModal.value = true
}

function closeStatModal() {
  showStatModal.value = false
}

function incStat(key) {
  if (remainingPoints.value > 0) statInputs[key].added++
}

function decStat(key) {
  if (statInputs[key].added > 0) statInputs[key].added--
}

async function confirmStats() {
  if (totalAdded.value === 0) return
  statLoading.value = true
  try {
    await distributeStats(props.player.player_id, {
      atk: statInputs.atk.added,
      def: statInputs.def.added,
      agi: statInputs.agi.added,
      spd: statInputs.spd.added,
    })
    emit('player-updated')
    showStatModal.value = false
  } catch (e) {
    console.error(e)
  } finally {
    statLoading.value = false
  }
}

// ── 스킬 모달 ────────────────────────────────────────────────
const showSkillModal  = ref(false)
const selectedSkill   = ref(null)
const previewedSkill  = ref(null)

function selectSkill(skill) {
  selectedSkill.value = skill
}

async function openSkillModal() {
  showSkillModal.value = true
  if (!allSkills.value.owned?.length && !allSkills.value.locked?.length) {
    allSkillsLoading.value = true
    try {
      allSkills.value = await getAllSkills(props.player.player_id)
    } catch {}
    allSkillsLoading.value = false
  }
}

watch(showSkillModal, async (open) => {
  if (open) {
    allSkillsLoading.value = true
    try {
      allSkills.value = await getAllSkills(props.player.player_id)
    } catch {}
    allSkillsLoading.value = false
  }
})

function previewSkill(skill) {
  previewedSkill.value = skill
}

function filteredBonus(bonus) {
  return Object.fromEntries(Object.entries(bonus).filter(([, v]) => v > 0))
}

// ── 직업 친화 스탯 ───────────────────────────────────────────
const JOB_AFFINITY = {
  warrior:['atk'], mage:['agi'], rogue:['spd'], priest:['mp_max'],
  knight:['def'], archer:['agi'], berserker:['atk'], reaper:['spd'],
  hero:['atk','def'], vampire:['spd'], dark_knight:['atk','def'], chaos_mage:['agi'],
  swordsman:['atk'], monk:['def'], assassin:['spd'], shaman_w:['mp_max'],
  scholar:['agi'], wanderer:['atk','agi'], blood_devil:['atk'], ghost_king:['agi'],
  heaven_demon:['atk','agi'], poison_master:['agi'], possessed:['atk'], reborn_warrior:['atk'],
  exorcist:['agi'], beast_tamer:['agi'], spirit_dancer:['spd'], taoist:['def','mp_max'],
  thunder_mage:['agi'], shadow_fox:['spd'], demon_blood:['atk'], immortal_body:['def'],
  heavenly_eye:['agi'], dragon_blood:['atk'], fallen_immortal:['agi'], phoenix:['spd'],
  jobless:[],
}

function statClass(stat) {
  const job = props.player.job_key || props.player.job_name
  const primary = JOB_AFFINITY[job] || []
  return primary.includes(stat) ? 'stat-primary' : ''
}

// ── 라벨 상수 ────────────────────────────────────────────────
const STATUS_LABELS = {
  bleeding: '🩸출혈', poison: '☠️중독', burn: '🔥화상',
  stun: '⚡기절', freeze: '❄️빙결', regen: '💚재생',
  attack_up: '⬆️공격↑', defense_up: '🛡️방어↑',
}

const BONUS_LABELS = {
  atk_pct: '⚔ ATK', def_pct: '🛡 DEF',
  agi_pct: '🌀 AGI', spd_pct: '💨 SPD',
  hp_pct:  '❤ HP',  mp_pct:  '💙 MP',
}

// ── 계산값 ───────────────────────────────────────────────────
const hpPct  = computed(() => Math.max(0, Math.min(100, (props.player.hp / props.player.hp_max) * 100)))
const mpPct  = computed(() => Math.max(0, Math.min(100, (props.player.mp / props.player.mp_max) * 100)))
const expPct = computed(() => {
  if (!props.player.exp_next) return 0
  return Math.max(0, Math.min(100, (props.player.exp / props.player.exp_next) * 100))
})
const hasStatus = computed(() =>
  props.player.status_effects && Object.keys(props.player.status_effects).length > 0
)
</script>

<style scoped>
/* ── 기본 레이아웃 ──────────────────────────── */
.status {
  display: flex;
  flex-direction: column;
  gap: 0.6rem;
  font-size: 0.88rem;
  color: #c0b0e0;
}
.name-row { display: flex; justify-content: space-between; align-items: baseline; }
.player-name { font-size: 1.1rem; font-weight: bold; color: #d4af37; }
.lv          { font-size: 0.8rem; color: #8877aa; }
.job-name    { color: #aa88ff; font-size: 0.9rem; }
.story-name  { color: #667799; font-size: 0.75rem; }

.stat-block { display: flex; flex-direction: column; gap: 0.25rem; }
.bar-label  { display: flex; justify-content: space-between; font-size: 0.78rem; }

.bar {
  height: 6px;
  background: #1a1530;
  border-radius: 3px;
  overflow: hidden;
}
.bar-fill { height: 100%; border-radius: 3px; transition: width 0.3s; }
.bar-fill.hp  { background: linear-gradient(90deg, #44aa66, #88dd88); }
.bar-fill.mp  { background: linear-gradient(90deg, #4466cc, #88aaff); }
.bar-fill.exp { background: linear-gradient(90deg, #aa7700, #ffcc44); }

.divider { border: none; border-top: 1px solid #1a1530; margin: 0.2rem 0; }

.stats-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 0.3rem; }
.stat-item  { padding: 0.2rem 0.4rem; border-radius: 4px; font-size: 0.82rem; color: #a090c0; }
.stat-item.stat-primary {
  background: rgba(212,175,55,0.08);
  color: #d4af37;
  border: 1px solid rgba(212,175,55,0.2);
}
.stat-item b { font-weight: bold; }

/* ── 스텟 분배 버튼 ─────────────────────────── */
.stat-points-btn {
  width: 100%;
  padding: 0.4rem 0.6rem;
  background: rgba(255,204,68,0.1);
  border: 1px solid rgba(255,204,68,0.35);
  border-radius: 6px;
  color: #ffcc44;
  font-size: 0.82rem;
  cursor: pointer;
  transition: background 0.2s;
  text-align: left;
}
.stat-points-btn:hover { background: rgba(255,204,68,0.2); }
.pt-num { color: #ffe080; }

.gold     { color: #d4af37; font-size: 0.85rem; }
.location { color: #6688aa; font-size: 0.8rem; }

.status-effects { display: flex; flex-wrap: wrap; gap: 0.3rem; }
.status-tag {
  font-size: 0.72rem;
  padding: 0.1rem 0.4rem;
  border-radius: 3px;
  background: rgba(255,100,100,0.15);
  border: 1px solid rgba(255,100,100,0.3);
  color: #ff9999;
}
.status-tag.regen,.status-tag.attack_up,.status-tag.defense_up {
  background: rgba(100,255,100,0.1);
  border-color: rgba(100,255,100,0.3);
  color: #88dd88;
}

.in-battle {
  color: #ff6644;
  font-size: 0.82rem;
  font-weight: bold;
  padding: 0.3rem 0.5rem;
  background: rgba(255,100,68,0.1);
  border: 1px solid rgba(255,100,68,0.3);
  border-radius: 4px;
  text-align: center;
}

/* ── 스킬 섹션 ──────────────────────────────── */
.skills-section { display: flex; flex-direction: column; gap: 0.3rem; }

.skills-header { display: flex; justify-content: space-between; align-items: center; }
.skills-title  { font-size: 0.8rem; color: #9977cc; font-weight: bold; }

.skill-all-btn {
  font-size: 0.7rem;
  padding: 0.15rem 0.5rem;
  background: rgba(150,100,255,0.15);
  border: 1px solid rgba(150,100,255,0.3);
  border-radius: 4px;
  color: #bb99ff;
  cursor: pointer;
}
.skill-all-btn:hover { background: rgba(150,100,255,0.25); }

.skill-item {
  display: flex;
  align-items: center;
  gap: 0.4rem;
  font-size: 0.78rem;
  cursor: pointer;
  padding: 0.2rem 0.3rem;
  border-radius: 4px;
  transition: background 0.15s;
}
.skill-item:hover { background: rgba(255,255,255,0.05); }

.skill-badge {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 18px; height: 18px;
  border-radius: 3px;
  font-size: 0.65rem;
  font-weight: bold;
  flex-shrink: 0;
}
.skill-badge.passive {
  background: rgba(100,150,255,0.2);
  border: 1px solid rgba(100,150,255,0.4);
  color: #88aaff;
}
.skill-badge.active {
  background: rgba(255,150,50,0.2);
  border: 1px solid rgba(255,150,50,0.4);
  color: #ffaa55;
}
.skill-badge.locked {
  background: rgba(100,100,100,0.2);
  border: 1px solid rgba(100,100,100,0.4);
  color: #666;
}

.skill-name { flex: 1; color: #c0b0e0; }
.skill-lv   { color: #7755cc; font-size: 0.72rem; }
.skill-mp   { color: #5588ff; font-size: 0.72rem; }
.no-skill   { color: #554466; font-size: 0.75rem; }

/* ══════════════════════════════════════════
   공통 모달
══════════════════════════════════════════ */
.modal-overlay {
  position: fixed;
  inset: 0;
  background: rgba(0,0,0,0.65);
  display: flex;
  align-items: center;
  justify-content: center;
  z-index: 1000;
}

.modal {
  background: #1a1230;
  border: 1px solid #3a2a60;
  border-radius: 12px;
  width: min(380px, 90vw);
  max-height: 80vh;
  display: flex;
  flex-direction: column;
  box-shadow: 0 8px 32px rgba(0,0,0,0.6);
}

.modal-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 1rem 1.2rem 0.8rem;
  border-bottom: 1px solid #2a1a50;
  font-size: 0.95rem;
  font-weight: bold;
  color: #d4af37;
}

.modal-close {
  background: none;
  border: none;
  color: #7755aa;
  font-size: 1rem;
  cursor: pointer;
  padding: 0 0.2rem;
}
.modal-close:hover { color: #cc88ff; }

.modal-body {
  padding: 1rem 1.2rem;
  overflow-y: auto;
  flex: 1;
}

.modal-footer {
  padding: 0.8rem 1.2rem;
  display: flex;
  justify-content: flex-end;
  gap: 0.6rem;
  border-top: 1px solid #2a1a50;
}

/* ── 스탯 분배 모달 내부 ────────────────────── */
.points-left {
  font-size: 0.9rem;
  color: #c0b0e0;
  margin-bottom: 1rem;
  text-align: center;
}
.pt-num { color: #ffcc44; font-size: 1.1rem; }

.stat-row {
  display: flex;
  align-items: center;
  gap: 0.5rem;
  padding: 0.5rem 0;
  border-bottom: 1px solid #2a1a40;
  font-size: 0.85rem;
}
.stat-label   { width: 60px; color: #aa88cc; }
.stat-current { width: 32px; text-align: right; color: #d4af37; font-weight: bold; }
.stat-after   { width: 48px; text-align: right; color: #88ddaa; font-size: 0.82rem; }

.stat-controls {
  flex: 1;
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 0.5rem;
}
.ctrl-btn {
  width: 26px; height: 26px;
  background: rgba(150,100,255,0.15);
  border: 1px solid rgba(150,100,255,0.3);
  border-radius: 5px;
  color: #bb99ff;
  font-size: 1rem;
  cursor: pointer;
  display: flex;
  align-items: center;
  justify-content: center;
  line-height: 1;
}
.ctrl-btn:hover:not(:disabled) { background: rgba(150,100,255,0.3); }
.ctrl-btn:disabled { opacity: 0.3; cursor: not-allowed; }

.stat-added { min-width: 28px; text-align: center; color: #666; font-size: 0.85rem; }
.stat-added.positive { color: #88ddaa; font-weight: bold; }

.btn-cancel {
  padding: 0.4rem 1rem;
  background: rgba(100,80,140,0.2);
  border: 1px solid rgba(100,80,140,0.4);
  border-radius: 6px;
  color: #aa88cc;
  cursor: pointer;
  font-size: 0.85rem;
}
.btn-cancel:hover { background: rgba(100,80,140,0.35); }

.btn-confirm {
  padding: 0.4rem 1.2rem;
  background: rgba(100,200,120,0.2);
  border: 1px solid rgba(100,200,120,0.4);
  border-radius: 6px;
  color: #88ddaa;
  cursor: pointer;
  font-size: 0.85rem;
  font-weight: bold;
}
.btn-confirm:hover:not(:disabled) { background: rgba(100,200,120,0.35); }
.btn-confirm:disabled { opacity: 0.4; cursor: not-allowed; }

/* ── 스킬 상세 모달 ─────────────────────────── */
.skill-lv-badge {
  font-size: 0.75rem;
  color: #7755cc;
  margin-left: 0.4rem;
}
.lock-badge {
  font-size: 0.72rem;
  color: #665577;
  margin-left: 0.4rem;
}

.skill-desc {
  color: #c0b0e0;
  font-size: 0.85rem;
  line-height: 1.5;
  margin-bottom: 1rem;
}
.skill-stats { display: flex; flex-direction: column; gap: 0.3rem; }
.skill-stat-row {
  font-size: 0.82rem;
  color: #aa88cc;
  padding: 0.25rem 0;
  border-bottom: 1px solid #1e1440;
}
.skill-stat-row b { color: #d4af37; }

/* ── 전체 스킬 모달 ─────────────────────────── */
.all-skill-modal { width: min(420px, 92vw); }
.skill-list-body { display: flex; flex-direction: column; gap: 0.2rem; }

.skill-section-title {
  font-size: 0.78rem;
  color: #9977cc;
  font-weight: bold;
  margin-top: 0.4rem;
  margin-bottom: 0.3rem;
  padding-bottom: 0.2rem;
  border-bottom: 1px solid #2a1a50;
}
.locked-title { color: #554466; margin-top: 0.8rem; }

.all-skill-row {
  display: flex;
  align-items: center;
  gap: 0.4rem;
  padding: 0.35rem 0.4rem;
  border-radius: 5px;
  font-size: 0.8rem;
  cursor: pointer;
  transition: background 0.15s;
}
.all-skill-row.owned:hover  { background: rgba(255,255,255,0.05); }
.all-skill-row.locked { opacity: 0.5; }
.all-skill-row.locked:hover { background: rgba(255,255,255,0.03); }

.all-skill-name   { flex: 1; color: #c0b0e0; }
.all-skill-lv     { color: #7755cc; font-size: 0.72rem; }
.all-skill-mp     { color: #5588ff; font-size: 0.72rem; }
.all-skill-tier   { color: #443355; font-size: 0.7rem; margin-left: auto; }
.all-skill-unlock { color: #554466; font-size: 0.7rem; margin-left: auto; }
.lock-icon        { font-size: 0.7rem; }

.loading-msg { text-align: center; color: #665588; padding: 1rem; }
</style>
