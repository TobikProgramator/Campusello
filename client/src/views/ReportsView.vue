<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { ArrowDown, ArrowUp, ChartNoAxesColumn, PieChart } from 'lucide-vue-next'
import { budgetApi } from '../services/api'
import { usePreferencesStore } from '../stores/preferences'
import type { CategoryStat, WeeklyStat } from '../types/budget'

const preferences = usePreferencesStore()
const categories = ref<CategoryStat[]>([])
const weeks = ref<WeeklyStat[]>([])
const error = ref('')
const total = computed(() => categories.value.reduce((sum, item) => sum + item.amount, 0))
const maxWeek = computed(() => Math.max(...weeks.value.map((week) => week.amount), 1))
const change = computed(() => {
  if (weeks.value.length < 2) return 0
  const previous = weeks.value[weeks.value.length - 2].amount
  const current = weeks.value[weeks.value.length - 1].amount
  return previous === 0 ? 0 : Math.round((current - previous) / previous * 100)
})
onMounted(async () => {
  try {
    ;[categories.value, weeks.value] = await Promise.all([budgetApi.categoryStats(), budgetApi.weeklyStats()])
  } catch {
    error.value = 'Přehledy se nepodařilo načíst.'
  }
})
</script>

<template>
  <div class="space-y-6">
    <p class="text-sm text-zinc-500">Zjisti, kam tvoje peníze tento měsíc nejčastěji míří.</p>
    <p v-if="error" role="alert" class="text-sm text-rose-600">{{ error }}</p>
    <div class="grid gap-5 lg:grid-cols-2">
      <section class="rounded-2xl border border-zinc-200 bg-white p-5 shadow-soft dark:border-zinc-800 dark:bg-zinc-900 sm:p-6">
        <div class="flex items-start justify-between"><div><h2 class="text-sm font-semibold">Výdaje podle kategorií</h2><p class="mt-1 text-xs text-zinc-400">Aktuální měsíc</p></div><span class="grid size-9 place-items-center rounded-xl bg-blue-50 text-blue-600 dark:bg-blue-950/40 dark:text-blue-400"><PieChart :size="17" /></span></div>
        <div v-if="categories.length" class="mt-7 space-y-5">
          <div v-for="item in categories" :key="item.category">
            <div class="mb-2 flex items-center justify-between text-xs"><span class="font-medium">{{ item.category }}</span><span class="text-zinc-500">{{ preferences.displayMoney(item.amount) }} <span class="text-zinc-400">· {{ total ? Math.round(item.amount / total * 100) : 0 }} %</span></span></div>
            <div class="h-2 overflow-hidden rounded-full bg-zinc-100 dark:bg-zinc-800"><div class="h-full rounded-full bg-blue-600 dark:bg-blue-500" :style="{ width: `${total ? item.amount / total * 100 : 0}%` }"></div></div>
          </div>
          <div class="flex justify-between border-t border-zinc-100 pt-4 text-xs dark:border-zinc-800"><span class="text-zinc-500">Celkové výdaje</span><span class="font-semibold">{{ preferences.displayMoney(total) }}</span></div>
        </div>
        <div v-else class="py-14 text-center text-xs text-zinc-400">Až přidáš výdaje, uvidíš tu jejich rozložení.</div>
      </section>

      <section class="rounded-2xl border border-zinc-200 bg-white p-5 shadow-soft dark:border-zinc-800 dark:bg-zinc-900 sm:p-6">
        <div class="flex items-start justify-between"><div><h2 class="text-sm font-semibold">Týdenní výdaje</h2><p class="mt-1 text-xs text-zinc-400">Srovnání posledních 4 týdnů</p></div><span class="grid size-9 place-items-center rounded-xl bg-blue-50 text-blue-600 dark:bg-blue-950/40 dark:text-blue-400"><ChartNoAxesColumn :size="17" /></span></div>
        <div v-if="weeks.length" class="mt-8 flex h-52 items-end justify-around gap-3 border-b border-zinc-100 px-2 dark:border-zinc-800">
          <div v-for="(week, index) in weeks" :key="week.week" class="flex h-full flex-1 flex-col items-center justify-end gap-2">
            <span class="text-[9px] text-zinc-400">{{ preferences.displayMoney(week.amount) }}</span>
            <div class="w-full max-w-14 rounded-t-lg transition-all" :class="index === weeks.length - 1 ? 'bg-blue-600 dark:bg-blue-500 shadow-sm shadow-blue-500/25' : 'bg-blue-100 dark:bg-blue-950/60'" :style="{ height: `${Math.max(week.amount / maxWeek * 76, 4)}%` }"></div>
            <span class="mb-2 text-[10px] text-zinc-400">{{ week.week }}</span>
          </div>
        </div>
        <div class="mt-5 flex items-center gap-2 rounded-xl bg-zinc-50 px-3 py-3 dark:bg-zinc-800/60">
          <span class="grid size-7 place-items-center rounded-lg" :class="change > 0 ? 'bg-rose-100 text-rose-600 dark:bg-rose-950 dark:text-rose-400' : 'bg-emerald-100 text-emerald-600 dark:bg-emerald-950 dark:text-emerald-400'"><ArrowUp v-if="change > 0" :size="14" /><ArrowDown v-else :size="14" /></span>
          <p class="text-[11px] text-zinc-500">Výdaje oproti minulému týdnu <strong class="text-zinc-800 dark:text-zinc-200">{{ change > 0 ? '+' : '' }}{{ change }} %</strong></p>
        </div>
      </section>
    </div>
  </div>
</template>
