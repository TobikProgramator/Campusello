<script setup lang="ts">
import { computed, useId } from 'vue'

const props = withDefaults(
  defineProps<{
    size?: number | 'sm' | 'md' | 'lg' | 'xl'
    showText?: boolean
    subtitle?: string
    textClass?: string
  }>(),
  {
    size: 36,
    showText: false,
    subtitle: '',
    textClass: '',
  }
)

// Gradient ids must be unique per instance: a hidden copy (e.g. the desktop sidebar on phones) would otherwise own them and the visible logo renders without its gradients
const uid = useId()

const pixelSize = computed(() => {
  if (typeof props.size === 'number') return props.size
  switch (props.size) {
    case 'sm':
      return 28
    case 'lg':
      return 44
    case 'xl':
      return 64
    case 'md':
    default:
      return 36
  }
})
</script>

<template>
  <div class="inline-flex items-center gap-3">
    <!-- Campusello Icon Badge -->
    <div
      class="relative grid shrink-0 place-items-center overflow-hidden rounded-xl bg-gradient-to-br from-slate-900 via-slate-950 to-zinc-950 shadow-md shadow-blue-600/25 ring-1 ring-white/15"
      :style="{ width: `${pixelSize}px`, height: `${pixelSize}px` }"
    >
      <svg
        viewBox="0 0 512 512"
        class="h-full w-full"
        fill="none"
        xmlns="http://www.w3.org/2000/svg"
      >
        <defs>
          <linearGradient :id="`${uid}-ribbon-upper`" x1="100%" y1="0%" x2="0%" y2="100%">
            <stop offset="0%" stop-color="#38bdf8"/>
            <stop offset="35%" stop-color="#2563eb"/>
            <stop offset="85%" stop-color="#4f46e5"/>
            <stop offset="100%" stop-color="#6366f1"/>
          </linearGradient>
          <linearGradient :id="`${uid}-ribbon-lower`" x1="0%" y1="100%" x2="100%" y2="0%">
            <stop offset="0%" stop-color="#4338ca"/>
            <stop offset="45%" stop-color="#2563eb"/>
            <stop offset="85%" stop-color="#06b6d4"/>
            <stop offset="100%" stop-color="#67e8f9"/>
          </linearGradient>
          <radialGradient :id="`${uid}-ambient-glow`" cx="50%" cy="50%" r="50%">
            <stop offset="0%" stop-color="#2563eb" stop-opacity="0.35"/>
            <stop offset="60%" stop-color="#3b82f6" stop-opacity="0.12"/>
            <stop offset="100%" stop-color="#020617" stop-opacity="0"/>
          </radialGradient>
        </defs>

        <!-- Subtle Blue Aura -->
        <circle cx="256" cy="256" r="175" :fill="`url(#${uid}-ambient-glow)`"/>

        <!-- Lower Ribbon -->
        <path
          d="M 116 220 C 106 280 134 350 196 386 C 252 418 322 410 368 360"
          fill="none"
          :stroke="`url(#${uid}-ribbon-lower)`"
          stroke-width="64"
          stroke-linecap="round"
        />

        <!-- Upper Ribbon -->
        <path
          d="M 368 152 C 324 102 254 94 196 126 C 134 162 106 232 116 292"
          fill="none"
          :stroke="`url(#${uid}-ribbon-upper)`"
          stroke-width="64"
          stroke-linecap="round"
        />

        <!-- 3D Shine Accent -->
        <path
          d="M 342 162 C 304 122 250 118 206 142 C 160 168 136 218 138 266"
          fill="none"
          stroke="#ffffff"
          stroke-width="8"
          stroke-linecap="round"
          opacity="0.45"
        />

        <!-- Financial Clarity Star -->
        <g transform="translate(328, 256)">
          <path
            d="M 0 -36 Q 0 0 36 0 Q 0 0 0 36 Q 0 0 -36 0 Q 0 0 0 -36 Z"
            fill="#ffffff"
          />
          <circle cx="0" cy="0" r="7" fill="#67e8f9"/>
        </g>

        <!-- Spark Accent -->
        <g transform="translate(382, 206) scale(0.38)">
          <path
            d="M 0 -30 Q 0 0 30 0 Q 0 0 0 30 Q 0 0 -30 0 Q 0 0 0 -30 Z"
            fill="#38bdf8"
          />
        </g>
      </svg>
    </div>

    <!-- Optional Typography Wordmark -->
    <div v-if="showText" :class="textClass">
      <span class="block text-[15px] font-bold tracking-tight text-zinc-900 dark:text-zinc-100">
        Campus<span class="text-blue-600 dark:text-blue-400">ello</span>
      </span>
      <span v-if="subtitle" class="block text-xs font-medium text-zinc-500 dark:text-zinc-400">
        {{ subtitle }}
      </span>
    </div>
  </div>
</template>
