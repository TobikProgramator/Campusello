<script setup lang="ts">
import { ref } from 'vue'
import { Download, Moon, Sun, UserRound } from 'lucide-vue-next'
import { usePreferencesStore } from '../stores/preferences'
import { budgetApi } from '../services/api'

const preferences = usePreferencesStore()
const exportMessage = ref('')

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
        <div class="min-w-0 flex-1"><h2 class="text-[13px] font-semibold">Zobrazení měny</h2><p class="mt-1 text-xs text-zinc-400">Částky jsou uložené v Kč. Kurz slouží pouze pro přepočet zobrazení.</p></div>
        <select v-model="preferences.currency" aria-label="Měna" class="rounded-xl border border-zinc-200 bg-white px-3 py-2 text-xs outline-none focus:border-blue-500 dark:border-zinc-700 dark:bg-zinc-950"><option value="CZK">CZK · Koruna</option><option value="EUR">EUR · Euro</option></select>
      </div>
      <div v-if="preferences.currency === 'EUR'" class="flex flex-wrap items-center gap-4 p-5 sm:p-6">
        <span class="grid size-10 shrink-0 place-items-center rounded-xl bg-zinc-100 text-zinc-500 dark:bg-zinc-800">↔</span>
        <div class="min-w-0 flex-1"><h2 class="text-[13px] font-semibold">Kurz EUR / CZK</h2><p class="mt-1 text-xs text-zinc-400">Kolik korun odpovídá jednomu euru.</p></div>
        <label class="flex items-center gap-2 text-xs text-zinc-500"><input v-model.number="preferences.euroRate" aria-label="Kurz EUR/CZK" type="number" min="1" step=".1" class="w-24 rounded-xl border border-zinc-200 bg-white px-3 py-2 text-xs outline-none focus:border-blue-500 dark:border-zinc-700 dark:bg-zinc-950" /> Kč / €</label>
      </div>
      <div class="flex items-center gap-4 p-5 sm:p-6">
        <span class="grid size-10 shrink-0 place-items-center rounded-xl bg-blue-50 text-blue-600 dark:bg-blue-950/40 dark:text-blue-400"><Download :size="18" /></span>
        <div class="min-w-0 flex-1"><h2 class="text-[13px] font-semibold">Exportovat data</h2><p class="mt-1 text-xs text-zinc-400">Stáhni si transakce ve formátu podle svého výběru.</p></div>
        <div class="flex gap-2"><button class="rounded-xl border border-zinc-200 px-3 py-2 text-xs font-medium transition hover:border-blue-200 hover:bg-blue-50 hover:text-blue-600 dark:border-zinc-700 dark:hover:border-blue-900 dark:hover:bg-blue-950/40 dark:hover:text-blue-300" @click="downloadExport('csv')">CSV</button><button class="rounded-xl border border-zinc-200 px-3 py-2 text-xs font-medium transition hover:border-blue-200 hover:bg-blue-50 hover:text-blue-600 dark:border-zinc-700 dark:hover:border-blue-900 dark:hover:bg-blue-950/40 dark:hover:text-blue-300" @click="downloadExport('json')">JSON</button></div>
        <p v-if="exportMessage" role="alert" class="basis-full text-xs text-rose-600">{{ exportMessage }}</p>
      </div>
    </section>
    <p class="px-1 text-[11px] leading-relaxed text-zinc-400">CampusLedger je studentský nástroj pro osobní přehled. Směnný kurz se ukládá jen v tomto prohlížeči a neurčuje aktuální kurzovní lístek.</p>
  </div>
</template>
