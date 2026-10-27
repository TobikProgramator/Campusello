<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import {
  ArrowDownRight,
  ArrowUpRight,
  ChevronLeft,
  ChevronRight,
  CreditCard,
  Download,
  Info,
  Layers,
  PieChart,
  RotateCcw,
  TrendingDown,
  TrendingUp,
  Wallet,
} from 'lucide-vue-next'
import ChartReadout from '../components/ChartReadout.vue'
import { bandIndexAt, useChartScrub } from '../composables/useChartScrub'
import { budgetApi } from '../services/api'
import { notifyError } from '../services/notices'
import { hasCached, swr } from '../services/cache'
import { usePreferencesStore } from '../stores/preferences'
import type { ReportData, StatsPeriod } from '../types/budget'

const preferences = usePreferencesStore()

const period = ref<StatsPeriod>('month')
const currentDate = ref(new Date())
const loading = ref(false)
const error = ref('')
const report = ref<ReportData | null>(null)

const periods: { id: StatsPeriod; label: string }[] = [
  { id: 'day', label: 'Den' },
  { id: 'week', label: 'Týden' },
  { id: 'month', label: 'Měsíc' },
  { id: 'year', label: 'Rok' },
  { id: 'all', label: 'Vše' },
]

function formatIso(d: Date) {
  const year = d.getFullYear()
  const month = String(d.getMonth() + 1).padStart(2, '0')
  const day = String(d.getDate()).padStart(2, '0')
  return `${year}-${month}-${day}`
}

async function loadData() {
  const iso = formatIso(currentDate.value)
  const key = `report:${period.value}:${iso}`
  // Painted from cache: refresh quietly instead of blanking the page with a spinner
  loading.value = !hasCached(key)
  error.value = ''
  try {
    await swr(key, () => budgetApi.report(period.value, iso), (d) => { report.value = d })
  } catch {
    error.value = 'Statistiky se nepodařilo načíst.'
  } finally {
    loading.value = false
  }
}

watch(period, () => {
  loadData()
})

async function exportData(format: 'csv' | 'json') {
  try {
    await budgetApi.downloadExport(format)
  } catch {
    notifyError('Export se nepodařilo stáhnout.', 'Zkontroluj připojení a zkus to znovu.')
  }
}

function navigate(direction: -1 | 1) {
  if (period.value === 'all') return
  const d = new Date(currentDate.value)
  if (period.value === 'day') {
    d.setDate(d.getDate() + direction)
  } else if (period.value === 'week') {
    d.setDate(d.getDate() + direction * 7)
  } else if (period.value === 'month') {
    d.setMonth(d.getMonth() + direction)
  } else if (period.value === 'year') {
    d.setFullYear(d.getFullYear() + direction)
  }
  currentDate.value = d
  loadData()
}

function resetToCurrent() {
  currentDate.value = new Date()
  loadData()
}

onMounted(() => {
  loadData()
})

// Visual color helper
function getCategoryColor(color?: string) {
  const map: Record<string, { bg: string; text: string; dot: string; bar: string }> = {
    emerald: { bg: 'bg-emerald-50 dark:bg-emerald-950/40', text: 'text-emerald-700 dark:text-emerald-400', dot: 'bg-emerald-500', bar: 'bg-emerald-500' },
    green: { bg: 'bg-emerald-50 dark:bg-emerald-950/40', text: 'text-emerald-700 dark:text-emerald-400', dot: 'bg-emerald-500', bar: 'bg-emerald-500' },
    amber: { bg: 'bg-amber-50 dark:bg-amber-950/40', text: 'text-amber-700 dark:text-amber-400', dot: 'bg-amber-500', bar: 'bg-amber-500' },
    yellow: { bg: 'bg-amber-50 dark:bg-amber-950/40', text: 'text-amber-700 dark:text-amber-400', dot: 'bg-amber-500', bar: 'bg-amber-500' },
    rose: { bg: 'bg-rose-50 dark:bg-rose-950/40', text: 'text-rose-700 dark:text-rose-400', dot: 'bg-rose-500', bar: 'bg-rose-500' },
    red: { bg: 'bg-rose-50 dark:bg-rose-950/40', text: 'text-rose-700 dark:text-rose-400', dot: 'bg-rose-500', bar: 'bg-rose-500' },
    blue: { bg: 'bg-blue-50 dark:bg-blue-950/40', text: 'text-blue-700 dark:text-blue-400', dot: 'bg-blue-500', bar: 'bg-blue-500' },
    indigo: { bg: 'bg-indigo-50 dark:bg-indigo-950/40', text: 'text-indigo-700 dark:text-indigo-400', dot: 'bg-indigo-500', bar: 'bg-indigo-500' },
    violet: { bg: 'bg-violet-50 dark:bg-violet-950/40', text: 'text-violet-700 dark:text-violet-400', dot: 'bg-violet-500', bar: 'bg-violet-500' },
    purple: { bg: 'bg-purple-50 dark:bg-purple-950/40', text: 'text-purple-700 dark:text-purple-400', dot: 'bg-purple-500', bar: 'bg-purple-500' },
    cyan: { bg: 'bg-cyan-50 dark:bg-cyan-950/40', text: 'text-cyan-700 dark:text-cyan-400', dot: 'bg-cyan-500', bar: 'bg-cyan-500' },
    teal: { bg: 'bg-teal-50 dark:bg-teal-950/40', text: 'text-teal-700 dark:text-teal-400', dot: 'bg-teal-500', bar: 'bg-teal-500' },
    zinc: { bg: 'bg-zinc-100 dark:bg-zinc-800', text: 'text-zinc-700 dark:text-zinc-300', dot: 'bg-zinc-400', bar: 'bg-zinc-400' },
  }
  return map[color ?? 'zinc'] ?? map.zinc
}

function walletColorClass(color?: string) {
  const map: Record<string, string> = {
    blue: 'bg-blue-500',
    emerald: 'bg-emerald-500',
    amber: 'bg-amber-500',
    rose: 'bg-rose-500',
    indigo: 'bg-indigo-500',
    violet: 'bg-violet-500',
    cyan: 'bg-cyan-500',
    zinc: 'bg-zinc-500',
  }
  return map[color ?? 'blue'] ?? 'bg-blue-500'
}

// Chart calculations
const maxDailyVal = computed(() => {
  if (!report.value?.daily_series?.length) return 1
  const vals = report.value.daily_series.map((d) => Math.max(d.income, d.expense))
  return Math.max(...vals, 1)
})

const maxWeekdayVal = computed(() => {
  if (!report.value?.weekday_averages?.length) return 1
  const vals = report.value.weekday_averages.map((w) => w.amount)
  return Math.max(...vals, 1)
})

const maxWeeklyVal = computed(() => {
  if (!report.value?.weekly_expenses?.length) return 1
  const vals = report.value.weekly_expenses.map((w) => w.amount)
  return Math.max(...vals, 1)
})

// Cashflow SVG points
const cashflowPoints = computed(() => {
  if (!report.value?.cashflow_series?.length) return []
  const series = report.value.cashflow_series
  const minVal = report.value.min_cashflow
  const maxVal = report.value.max_cashflow
  const range = maxVal === minVal ? 1 : maxVal - minVal
  const width = 800
  const height = 180
  const pad = 24

  return series.map((pt, idx) => {
    const x = series.length === 1 ? width / 2 : (idx / (series.length - 1)) * (width - pad * 2) + pad
    const norm = (pt.balance - minVal) / range
    const y = height - pad - norm * (height - pad * 2)
    return { x, y, pt }
  })
})

const cashflowPath = computed(() => {
  const pts = cashflowPoints.value
  if (!pts.length) return ''
  return pts.reduce((acc, p, i) => `${acc} ${i === 0 ? 'M' : 'L'} ${p.x.toFixed(1)},${p.y.toFixed(1)}`, '')
})

const cashflowAreaPath = computed(() => {
  const pts = cashflowPoints.value
  if (!pts.length) return ''
  const base = cashflowPath.value
  const lastX = pts[pts.length - 1].x.toFixed(1)
  const firstX = pts[0].x.toFixed(1)
  const bottomY = (180).toFixed(1)
  return `${base} L ${lastX},${bottomY} L ${firstX},${bottomY} Z`
})

// Chart interaction (pointer scrub for mouse/touch + keyboard)
const CF_W = 800
const CF_PAD = 24

const dailyCount = computed(() => report.value?.daily_series?.length ?? 0)
const weekdayCount = computed(() => report.value?.weekday_averages?.length ?? 0)
const weeklyCount = computed(() => report.value?.weekly_expenses?.length ?? 0)
const cashflowCount = computed(() => cashflowPoints.value.length)

const dailyScrub = useChartScrub(
  () => dailyCount.value,
  (e, el) => bandIndexAt(dailyCount.value)(e, el),
)
const weekdayScrub = useChartScrub(
  () => weekdayCount.value,
  (e, el) => bandIndexAt(weekdayCount.value)(e, el),
)
const weeklyScrub = useChartScrub(
  () => weeklyCount.value,
  (e, el) => bandIndexAt(weeklyCount.value)(e, el),
)
const cashflowScrub = useChartScrub(
  () => cashflowCount.value,
  (e, el) => {
    const n = cashflowCount.value
    if (!n) return null
    if (n === 1) return 0
    const svg = el as SVGSVGElement
    const m = svg.getScreenCTM()
    if (!m) return null
    const pt = svg.createSVGPoint()
    pt.x = e.clientX
    pt.y = e.clientY
    const x = pt.matrixTransform(m.inverse()).x
    const idx = Math.round(((x - CF_PAD) / (CF_W - CF_PAD * 2)) * (n - 1))
    return Math.min(n - 1, Math.max(0, idx))
  },
)

// Selections refer to indexes, so drop them whenever new data arrives
watch(report, () => {
  dailyScrub.clear()
  weekdayScrub.clear()
  weeklyScrub.clear()
  cashflowScrub.clear()
})

const dailyActive = computed(() =>
  dailyScrub.active.value === null ? null : report.value?.daily_series?.[dailyScrub.active.value] ?? null,
)
const weekdayActive = computed(() =>
  weekdayScrub.active.value === null ? null : report.value?.weekday_averages?.[weekdayScrub.active.value] ?? null,
)
const weeklyActive = computed(() =>
  weeklyScrub.active.value === null ? null : report.value?.weekly_expenses?.[weeklyScrub.active.value] ?? null,
)
const cashflowActive = computed(() => {
  const i = cashflowScrub.active.value
  if (i === null) return null
  const pt = cashflowPoints.value[i]
  if (!pt) return null
  const prev = i > 0 ? cashflowPoints.value[i - 1].pt.balance : null
  return { ...pt, delta: prev === null ? null : pt.pt.balance - prev }
})

// Thin out x labels on dense bar charts; the selected one is always shown
const dailyLabelStep = computed(() => (dailyCount.value > 12 ? Math.ceil(dailyCount.value / 8) : 1))
const dailyDense = computed(() => dailyCount.value > 20)

function formatTxDate(dateStr: string) {
  try {
    const d = new Date(`${dateStr}T12:00:00`)
    return new Intl.DateTimeFormat('cs-CZ', { day: 'numeric', month: 'short' }).format(d)
  } catch {
    return dateStr
  }
}
</script>

<template>
  <div class="space-y-4 sm:space-y-6">
    <!-- 1. TIME FILTER TABS & PERIOD NAVIGATION -->
    <div class="flex flex-col gap-2.5 sm:flex-row sm:items-center sm:justify-between">
      <!-- Period Selector Tabs: full width equal distribution on mobile -->
      <div class="flex w-full rounded-xl bg-zinc-100 p-1 dark:bg-zinc-800 sm:w-auto" role="group" aria-label="Časové období">
        <button
          v-for="p in periods"
          :key="p.id"
          type="button"
          :aria-pressed="period === p.id"
          class="min-h-11 flex-1 whitespace-nowrap rounded-lg px-2.5 text-center text-xs font-semibold transition sm:flex-initial sm:px-3.5 fine:min-h-8"
          :class="
            period === p.id
              ? 'bg-white text-zinc-900 shadow-sm dark:bg-zinc-900 dark:text-white'
              : 'text-zinc-600 hover:text-zinc-900 dark:text-zinc-400 dark:hover:text-zinc-200'
          "
          @click="period = p.id"
        >
          {{ p.label }}
        </button>
      </div>

      <!-- Navigator: full width with centered title on mobile -->
      <div class="flex w-full items-center justify-between gap-1.5 sm:w-auto sm:justify-end sm:gap-2">
        <button
          :disabled="period === 'all'"
          type="button"
          class="grid size-11 shrink-0 place-items-center rounded-xl border border-zinc-200 text-zinc-600 transition hover:bg-zinc-50 disabled:opacity-40 dark:border-zinc-700 dark:text-zinc-300 dark:hover:bg-zinc-800 fine:size-8"
          aria-label="Předchozí období"
          @click="navigate(-1)"
        >
          <ChevronLeft :size="16" />
        </button>

        <span class="min-w-0 flex-1 truncate px-2 text-center text-xs font-bold text-zinc-900 dark:text-white sm:min-w-44 sm:text-sm">
          {{ report?.period_label || 'Načítám…' }}
        </span>

        <button
          :disabled="period === 'all'"
          type="button"
          class="grid size-11 shrink-0 place-items-center rounded-xl border border-zinc-200 text-zinc-600 transition hover:bg-zinc-50 disabled:opacity-40 dark:border-zinc-700 dark:text-zinc-300 dark:hover:bg-zinc-800 fine:size-8"
          aria-label="Následující období"
          @click="navigate(1)"
        >
          <ChevronRight :size="16" />
        </button>

        <button
          v-if="period !== 'all'"
          type="button"
          class="inline-flex min-h-11 shrink-0 items-center gap-1 rounded-xl border border-zinc-200 px-3 text-xs font-medium text-zinc-600 hover:text-zinc-900 dark:border-zinc-700 dark:text-zinc-400 dark:hover:text-zinc-100 fine:min-h-8"
          title="Zpět na aktuální období"
          @click="resetToCurrent"
        >
          <RotateCcw :size="12" /> Dnes
        </button>
      </div>
    </div>

    <div v-if="error" role="alert" class="rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700 dark:border-rose-900 dark:bg-rose-950/40 dark:text-rose-300">
      {{ error }}
    </div>

    <!-- 2. TOP METRIC CARDS -->
    <div class="grid grid-cols-2 gap-2.5 sm:gap-4 lg:grid-cols-4">
      <!-- PŘÍJMY -->
      <section class="card-surface p-3 sm:p-5">
        <span class="section-badge text-emerald-700 dark:text-emerald-400">PŘÍJMY</span>
        <p class="mt-1 text-lg font-extrabold tracking-tight text-emerald-700 truncate dark:text-emerald-400 sm:mt-2 sm:text-2xl lg:text-3xl">
          {{ preferences.displayMoney(report?.income ?? 0) }}
        </p>
        <p class="mt-1 truncate text-xs text-zinc-500 dark:text-zinc-400">
          <template v-if="report?.prev_income !== null && report?.prev_income !== undefined">
            <span v-if="report.prev_income > 0" :class="report.income >= report.prev_income ? 'text-emerald-700' : 'text-rose-600'">
              {{ report.income >= report.prev_income ? '+' : '' }}{{ Math.round(((report.income - report.prev_income) / report.prev_income) * 100) }} %
            </span>
            <span v-else>Nově v období</span>
            oproti min.
          </template>
          <template v-else>
            Nově v období
          </template>
        </p>
      </section>

      <!-- VÝDAJE -->
      <section class="card-surface p-3 sm:p-5">
        <span class="section-badge text-rose-600 dark:text-rose-400">VÝDAJE</span>
        <p class="mt-1 text-lg font-extrabold tracking-tight text-zinc-900 truncate dark:text-white sm:mt-2 sm:text-2xl lg:text-3xl">
          {{ preferences.displayMoney(report?.expense ?? 0) }}
        </p>
        <p class="mt-1 truncate text-xs text-zinc-500 dark:text-zinc-400">
          <template v-if="report?.prev_expense !== null && report?.prev_expense !== undefined && report.prev_expense > 0">
            <span :class="report.expense <= report.prev_expense ? 'text-emerald-700' : 'text-rose-600'">
              {{ report.expense > report.prev_expense ? '+' : '' }}{{ Math.round(((report.expense - report.prev_expense) / report.prev_expense) * 100) }} %
            </span>
            oproti min.
          </template>
          <template v-else>
            Bez srovnání
          </template>
        </p>
      </section>

      <!-- BILANCE -->
      <section class="card-surface p-3 sm:p-5">
        <span class="section-badge">BILANCE</span>
        <p
          class="mt-1 text-lg font-extrabold tracking-tight truncate sm:mt-2 sm:text-2xl lg:text-3xl"
          :class="(report?.balance ?? 0) >= 0 ? 'text-emerald-700 dark:text-emerald-400' : 'text-rose-600 dark:text-rose-400'"
        >
          {{ (report?.balance ?? 0) > 0 ? '+' : '' }}{{ preferences.displayMoney(report?.balance ?? 0) }}
        </p>
        <p class="mt-1 truncate text-xs text-zinc-500 dark:text-zinc-400">
          <template v-if="(report?.balance ?? 0) >= 0">Přebytek v období</template>
          <template v-else>Schodek v období</template>
        </p>
      </section>

      <!-- PRŮMĚR / DEN -->
      <section class="card-surface p-3 sm:p-5">
        <span class="section-badge">PRŮMĚR / DEN</span>
        <p class="mt-1 text-lg font-extrabold tracking-tight text-zinc-900 truncate dark:text-white sm:mt-2 sm:text-2xl lg:text-3xl">
          {{ preferences.displayMoney(report?.daily_avg ?? 0) }}
        </p>
        <p class="mt-1 truncate text-xs text-zinc-500 dark:text-zinc-400">
          {{ report?.tx_count ?? 0 }} tx · úspora {{ report?.savings_rate ?? 0 }} %
        </p>
      </section>
    </div>

    <!-- 3. PO DNECH (DAILY INCOME & EXPENSE GRAPH) -->
    <section class="card-surface p-4 sm:p-6">
      <div class="flex flex-wrap items-center justify-between gap-2 border-b border-zinc-100 pb-3 dark:border-zinc-800">
        <div>
          <h2 class="text-xs font-semibold uppercase tracking-wider text-zinc-500 dark:text-zinc-400">PO DNECH</h2>
          <p class="mt-0.5 text-xs text-zinc-500 dark:text-zinc-400">Denní srovnání příjmů a výdajů</p>
        </div>
        <div class="flex items-center gap-3 text-xs font-medium sm:gap-4">
          <span class="inline-flex items-center gap-1.5 text-emerald-700 dark:text-emerald-400">
            <span class="size-2 rounded-full bg-emerald-500"></span> Příjmy
          </span>
          <span class="inline-flex items-center gap-1.5 text-rose-600 dark:text-rose-400">
            <span class="size-2 rounded-full bg-rose-500"></span> Výdaje
          </span>
        </div>
      </div>

      <div v-if="report?.daily_series?.length" class="mt-4">
        <ChartReadout
          :active="!!dailyActive"
          :pinned="dailyScrub.pinned.value"
          hint="Najeď myší, nebo klepni a přejeď prstem po grafu"
          @clear="dailyScrub.clear()"
        >
          <template v-if="dailyActive">
            <span class="font-bold">{{ dailyActive.label }} ({{ dailyActive.date }}):</span>
            <span class="font-semibold text-emerald-400 dark:text-emerald-600">+{{ preferences.displayMoney(dailyActive.income) }}</span>
            <span class="font-semibold text-rose-400 dark:text-rose-600">-{{ preferences.displayMoney(dailyActive.expense) }}</span>
          </template>
        </ChartReadout>

        <!-- Fits the width and is scrubbed by finger/mouse; vertical swipes still scroll the page -->
        <div
          class="relative flex h-48 touch-pan-y select-none items-end justify-between rounded-md outline-none focus-visible:ring-2 focus-visible:ring-blue-500 sm:h-52"
          :class="dailyDense ? 'gap-px' : 'gap-1 sm:gap-2'"
          role="group"
          tabindex="0"
          :aria-label="`Denní příjmy a výdaje, ${dailyCount} dní. Šipkami vyber den, Escape zruší výběr.`"
          v-on="dailyScrub.handlers"
        >
          <div
            v-for="(d, i) in report.daily_series"
            :key="d.date"
            class="pointer-events-none relative flex h-full min-w-0 flex-1 flex-col items-center justify-end rounded-md transition-colors"
            :class="dailyScrub.active.value === i ? 'bg-zinc-100 dark:bg-zinc-800' : ''"
          >
            <div class="flex w-full items-end justify-center gap-px px-px" style="height: 85%;">
              <div
                class="w-1/2 max-w-4 rounded-t-sm bg-emerald-500 transition-all"
                :style="{ height: `${Math.max(4, Math.round((d.income / maxDailyVal) * 100))}%` }"
                :class="[d.income === 0 ? 'opacity-10' : 'opacity-90', dailyScrub.active.value === i ? 'brightness-110 !opacity-100' : '']"
              ></div>
              <div
                class="w-1/2 max-w-4 rounded-t-sm bg-rose-500 transition-all"
                :style="{ height: `${Math.max(4, Math.round((d.expense / maxDailyVal) * 100))}%` }"
                :class="[d.expense === 0 ? 'opacity-10' : 'opacity-90', dailyScrub.active.value === i ? 'brightness-110 !opacity-100' : '']"
              ></div>
            </div>
            <span
              class="mt-2 h-3.5 whitespace-nowrap text-[11px] sm:text-xs"
              :class="dailyScrub.active.value === i ? 'font-bold text-zinc-900 dark:text-white' : 'text-zinc-500 dark:text-zinc-400'"
            >
              <template v-if="i % dailyLabelStep === 0 || dailyScrub.active.value === i">{{ d.label }}</template>
            </span>
          </div>
        </div>
      </div>
      <div v-else class="py-10 text-center text-xs text-zinc-500 sm:py-12 dark:text-zinc-400">
        Žádné denní záznamy v tomto období.
      </div>
    </section>

    <!-- 4. CASHFLOW · VÝVOJ ZŮSTATKU (INTERACTIVE AREA / LINE CHART) -->
    <section class="card-surface p-4 sm:p-6">
      <div class="flex flex-wrap items-center justify-between gap-2 border-b border-zinc-100 pb-3 dark:border-zinc-800">
        <div>
          <h2 class="text-xs font-semibold uppercase tracking-wider text-zinc-500 dark:text-zinc-400">CASHFLOW · VÝVOJ ZŮSTATKU</h2>
          <p class="mt-0.5 text-xs text-zinc-500 dark:text-zinc-400">Trajektorie celkového stavu financí v období</p>
        </div>
        <div class="text-right">
          <span class="text-xs font-extrabold text-blue-600 dark:text-blue-400 sm:text-sm">
            {{ preferences.displayMoney(report?.closing_balance ?? 0) }}
          </span>
          <span class="ml-1 text-xs text-zinc-500 sm:text-xs dark:text-zinc-400">na konci období</span>
        </div>
      </div>

      <div v-if="report?.cashflow_series?.length" class="mt-5">
        <ChartReadout
          :active="!!cashflowActive"
          :pinned="cashflowScrub.pinned.value"
          hint="Najeď myší, nebo klepni a přejeď prstem po grafu"
          @clear="cashflowScrub.clear()"
        >
          <template v-if="cashflowActive">
            <span class="font-bold">{{ cashflowActive.pt.label }} ({{ cashflowActive.pt.date }}):</span>
            <span class="font-semibold">{{ preferences.displayMoney(cashflowActive.pt.balance) }}</span>
            <span
              v-if="cashflowActive.delta !== null && cashflowActive.delta !== 0"
              class="font-semibold"
              :class="cashflowActive.delta > 0 ? 'text-emerald-400 dark:text-emerald-600' : 'text-rose-400 dark:text-rose-600'"
            >
              {{ cashflowActive.delta > 0 ? '+' : '' }}{{ preferences.displayMoney(cashflowActive.delta) }}
            </span>
          </template>
        </ChartReadout>

        <div class="relative w-full overflow-hidden">
          <svg
            viewBox="0 0 800 180"
            class="h-32 w-full touch-pan-y select-none overflow-visible rounded-md outline-none focus-visible:ring-2 focus-visible:ring-blue-500 sm:h-44"
            role="group"
            tabindex="0"
            :aria-label="`Vývoj zůstatku, ${cashflowCount} bodů. Šipkami vyber bod, Escape zruší výběr.`"
            v-on="cashflowScrub.handlers"
          >
            <defs>
              <linearGradient id="cfGradient" x1="0" y1="0" x2="0" y2="1">
                <stop offset="0%" stop-color="#3b82f6" stop-opacity="0.25" />
                <stop offset="100%" stop-color="#3b82f6" stop-opacity="0.0" />
              </linearGradient>
            </defs>

            <!-- Whole plot area is the hit target, not just the dots -->
            <rect x="0" y="0" width="800" height="180" fill="transparent" />

            <line x1="24" y1="24" x2="776" y2="24" stroke="currentColor" class="pointer-events-none text-zinc-100 dark:text-zinc-800" stroke-dasharray="3 3" />
            <line x1="24" y1="90" x2="776" y2="90" stroke="currentColor" class="pointer-events-none text-zinc-100 dark:text-zinc-800" stroke-dasharray="3 3" />
            <line x1="24" y1="156" x2="776" y2="156" stroke="currentColor" class="pointer-events-none text-zinc-100 dark:text-zinc-800" stroke-dasharray="3 3" />

            <path :d="cashflowAreaPath" fill="url(#cfGradient)" class="pointer-events-none" />
            <path
              :d="cashflowPath"
              fill="none"
              stroke="#3b82f6"
              stroke-width="2.5"
              stroke-linecap="round"
              stroke-linejoin="round"
              class="pointer-events-none"
            />

            <!-- Resting dots only while sparse; dense series would turn into a bead chain -->
            <template v-if="cashflowCount <= 31">
              <circle
                v-for="(p, i) in cashflowPoints"
                :key="p.pt.date || i"
                :cx="p.x"
                :cy="p.y"
                r="4"
                class="pointer-events-none fill-white stroke-blue-600 stroke-2 dark:fill-zinc-900"
              />
            </template>

            <g v-if="cashflowActive" class="pointer-events-none">
              <line :x1="cashflowActive.x" y1="16" :x2="cashflowActive.x" y2="164" stroke="#3b82f6" stroke-width="1.5" stroke-dasharray="3 3" class="opacity-60" />
              <circle :cx="cashflowActive.x" :cy="cashflowActive.y" r="11" class="fill-blue-500/20 dark:fill-blue-400/25" />
              <circle :cx="cashflowActive.x" :cy="cashflowActive.y" r="6" class="fill-blue-600 stroke-white stroke-2 dark:stroke-zinc-900" />
            </g>
          </svg>
        </div>

        <div class="mt-2 flex items-center justify-between gap-1 text-xs text-zinc-500 dark:text-zinc-400">
          <span class="shrink-0">min {{ preferences.displayMoney(report?.min_cashflow ?? 0) }}</span>
          <span class="shrink-0">max {{ preferences.displayMoney(report?.max_cashflow ?? 0) }}</span>
        </div>
      </div>
      <div v-else class="py-10 text-center text-xs text-zinc-500 sm:py-12 dark:text-zinc-400">
        Žádná data cashflow pro zvolené období.
      </div>
    </section>

    <!-- 5. VÝDAJE PODLE KATEGORIÍ & PŘÍJMY PODLE ZDROJE (2 COLUMNS) -->
    <div class="grid gap-4 sm:gap-6 lg:grid-cols-2">
      <!-- VÝDAJE PODLE KATEGORIÍ -->
      <section class="card-surface p-4 sm:p-6">
        <div class="flex items-center justify-between border-b border-zinc-100 pb-3 dark:border-zinc-800">
          <div>
            <h2 class="text-xs font-semibold uppercase tracking-wider text-zinc-500 dark:text-zinc-400">VÝDAJE PODLE KATEGORIÍ</h2>
            <p class="mt-0.5 text-xs text-zinc-500 dark:text-zinc-400">Kam peníze odcházejí</p>
          </div>
          <span class="text-xs font-bold text-zinc-900 dark:text-white sm:text-sm">
            {{ preferences.displayMoney(report?.expense ?? 0) }}
          </span>
        </div>

        <div v-if="report?.expense_categories?.length" class="mt-4 space-y-4 sm:mt-5">
          <!-- Segmented Bar Preview -->
          <div class="flex h-3 w-full overflow-hidden rounded-full bg-zinc-100 dark:bg-zinc-800">
            <div
              v-for="c in report.expense_categories"
              :key="c.category"
              :style="{ width: `${c.percentage}%` }"
              :class="getCategoryColor(c.color).bar"
              :title="`${c.category}: ${c.percentage}%`"
            />
          </div>

          <!-- Category List -->
          <div class="divide-y divide-zinc-100 dark:divide-zinc-800">
            <div
              v-for="c in report.expense_categories"
              :key="c.category"
              class="flex items-center justify-between py-2.5 text-xs gap-2"
            >
              <div class="flex min-w-0 flex-1 items-center gap-2 pr-2">
                <span class="size-2 shrink-0 rounded-full" :class="getCategoryColor(c.color).dot" />
                <span class="truncate font-medium text-zinc-800 dark:text-zinc-200">{{ c.category }}</span>
              </div>
              <div class="flex shrink-0 items-center gap-2 sm:gap-3">
                <span class="font-semibold text-zinc-500 dark:text-zinc-400">{{ c.percentage }} %</span>
                <span class="font-semibold text-zinc-900 whitespace-nowrap dark:text-white">
                  {{ preferences.displayMoney(c.amount) }}
                </span>
              </div>
            </div>
          </div>
        </div>
        <div v-else class="py-8 text-center text-xs text-zinc-500 sm:py-10 dark:text-zinc-400">
          Žádné výdaje v tomto období.
        </div>
      </section>

      <!-- PŘÍJMY PODLE ZDROJE -->
      <section class="card-surface p-4 sm:p-6">
        <div class="flex items-center justify-between border-b border-zinc-100 pb-3 dark:border-zinc-800">
          <div>
            <h2 class="text-xs font-semibold uppercase tracking-wider text-emerald-700 dark:text-emerald-400">PŘÍJMY PODLE ZDROJE</h2>
            <p class="mt-0.5 text-xs text-zinc-500 dark:text-zinc-400">Zdroje tvých financí</p>
          </div>
          <span class="text-xs font-bold text-emerald-700 dark:text-emerald-400 sm:text-sm">
            {{ preferences.displayMoney(report?.income ?? 0) }}
          </span>
        </div>

        <div v-if="report?.income_sources?.length" class="mt-4 space-y-4 sm:mt-5">
          <!-- Segmented Bar Preview -->
          <div class="flex h-3 w-full overflow-hidden rounded-full bg-zinc-100 dark:bg-zinc-800">
            <div
              v-for="c in report.income_sources"
              :key="c.category"
              :style="{ width: `${c.percentage}%` }"
              :class="getCategoryColor(c.color).bar"
              :title="`${c.category}: ${c.percentage}%`"
            />
          </div>

          <!-- Sources List -->
          <div class="divide-y divide-zinc-100 dark:divide-zinc-800">
            <div
              v-for="c in report.income_sources"
              :key="c.category"
              class="flex items-center justify-between py-2.5 text-xs gap-2"
            >
              <div class="flex min-w-0 flex-1 items-center gap-2 pr-2">
                <span class="size-2 shrink-0 rounded-full" :class="getCategoryColor(c.color).dot" />
                <span class="truncate font-medium text-zinc-800 dark:text-zinc-200">{{ c.category }}</span>
              </div>
              <div class="flex shrink-0 items-center gap-2 sm:gap-3">
                <span class="font-semibold text-zinc-500 dark:text-zinc-400">{{ c.percentage }} %</span>
                <span class="font-semibold text-emerald-700 whitespace-nowrap dark:text-emerald-400">
                  +{{ preferences.displayMoney(c.amount) }}
                </span>
              </div>
            </div>
          </div>
        </div>
        <div v-else class="py-8 text-center text-xs text-zinc-500 sm:py-10 dark:text-zinc-400">
          Žádné příjmy v tomto období.
        </div>
      </section>
    </div>

    <!-- 6. PENĚŽENKY · AKTUÁLNÍ ZŮSTATEK & ZPŮSOB PLATBY (2 COLUMNS) -->
    <div class="grid gap-4 sm:gap-6 lg:grid-cols-2">
      <!-- PENĚŽENKY · AKTUÁLNÍ ZŮSTATEK -->
      <section class="card-surface p-4 sm:p-6">
        <div class="flex items-center justify-between border-b border-zinc-100 pb-3 dark:border-zinc-800">
          <div>
            <h2 class="text-xs font-semibold uppercase tracking-wider text-zinc-500 dark:text-zinc-400">PENĚŽENKY · AKTUÁLNÍ ZŮSTATEK</h2>
            <p class="mt-0.5 text-xs text-zinc-500 dark:text-zinc-400">Stav peněženek a pohyb za vybrané období</p>
          </div>
          <span class="text-xs font-bold text-zinc-900 dark:text-white sm:text-sm">
            {{ preferences.displayMoney(report?.current_total_balance ?? 0) }}
          </span>
        </div>

        <div v-if="report?.wallets?.length" class="mt-3 divide-y divide-zinc-100 dark:divide-zinc-800 sm:mt-4">
          <div
            v-for="w in report.wallets"
            :key="w.id"
            class="flex items-center justify-between py-3 text-xs gap-2"
          >
            <div class="flex min-w-0 flex-1 items-center gap-2.5 pr-2">
              <span class="size-2.5 shrink-0 rounded-full" :class="walletColorClass(w.color)" />
              <span class="truncate font-medium text-zinc-800 dark:text-zinc-200">{{ w.name }}</span>
            </div>
            <div class="flex shrink-0 items-center gap-2 sm:gap-3">
              <span
                class="rounded-md px-1.5 py-0.5 text-xs font-semibold whitespace-nowrap"
                :class="
                  w.movement > 0
                    ? 'bg-emerald-50 text-emerald-700 dark:bg-emerald-950/40 dark:text-emerald-400'
                    : w.movement < 0
                    ? 'bg-rose-50 text-rose-600 dark:bg-rose-950/40 dark:text-rose-400'
                    : 'bg-zinc-100 text-zinc-700 dark:bg-zinc-800 dark:text-zinc-300'
                "
              >
                {{ w.movement > 0 ? '+' : '' }}{{ preferences.displayMoney(w.movement) }}
              </span>
              <span class="min-w-16 text-right font-bold text-zinc-900 whitespace-nowrap dark:text-white">
                {{ preferences.displayMoney(w.current_balance) }}
              </span>
            </div>
          </div>
        </div>

        <p class="mt-3 border-t border-zinc-100 pt-2 text-xs text-zinc-500 dark:border-zinc-800 dark:text-zinc-400">
          Barevné číslo = pohyb ve zvoleném období
        </p>
      </section>

      <!-- ZPŮSOB PLATBY -->
      <section class="card-surface p-4 sm:p-6">
        <div class="flex items-center justify-between border-b border-zinc-100 pb-3 dark:border-zinc-800">
          <div>
            <h2 class="text-xs font-semibold uppercase tracking-wider text-zinc-500 dark:text-zinc-400">ZPŮSOB PLATBY</h2>
            <p class="mt-0.5 text-xs text-zinc-500 dark:text-zinc-400">Kde jsi nejčastěji platil/a</p>
          </div>
          <CreditCard :size="16" class="text-zinc-500 dark:text-zinc-400" />
        </div>

        <div v-if="report?.payment_methods?.length" class="mt-4 space-y-4 sm:mt-5">
          <div v-for="pm in report.payment_methods" :key="pm.name" class="space-y-1.5">
            <div class="flex items-center justify-between text-xs gap-2">
              <span class="truncate font-medium text-zinc-700 dark:text-zinc-300">{{ pm.name }}</span>
              <span class="shrink-0 text-zinc-500 whitespace-nowrap dark:text-zinc-400">
                {{ preferences.displayMoney(pm.amount) }}
                <span class="text-zinc-500 dark:text-zinc-400">· {{ pm.percentage }} %</span>
              </span>
            </div>
            <div class="h-2 w-full overflow-hidden rounded-full bg-zinc-100 dark:bg-zinc-800">
              <div
                class="h-full rounded-full bg-blue-600 dark:bg-blue-500"
                :style="{ width: `${pm.percentage}%` }"
              />
            </div>
          </div>
        </div>
        <div v-else class="py-8 text-center text-xs text-zinc-500 sm:py-10 dark:text-zinc-400">
          V tomto období nebyly zaznamenány žádné platby.
        </div>
      </section>
    </div>

    <!-- 7. PRŮMĚRNÁ ÚTRATA PODLE DNE V TÝDNU & TÝDENNÍ VÝDAJE (2 COLUMNS) -->
    <div class="grid gap-4 sm:gap-6 lg:grid-cols-2">
      <!-- PRŮMĚRNÁ ÚTRATA PODLE DNE V TÝDNU -->
      <section class="card-surface p-4 sm:p-6">
        <div class="flex items-center justify-between border-b border-zinc-100 pb-3 dark:border-zinc-800">
          <div>
            <h2 class="text-xs font-semibold uppercase tracking-wider text-zinc-500 dark:text-zinc-400">PRŮMĚRNÁ ÚTRATA PODLE DNE V TÝDNU</h2>
            <p class="mt-0.5 text-xs text-zinc-500 dark:text-zinc-400">Které dny utrácíš nejvíce</p>
          </div>
        </div>

        <div class="mt-4">
          <ChartReadout
            :active="!!weekdayActive"
            :pinned="weekdayScrub.pinned.value"
            hint="Klepni na den pro detail"
            @clear="weekdayScrub.clear()"
          >
            <template v-if="weekdayActive">
              <span class="font-bold">{{ weekdayActive.day }}:</span>
              <span class="font-semibold">{{ preferences.displayMoney(weekdayActive.amount) }}</span>
              <span class="opacity-70">průměrně</span>
            </template>
          </ChartReadout>
          <div
            class="flex h-36 touch-pan-y select-none items-end justify-between gap-1 rounded-md border-b border-zinc-100 px-1 pb-2 outline-none focus-visible:ring-2 focus-visible:ring-blue-500 sm:h-40 sm:gap-2 sm:px-2 dark:border-zinc-800"
            role="group"
            tabindex="0"
            aria-label="Průměrná útrata podle dne v týdnu. Šipkami vyber den, Escape zruší výběr."
            v-on="weekdayScrub.handlers"
          >
            <div
              v-for="(w, i) in report?.weekday_averages"
              :key="w.day"
              class="pointer-events-none flex h-full flex-1 flex-col items-center justify-end rounded-md transition-colors"
              :class="weekdayScrub.active.value === i ? 'bg-zinc-100 dark:bg-zinc-800' : ''"
            >
              <div
                class="w-full max-w-6 rounded-t-lg transition-all sm:max-w-7"
                :style="{ height: `${Math.max(6, Math.round((w.amount / maxWeekdayVal) * 80))}%` }"
                :class="
                  weekdayScrub.active.value === i || (weekdayScrub.active.value === null && w.amount === maxWeekdayVal && w.amount > 0)
                    ? 'bg-blue-600 shadow-sm shadow-blue-500/25 dark:bg-blue-500'
                    : 'bg-blue-100 dark:bg-blue-950/60'
                "
              />
              <span class="mt-2 text-xs font-medium" :class="weekdayScrub.active.value === i ? 'font-bold text-zinc-900 dark:text-white' : 'text-zinc-600 dark:text-zinc-300'">{{ w.day }}</span>
            </div>
          </div>
        </div>
      </section>

      <!-- TÝDENNÍ VÝDAJE · VYBRANÉ OBDOBÍ -->
      <section class="card-surface p-4 sm:p-6">
        <div class="flex items-center justify-between border-b border-zinc-100 pb-3 dark:border-zinc-800">
          <div>
            <h2 class="text-xs font-semibold uppercase tracking-wider text-zinc-500 dark:text-zinc-400">TÝDENNÍ VÝDAJE · VYBRANÉ OBDOBÍ</h2>
            <p class="mt-0.5 text-xs text-zinc-500 dark:text-zinc-400">Srovnání týdenních útrat</p>
          </div>
        </div>

        <div v-if="report?.weekly_expenses?.length" class="mt-4">
          <ChartReadout
            :active="!!weeklyActive"
            :pinned="weeklyScrub.pinned.value"
            hint="Klepni na týden pro detail"
            @clear="weeklyScrub.clear()"
          >
            <template v-if="weeklyActive">
              <span class="font-bold">{{ weeklyActive.week }}:</span>
              <span class="font-semibold">{{ preferences.displayMoney(weeklyActive.amount) }}</span>
            </template>
          </ChartReadout>
          <div
            class="flex h-36 touch-pan-y select-none items-end justify-around gap-2 rounded-md border-b border-zinc-100 pb-2 outline-none focus-visible:ring-2 focus-visible:ring-blue-500 sm:h-40 sm:gap-3 dark:border-zinc-800"
            role="group"
            tabindex="0"
            aria-label="Týdenní výdaje. Šipkami vyber týden, Escape zruší výběr."
            v-on="weeklyScrub.handlers"
          >
            <div
              v-for="(wk, i) in report.weekly_expenses"
              :key="wk.week"
              class="pointer-events-none flex h-full min-w-0 flex-1 flex-col items-center justify-end rounded-md transition-colors"
              :class="weeklyScrub.active.value === i ? 'bg-zinc-100 dark:bg-zinc-800' : ''"
            >
              <div
                class="w-full max-w-8 rounded-t-lg bg-indigo-500 transition-all dark:bg-indigo-600 sm:max-w-10"
                :class="weeklyScrub.active.value === i ? 'brightness-110' : weeklyScrub.active.value !== null ? 'opacity-60' : ''"
                :style="{ height: `${Math.max(6, Math.round((wk.amount / maxWeeklyVal) * 80))}%` }"
              />
              <span class="mt-2 w-full truncate text-center text-[11px] font-medium text-zinc-500 dark:text-zinc-400 sm:text-xs" :class="weeklyScrub.active.value === i ? '!font-bold !text-zinc-900 dark:!text-white' : ''">
                {{ wk.week }}
              </span>
            </div>
          </div>
        </div>
        <div v-else class="py-10 text-center text-xs text-zinc-500 sm:py-12 dark:text-zinc-400">
          Pro toto období zatím nejsou žádné výdaje.
        </div>
      </section>
    </div>

    <!-- 8. NEJVĚTŠÍ VÝDAJE (TOP EXPENSES IN PERIOD) -->
    <section class="card-surface p-4 sm:p-6">
      <div class="flex items-center justify-between border-b border-zinc-100 pb-3 dark:border-zinc-800">
        <div>
          <h2 class="text-xs font-semibold uppercase tracking-wider text-zinc-500 dark:text-zinc-400">NEJVĚTŠÍ VÝDAJE</h2>
          <p class="mt-0.5 text-xs text-zinc-500 dark:text-zinc-400">Položky s největším dopadem na rozpočet</p>
        </div>
      </div>

      <div v-if="report?.top_expenses?.length" class="mt-3 divide-y divide-zinc-100 dark:divide-zinc-800 sm:mt-4">
        <div
          v-for="item in report.top_expenses"
          :key="item.id"
          class="flex items-center justify-between py-3 text-xs gap-3"
        >
          <div class="flex min-w-0 flex-1 items-center gap-2.5">
            <span class="size-2 shrink-0 rounded-full" :class="getCategoryColor(item.color).dot" />
            <div class="min-w-0 flex-1">
              <p class="truncate font-medium text-zinc-900 dark:text-white">{{ item.note }}</p>
              <p class="truncate text-xs text-zinc-500 dark:text-zinc-400">
                {{ formatTxDate(item.date) }} · {{ item.category }} · {{ item.payment_method }}
              </p>
            </div>
          </div>
          <span class="shrink-0 font-bold text-rose-600 whitespace-nowrap dark:text-rose-400">
            -{{ preferences.displayMoney(item.amount) }}
          </span>
        </div>
      </div>
      <div v-else class="py-8 text-center text-xs text-zinc-500 sm:py-10 dark:text-zinc-400">
        Nic tu není.
      </div>
    </section>

    <!-- EXPORT ACTIONS FOOTER (Full width buttons on phones) -->
    <div class="flex flex-col gap-2 pt-2 sm:flex-row sm:items-center sm:justify-end">
      <button
        type="button"
        class="inline-flex min-h-11 items-center justify-center gap-1.5 rounded-xl border border-zinc-200 bg-white px-3 text-xs font-semibold text-zinc-700 shadow-sm transition hover:bg-zinc-50 dark:border-zinc-800 dark:bg-zinc-900 dark:text-zinc-300 dark:hover:bg-zinc-800"
        @click="exportData('csv')"
      >
        <Download :size="13" /> Exportovat CSV
      </button>
      <button
        type="button"
        class="inline-flex min-h-11 items-center justify-center gap-1.5 rounded-xl border border-zinc-200 bg-white px-3 text-xs font-semibold text-zinc-700 shadow-sm transition hover:bg-zinc-50 dark:border-zinc-800 dark:bg-zinc-900 dark:text-zinc-300 dark:hover:bg-zinc-800"
        @click="exportData('json')"
      >
        <Download :size="13" /> Exportovat JSON
      </button>
    </div>
  </div>
</template>

<style scoped>
.card-surface {
  @apply rounded-2xl border border-zinc-200 bg-white shadow-soft dark:border-zinc-800 dark:bg-zinc-900;
}
.section-badge {
  @apply text-[11px] font-semibold uppercase tracking-wider text-zinc-500 dark:text-zinc-400;
}
</style>
