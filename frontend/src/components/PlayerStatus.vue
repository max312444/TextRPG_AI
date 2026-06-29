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

    <!-- 스탯 (직업 추천 스탯 하이라이트) -->
    <div class="stats-grid">
      <div class="stat-item" :class="statClass('atk')">⚔️ ATK <b>{{ player.atk }}</b></div>
      <div class="stat-item" :class="statClass('def')">🛡️ DEF <b>{{ player.def }}</b></div>
      <div class="stat-item" :class="statClass('agi')">🌀 AGI <b>{{ player.agi }}</b></div>
      <div class="stat-item" :class="statClass('spd')">💨 SPD <b>{{ player.spd }}</b></div>
    </div>

    <!-- 스탯 포인트 -->
    <div class="stat-points" v-if="player.stat_points > 0">
      ✨ 분배 가능 포인트: <b>{{ player.stat_points }}</b>
    </div>

    <!-- 골드 -->
    <div class="gold">💰 {{ player.gold.toLocaleString() }} G</div>

    <!-- 위치 -->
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
    <div class="in-battle" v-if="player.in_battle">⚔️ 전투 중</div>

    <!-- 스킬 목록 -->
    <div class="skills-section" v-if="skills.passive_skills?.length || skills.active_skills?.length">
      <hr class="divider" />
      <div class="skills-title">⚡ 보유 스킬</div>
      <div
        v-for="s in skills.passive_skills"
        :key="s.skill_key"
        class="skill-item"
      >
        <span class="skill-badge passive">패</span>
        <span class="skill-name">{{ s.name }}</span>
        <span class="skill-lv">Lv.{{ s.skill_level }}</span>
      </div>
      <div
        v-for="s in skills.active_skills"
        :key="s.skill_key"
        class="skill-item"
      >
        <span class="skill-badge active">활</span>
        <span class="skill-name">{{ s.name }}</span>
        <span class="skill-lv">Lv.{{ s.skill_level }}</span>
        <span class="skill-mp">MP {{ s.mp_cost }}</span>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, watch } from 'vue'
import { getSkills } from '../api/index.js'

const props = defineProps({
  player: { type: Object, required: true }
})

const skills = ref({ passive_skills: [], active_skills: [] })

// 플레이어 변경 시 스킬 로드
async function loadSkills() {
  if (props.player?.player_id) {
    try {
      skills.value = await getSkills(props.player.player_id)
    } catch (e) {
      // 조용히 무시
    }
  }
}

watch(() => props.player?.player_id, loadSkills, { immediate: true })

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

const STATUS_LABELS = {
  bleeding:   '🩸출혈',
  poison:     '☠️중독',
  burn:       '🔥화상',
  stun:       '⚡기절',
  freeze:     '❄️빙결',
  regen:      '💚재생',
  attack_up:  '⬆️공격↑',
  defense_up: '🛡️방어↑',
}

const hpPct  = computed(() => Math.max(0, Math.min(100, (props.player.hp  / props.player.hp_max)  * 100)))
const mpPct  = computed(() => Math.max(0, Math.min(100, (props.player.mp  / props.player.mp_max)  * 100)))
const expPct = computed(() => {
  if (!props.player.exp_next) return 0
  return Math.max(0, Math.min(100, (props.player.exp / props.player.exp_next) * 100))
})
const hasStatus = computed(() =>
  props.player.status_effects && Object.keys(props.player.status_effects).length > 0
)
</script>

<style scoped>
.status {
  display: flex;
  flex-direction: column;
  gap: 0.6rem;
  font-size: 0.88rem;
  color: #c0b0e0;
}
.name-row {
  display: flex;
  justify-content: space-between;
  align-items: baseline;
}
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
.bar-fill {
  height: 100%;
  border-radius: 3px;
  transition: width 0.3s;
}
.bar-fill.hp  { background: linear-gradient(90deg, #44aa66, #88dd88); }
.bar-fill.mp  { background: linear-gradient(90deg, #4466cc, #88aaff); }
.bar-fill.exp { background: linear-gradient(90deg, #aa7700, #ffcc44); }

.divider { border: none; border-top: 1px solid #1a1530; margin: 0.2rem 0; }

.stats-grid {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 0.3rem;
}
.stat-item {
  padding: 0.2rem 0.4rem;
  border-radius: 4px;
  font-size: 0.82rem;
  color: #a090c0;
}
.stat-item.stat-primary {
  background: rgba(212,175,55,0.08);
  color: #d4af37;
  border: 1px solid rgba(212,175,55,0.2);
}
.stat-item b { font-weight: bold; }

.stat-points {
  color: #ffcc44;
  font-size: 0.82rem;
  padding: 0.3rem 0.5rem;
  background: rgba(255,204,68,0.08);
  border-radius: 4px;
  border: 1px solid rgba(255,204,68,0.2);
}

.gold     { color: #d4af37; font-size: 0.85rem; }
.location { color: #6688aa; font-size: 0.8rem; }

.status-effects {
  display: flex;
  flex-wrap: wrap;
  gap: 0.3rem;
}
.status-tag {
  font-size: 0.72rem;
  padding: 0.1rem 0.4rem;
  border-radius: 3px;
  background: rgba(255,100,100,0.15);
  border: 1px solid rgba(255,100,100,0.3);
  color: #ff9999;
}
.status-tag.regen, .status-tag.attack_up, .status-tag.defense_up {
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

/* ── 스킬 ─────────────────────────────────────── */
.skills-section { display: flex; flex-direction: column; gap: 0.3rem; }

.skills-title {
  font-size: 0.8rem;
  color: #9977cc;
  font-weight: bold;
  margin-bottom: 0.1rem;
}

.skill-item {
  display: flex;
  align-items: center;
  gap: 0.4rem;
  font-size: 0.78rem;
}

.skill-badge {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 18px;
  height: 18px;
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

.skill-name { flex: 1; color: #c0b0e0; }
.skill-lv   { color: #7755cc; font-size: 0.72rem; }
.skill-mp   { color: #5588ff; font-size: 0.72rem; margin-left: 0.2rem; }
</style>
