<script setup lang="ts">
import { ref } from 'vue'
import { Download, Moon, RefreshCw, Sun, UserRound } from 'lucide-vue-next'
import { usePreferencesStore } from '../stores/preferences'
import { budgetApi } from '../services/api'

const preferences = usePreferencesStore()
const exportMessage = ref('')

function formatLastUpdated(isoStr: string | null) {
  if (!isoStr) return 'Zatím neaktualizováno'
  try {
    const d = new Date(isoStr)
    return new Intl.DateTimeFormat('cs-CZ', {
      day: 'numeric',
      month: 'numeric',
      hour: '2-digit',
      minute: '2-digit',
    }).format(d)
  } catch {
    return isoStr
  }
}

async function downloadExport(format: 'csv' | 'json') {
  try {
    await budgetApi.downloadExport(format)
    exportMessage.value = ''
  } catch {
    exportMessage.value = 'Export se nepodařilo stáhnout.'
  }
}
</script>

<template>
  <div class="max-w-3xl space-y-6">
    <p class="text-sm text-zinc-500">Uprav si zobrazení a stáhni kopii svých dat.</p>
    <RouterLink to="/profil" class="flex items-center gap-4 rounded-2xl border border-zinc-200 bg-white p-5 shadow-soft transition hover:border-blue-200 dark:border-zinc-800 dark:bg-zinc-900 dark:hover:border-blue-900">
      <span class="grid size-10 shrink-0 place-items-center rounded-xl bg-blue-50 text-blue-600 dark:bg-blue-950/40 dark:text-blue-400"><UserRound :size="18" /></span>
      <span class="min-w-0 flex-1"><span class="block text-[13px] font-semibold">Můj studentský profil</span><span class="mt-1 block text-xs text-zinc-400">Upravit jméno, e-mail, univerzitu a profilovou fotografii.</span></span>
      <span class="text-xs font-semibold text-blue-600 dark:text-blue-400">Upravit →</span>
    </RouterLink>
    <section class="divide-y divide-zinc-100 rounded-2xl border border-zinc-200 bg-white shadow-soft dark:divide-zinc-800 dark:border-zinc-800 dark:bg-zinc-900">
      <div class="flex flex-wrap items-center gap-4 p-5 sm:flex-nowrap sm:p-6">
        <span class="grid size-10 shrink-0 place-items-center rounded-xl bg-blue-50 text-blue-600 dark:bg-blue-950/40 dark:text-blue-400"><component :is="preferences.darkMode ? Moon : Sun" :size="18" /></span>
        <div class="min-w-0 flex-1"><h2 class="text-[13px] font-semibold">Vzhled aplikace</h2><p class="mt-1 text-xs text-zinc-400">Vyber světlý nebo tmavý režim.</p></div>
        <button class="rounded-xl border border-zinc-200 px-3.5 py-2 text-xs font-medium transition hover:border-blue-200 hover:bg-blue-50 hover:text-blue-600 dark:border-zinc-700 dark:hover:border-blue-900 dark:hover:bg-blue-950/40 dark:hover:text-blue-300" @click="preferences.darkMode = !preferences.darkMode">{{ preferences.darkMode ? 'Tmavý' : 'Světlý' }}</button>
      </div>

      <div class="flex flex-wrap items-center gap-4 p-5 sm:p-6">
        <span class="grid size-10 shrink-0 place-items-center rounded-xl bg-emerald-50 text-emerald-600 dark:bg-emerald-950/50 dark:text-emerald-400">€</span>
        <div class="min-w-0 flex-1">
          <h2 class="text-[13px] font-semibold">Zobrazení měny</h2>
          <p class="mt-1 text-xs text-zinc-400">Všechny částky jsou uložené v Kč. Přepnutím na EUR se zobrazí v eurech podle aktuálního kurzu ČNB.</p>
        </div>
        <select v-model="preferences.currency" aria-label="Měna" class="rounded-xl border border-zinc-200 bg-white px-3 py-2 text-xs outline-none focus:border-blue-500 dark:border-zinc-700 dark:bg-zinc-950">
          <option value="CZK">CZK · Česká koruna</option>
          <option value="EUR">EUR · Euro</option>
        </select>
      </div>

      <!-- Kurzovní lístek ČNB pro EUR -->
      <div class="p-5 sm:p-6 space-y-3">
        <div class="flex flex-wrap items-center justify-between gap-4">
          <div class="flex items-center gap-4">
            <span class="grid size-10 shrink-0 place-items-center rounded-xl bg-blue-50 text-blue-600 dark:bg-blue-950/40 dark:text-blue-400">↔</span>
            <div class="min-w-0">
              <div class="flex items-center gap-2">
                <h2 class="text-[13px] font-semibold text-zinc-900 dark:text-zinc-100">Kurzovní lístek EUR / CZK</h2>
                <span class="inline-flex items-center rounded-md bg-emerald-50 px-2 py-0.5 text-[10px] font-semibold text-emerald-700 dark:bg-emerald-950/50 dark:text-emerald-400">
                  {{ preferences.euroRateSource }}
                </span>
              </div>
              <p class="mt-0.5 text-xs text-zinc-500 dark:text-zinc-400">Oficiální denní kurz České národní banky pro přesný přepočet.</p>
            </div>
          </div>

          <button
            type="button"
            class="inline-flex items-center gap-1.5 rounded-xl border border-zinc-200 bg-white px-3.5 py-2 text-xs font-medium text-zinc-700 transition hover:border-blue-200 hover:bg-blue-50 hover:text-blue-600 disabled:opacity-50 dark:border-zinc-700 dark:bg-zinc-800 dark:text-zinc-200 dark:hover:border-blue-900 dark:hover:bg-blue-950/40 dark:hover:text-blue-300"
            :disabled="preferences.isFetchingEuroRate"
            @click="preferences.fetchEuroRate(true)"
          >
            <RefreshCw :size="14" :class="{ 'animate-spin': preferences.isFetchingEuroRate }" />
            <span>{{ preferences.isFetchingEuroRate ? 'Aktualizuji...' : 'Aktualizovat kurz z ČNB' }}</span>
          </button>
        </div>

        <!-- Detailní karta kurzu -->
        <div class="rounded-xl border border-zinc-200/80 bg-zinc-50/90 p-4 dark:border-zinc-800 dark:bg-zinc-800/50">
          <div class="flex flex-wrap items-center justify-between gap-3">
            <div>
              <p class="text-[11px] uppercase tracking-wider font-semibold text-zinc-400 dark:text-zinc-400">Oficiální kurz</p>
              <p class="mt-0.5 text-lg font-bold text-zinc-900 dark:text-white">
                1 EUR = {{ preferences.euroRate.toFixed(3) }} Kč
              </p>
            </div>
            <div class="text-right text-[11px] text-zinc-500 dark:text-zinc-400 space-y-0.5">
              <p v-if="preferences.euroRateValidFor">
                Platnost kurzu: <span class="font-medium text-zinc-800 dark:text-zinc-200">{{ preferences.euroRateValidFor }}</span>
              </p>
              <p>
                Poslední stažení: <span class="font-medium text-zinc-800 dark:text-zinc-200">{{ formatLastUpdated(preferences.euroRateFetchedAt) }}</span>
              </p>
            </div>
          </div>

          <!-- Manuální úprava kurzu (volitelná) -->
          <div class="mt-3.5 flex flex-wrap items-center justify-between gap-2 border-t border-zinc-200/70 pt-3 dark:border-zinc-700/60">
            <label class="flex items-center gap-2 text-xs font-medium text-zinc-700 dark:text-zinc-300">
              <span>Vlastní kurz:</span>
              <input
                v-model.number="preferences.euroRate"
                aria-label="Kurz EUR/CZK"
                type="number"
                min="1"
                step="0.001"
                class="w-24 rounded-lg border border-zinc-200 bg-white px-2.5 py-1 text-xs text-zinc-900 outline-none focus:border-blue-500 dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-100"
              />
              <span class="text-zinc-500 dark:text-zinc-400">Kč / €</span>
            </label>
            <button
              type="button"
              class="text-xs font-medium text-blue-600 transition hover:underline dark:text-blue-400"
              @click="preferences.fetchEuroRate(true)"
            >
              Použít oficiální kurz ČNB
            </button>
          </div>

          <p v-if="preferences.euroRateError" class="mt-2 text-xs text-rose-600 dark:text-rose-400">
            {{ preferences.euroRateError }}
          </p>
        </div>
      </div>

      <div class="flex items-center gap-4 p-5 sm:p-6">
        <span class="grid size-10 shrink-0 place-items-center rounded-xl bg-blue-50 text-blue-600 dark:bg-blue-950/40 dark:text-blue-400"><Download :size="18" /></span>
        <div class="min-w-0 flex-1"><h2 class="text-[13px] font-semibold">Exportovat data</h2><p class="mt-1 text-xs text-zinc-400">Stáhni si transakce ve formátu podle svého výběru.</p></div>
        <div class="flex gap-2"><button class="rounded-xl border border-zinc-200 px-3 py-2 text-xs font-medium transition hover:border-blue-200 hover:bg-blue-50 hover:text-blue-600 dark:border-zinc-700 dark:hover:border-blue-900 dark:hover:bg-blue-950/40 dark:hover:text-blue-300" @click="downloadExport('csv')">CSV</button><button class="rounded-xl border border-zinc-200 px-3 py-2 text-xs font-medium transition hover:border-blue-200 hover:bg-blue-50 hover:text-blue-600 dark:border-zinc-700 dark:hover:border-blue-900 dark:hover:bg-blue-950/40 dark:hover:text-blue-300" @click="downloadExport('json')">JSON</button></div>
        <p v-if="exportMessage" role="alert" class="basis-full text-xs text-rose-600">{{ exportMessage }}</p>
      </div>
    </section>
    <p class="px-1 text-[11px] leading-relaxed text-zinc-400">CampusLedger je studentský nástroj pro osobní přehled. Kurzovní lístek pro přepočet do EUR je automaticky stahován z České národní banky (ČNB).</p>
  </div>
</template>

