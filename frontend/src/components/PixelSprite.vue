<template>
  <svg
    :width="size"
    :height="size"
    :viewBox="`0 0 ${cols} ${rows}`"
    shape-rendering="crispEdges"
    xmlns="http://www.w3.org/2000/svg"
    :class="['pixel-sprite', animated && 'pixel-animated']"
    :style="svgStyle"
  >
    <template v-for="(row, ry) in pixels" :key="ry">
      <rect
        v-for="(color, cx) in row"
        :key="cx"
        v-if="color"
        :x="cx"
        :y="ry"
        width="1"
        height="1"
        :fill="color"
      />
    </template>
  </svg>
</template>

<script setup>
import { computed } from 'vue'
import { PALETTE, SPRITES, resolveSprite } from '../assets/sprites.js'

const props = defineProps({
  // 직접 스프라이트 키 ('yoho', 'gangsi' 등) 또는 monster_key
  spriteKey:   { type: String, default: 'default_enemy' },
  // monster_key로 자동 해석할지 여부
  autoResolve: { type: Boolean, default: false },
  // 표시 크기 (픽셀)
  size:        { type: Number, default: 96 },
  // 둥둥 뜨는 애니메이션
  animated:    { type: Boolean, default: true },
  // 추가 스타일
  extraStyle:  { type: Object, default: () => ({}) },
})

const resolvedKey = computed(() =>
  props.autoResolve ? resolveSprite(props.spriteKey) : (SPRITES[props.spriteKey] ? props.spriteKey : 'default_enemy')
)

const spriteData = computed(() => SPRITES[resolvedKey.value] ?? SPRITES.default_enemy)

const rows = computed(() => spriteData.value.length)
const cols = computed(() => spriteData.value[0]?.length ?? 16)

const pixels = computed(() =>
  spriteData.value.map(row =>
    Array.from(row).map(ch => PALETTE[ch] ?? null)
  )
)

const svgStyle = computed(() => ({
  imageRendering: 'pixelated',
  ...props.extraStyle,
}))
</script>

<style scoped>
.pixel-sprite {
  display: block;
  image-rendering: pixelated;
  image-rendering: crisp-edges;
}

.pixel-animated {
  animation: sprite-float 2.8s ease-in-out infinite;
  filter: drop-shadow(0 6px 18px rgba(150, 80, 255, 0.35));
}

@keyframes sprite-float {
  0%,  100% { transform: translateY(0px);   filter: drop-shadow(0 6px 18px rgba(150, 80, 255, 0.35)); }
  50%        { transform: translateY(-6px);  filter: drop-shadow(0 12px 24px rgba(150, 80, 255, 0.55)); }
}
</style>
