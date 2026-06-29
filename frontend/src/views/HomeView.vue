<template>
  <div class="home">
    <div class="title-card">
      <h1 class="title">⚔️ TextRPG AI</h1>
      <p class="subtitle">AI가 이끄는 텍스트 RPG</p>
      <div class="btn-group">
        <button class="btn btn-primary" @click="$router.push('/create')">새 게임</button>
        <button class="btn btn-secondary" @click="continueGame" :disabled="!hasSave">
          이어하기
        </button>
      </div>
    </div>
  </div>
</template>

<script setup>
import { computed } from 'vue'
import { useRouter } from 'vue-router'
import { useGameStore } from '../stores/game.js'

const router  = useRouter()
const store   = useGameStore()
const hasSave = computed(() => !!localStorage.getItem('player_id'))

function continueGame() {
  if (hasSave.value) {
    // 이전 인메모리 상태 초기화 후 로드 (데이터 격리)
    store.resetGame()
    router.push('/game')
  }
}
</script>

<style scoped>
.home {
  display: flex;
  align-items: center;
  justify-content: center;
  min-height: 100vh;
  background: radial-gradient(ellipse at center, #1a1020 0%, #0a0a0f 70%);
}
.title-card {
  text-align: center;
  padding: 3rem 4rem;
  border: 1px solid #3a2e50;
  border-radius: 12px;
  background: rgba(20, 15, 30, 0.8);
}
.title {
  font-size: 3rem;
  color: #d4af37;
  text-shadow: 0 0 20px rgba(212,175,55,0.5);
  margin-bottom: 0.5rem;
}
.subtitle {
  color: #8877aa;
  font-size: 1.1rem;
  margin-bottom: 2.5rem;
}
.btn-group {
  display: flex;
  gap: 1rem;
  justify-content: center;
}
.btn {
  padding: 0.75rem 2rem;
  border-radius: 6px;
  border: none;
  font-size: 1rem;
  cursor: pointer;
  font-family: inherit;
  transition: all 0.2s;
}
.btn-primary {
  background: #d4af37;
  color: #0a0a0f;
  font-weight: bold;
}
.btn-primary:hover { background: #f0cc55; }
.btn-secondary {
  background: transparent;
  color: #8877aa;
  border: 1px solid #3a2e50;
}
.btn-secondary:hover:not(:disabled) {
  border-color: #8877aa;
  color: #d0c0e0;
}
.btn-secondary:disabled { opacity: 0.3; cursor: not-allowed; }
</style>
