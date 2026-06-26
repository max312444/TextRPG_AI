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

    <!-- 스탯 -->
    <div class="stats-grid">
      <div class="stat-item">⚔️ ATK <b>{{ player.atk }}</b></div>
      <div class="stat-item">🛡️ DEF <b>{{ player.def }}</b></div>
      <div class="stat-item">🌀 AGI <b>{{ player.agi }}</b></div>
      <div class="stat-item">💨 SPD <b>{{ player.spd }}</b></div>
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
  </div>
</template>

<script setup>
import { computed } from 'vue'

const props = defineProps({
  player: { type: Object, required: true }
})

const STATUS_LABELS = {
  bleeding: '🩸출혈',
  poison:   '☠️중독',
  burn:     '🔥화상',
  stun:     '⚡기절',
  freeze:   '❄️빙결',
  regen:    '💚재생',
  attack_up:'⬆️공격↑',
  defense_up:'🛡️방어↑',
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

.divider { border: none; border-top: 1px solid #2a2040; margin: 0.2rem 0; }

.stats-grid {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 0.4rem;
}
.stat-item { font-size: 0.82rem; color: #a090c0; }
.stat-item b { color: #e0d8c0; }

.stat-points {
  font-size: 0.82rem;
  color: #ffcc44;
  background: rgba(255,200,0,0.08);
  border: 1px solid rgba(255,200,0,0.2);
  border-radius: 4px;
  padding: 0.3rem 0.5rem;
}

.gold     { color: #ffcc44; font-size: 0.85rem; }
.location { color: #8899aa; font-size: 0.8rem; }

.status-effects {
  display: flex;
  flex-wrap: wrap;
  gap: 0.3rem;
}
.status-tag {
  font-size: 0.75rem;
  padding: 0.2rem 0.4rem;
  border-radius: 4px;
  background: rgba(100,50,150,0.3);
  border: 1px solid rgba(150,80,200,0.3);
  color: #cc88ff;
}
.status-tag.bleeding { background: rgba(150,30,30,0.3); border-color: rgba(200,60,60,0.3); color: #ff8888; }
.status-tag.poison   { background: rgba(30,100,30,0.3); border-color: rgba(60,150,60,0.3); color: #88cc88; }
.status-tag.burn     { background: rgba(150,70,0,0.3);  border-color: rgba(200,100,0,0.3); color: #ffaa44; }
.status-tag.freeze   { background: rgba(20,80,150,0.3); border-color: rgba(40,120,200,0.3);color: #88ccff; }

.in-battle {
  color: #ff6655;
  font-size: 0.8rem;
  font-weight: bold;
  animation: pulse 1.5s infinite;
}
@keyframes pulse { 50% { opacity: 0.5; } }
</style>
