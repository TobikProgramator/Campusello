<script setup lang="ts">
import { computed, onMounted } from 'vue'
import {
  AlertTriangle,
  Bell,
  BellOff,
  BellRing,
  CalendarClock,
  Download,
  Moon,
  RefreshCw,
  Send,
  Smartphone,
  Sun,
  UserRound,
} from 'lucide-vue-next'
import { usePreferencesStore } from '../stores/preferences'
import { useNotificationsStore } from '../stores/notifications'
import { budgetApi } from '../services/api'
import { notifyError } from '../services/notices'
import BaseSelect from '../components/BaseSelect.vue'

const preferences = usePreferencesStore()
const notifications = useNotificationsStore()

const quietEnabled = computed(() => Boolean(notifications.quietStart && notifications.quietEnd))

function toggleQuietHours() {
  if (quietEnabled.value) void notifications.updateQuietHours('', '')
  else void notifications.updateQuietHours('22:00', '07:00')
}

function setQuietTime(which: 'start' | 'end', value: string) {
  if (!value) return
  if (which === 'start') void notifications.updateQuietHours(value, notifications.quietEnd)
  else void notifications.updateQuietHours(notifications.quietStart, value)
}

onMounted(() => {
  void notifications.init()
})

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
  } catch {
    notifyError('Export se nepodařilo stáhnout.', 'Zkontroluj připojení a zkus to znovu.')
  }
}
</script>

<template>
  <div class="max-w-3xl space-y-6">
    <p class="text-sm text-zinc-500 dark:text-zinc-400">Uprav si zobrazení a stáhni kopii svých dat.</p>
    <RouterLink to="/profil" class="flex items-center gap-4 rounded-2xl border border-zinc-200 bg-white p-5 shadow-soft transition hover:border-blue-200 dark:border-zinc-800 dark:bg-zinc-900 dark:hover:border-blue-900">
      <span class="grid size-10 shrink-0 place-items-center rounded-xl bg-blue-50 text-blue-600 dark:bg-blue-950/40 dark:text-blue-400"><UserRound :size="18" /></span>
      <span class="min-w-0 flex-1"><span class="block text-[13px] font-semibold">Můj studentský profil</span><span class="mt-1 block text-xs text-zinc-500 dark:text-zinc-400">Upravit jméno, e-mail, univerzitu a profilovou fotografii.</span></span>
      <span class="text-xs font-semibold text-blue-600 dark:text-blue-400">Upravit →</span>
    </RouterLink>
    <section class="divide-y divide-zinc-100 rounded-2xl border border-zinc-200 bg-white shadow-soft dark:divide-zinc-800 dark:border-zinc-800 dark:bg-zinc-900">
      <div class="flex flex-wrap items-center gap-4 p-5 sm:flex-nowrap sm:p-6">
        <span class="grid size-10 shrink-0 place-items-center rounded-xl bg-blue-50 text-blue-600 dark:bg-blue-950/40 dark:text-blue-400"><component :is="preferences.darkMode ? Moon : Sun" :size="18" /></span>
        <div class="min-w-0 flex-1"><h2 class="text-[13px] font-semibold">Vzhled aplikace</h2><p class="mt-1 text-xs text-zinc-500 dark:text-zinc-400">Vyber světlý nebo tmavý režim.</p></div>
        <div class="flex rounded-xl bg-zinc-100 p-1 dark:bg-zinc-800" role="group" aria-label="Vzhled aplikace">
          <button v-for="option in [{ dark: false, label: 'Světlý' }, { dark: true, label: 'Tmavý' }]" :key="option.label" type="button" :aria-pressed="preferences.darkMode === option.dark" class="min-h-11 rounded-lg px-3.5 text-xs font-semibold transition fine:min-h-8" :class="preferences.darkMode === option.dark ? 'bg-white text-zinc-900 shadow-sm dark:bg-zinc-900 dark:text-white' : 'text-zinc-600 hover:text-zinc-900 dark:text-zinc-400 dark:hover:text-zinc-200'" @click="preferences.darkMode = option.dark">{{ option.label }}</button>
        </div>
      </div>

      <div class="flex flex-wrap items-center gap-4 p-5 sm:p-6">
        <span class="grid size-10 shrink-0 place-items-center rounded-xl bg-emerald-50 text-emerald-700 dark:bg-emerald-950/50 dark:text-emerald-400">€</span>
        <div class="min-w-0 flex-1">
          <h2 class="text-[13px] font-semibold">Zobrazení měny</h2>
          <p class="mt-1 text-xs text-zinc-500 dark:text-zinc-400">Všechny částky jsou uložené v Kč. Přepnutím na EUR se zobrazí v eurech podle aktuálního kurzu ČNB.</p>
        </div>
        <BaseSelect v-model="preferences.currency" aria-label="Měna" size="sm" class="!w-56 max-w-full" :options="[{ value: 'CZK', label: 'CZK · Česká koruna' }, { value: 'EUR', label: 'EUR · Euro' }]" />
      </div>

      <!-- Kurzovní lístek ČNB pro EUR -->
      <div class="p-5 sm:p-6 space-y-3">
        <div class="flex flex-wrap items-center justify-between gap-4">
          <div class="flex items-center gap-4">
            <span class="grid size-10 shrink-0 place-items-center rounded-xl bg-blue-50 text-blue-600 dark:bg-blue-950/40 dark:text-blue-400">↔</span>
            <div class="min-w-0">
              <div class="flex items-center gap-2">
                <h2 class="text-[13px] font-semibold text-zinc-900 dark:text-zinc-100">Kurzovní lístek EUR / CZK</h2>
                <span class="inline-flex items-center rounded-md bg-emerald-50 px-2 py-0.5 text-xs font-semibold text-emerald-700 dark:bg-emerald-950/50 dark:text-emerald-400">
                  {{ preferences.euroRateSource }}
                </span>
              </div>
              <p class="mt-0.5 text-xs text-zinc-500 dark:text-zinc-400">Oficiální denní kurz České národní banky pro přesný přepočet.</p>
            </div>
          </div>

          <button
            type="button"
            class="inline-flex items-center gap-1.5 rounded-xl border border-zinc-200 bg-white px-3.5 text-xs font-medium text-zinc-700 transition hover:border-blue-200 hover:bg-blue-50 hover:text-blue-600 disabled:opacity-50 dark:border-zinc-700 dark:bg-zinc-800 dark:text-zinc-200 dark:hover:border-blue-900 dark:hover:bg-blue-950/40 dark:hover:text-blue-300 min-h-11 fine:min-h-9"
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
              <p class="text-[11px] uppercase tracking-wider font-semibold text-zinc-500 dark:text-zinc-400">Oficiální kurz</p>
              <p class="mt-0.5 text-lg font-bold text-zinc-900 dark:text-white">
                1 EUR = {{ preferences.euroRate.toFixed(3) }} Kč
              </p>
            </div>
            <div class="text-right text-xs text-zinc-500 dark:text-zinc-400 space-y-0.5">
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
                class="min-h-11 w-24 rounded-lg border border-zinc-200 bg-white px-2.5 text-xs text-zinc-900 outline-none focus:border-blue-500 dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-100"
              />
              <span class="text-zinc-500 dark:text-zinc-400">Kč / €</span>
            </label>
            <button
              type="button"
              class="inline-flex min-h-11 items-center text-xs font-medium text-blue-700 transition hover:underline dark:text-blue-400 fine:min-h-8"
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

      <!-- Web Push Notifikace (PWA) -->
      <div class="p-5 sm:p-6 space-y-4">
        <div class="flex flex-wrap items-center justify-between gap-4">
          <div class="flex items-center gap-4">
            <span class="grid size-10 shrink-0 place-items-center rounded-xl bg-blue-50 text-blue-600 dark:bg-blue-950/40 dark:text-blue-400">
              <component :is="notifications.isSubscribed ? BellRing : Bell" :size="18" />
            </span>
            <div class="min-w-0">
              <div class="flex items-center gap-2">
                <h2 class="text-[13px] font-semibold text-zinc-900 dark:text-zinc-100">Oznámení a Web Push (PWA)</h2>
                <span
                  v-if="!notifications.isSupported"
                  class="inline-flex items-center rounded-md bg-amber-50 px-2 py-0.5 text-xs font-semibold text-amber-700 dark:bg-amber-950/50 dark:text-amber-400"
                >
                  Nepodporováno
                </span>
                <span
                  v-else-if="notifications.permission === 'denied'"
                  class="inline-flex items-center rounded-md bg-rose-50 px-2 py-0.5 text-xs font-semibold text-rose-700 dark:bg-rose-950/50 dark:text-rose-400"
                >
                  Blokováno v prohlížeči
                </span>
                <span
                  v-else-if="notifications.isSubscribed"
                  class="inline-flex items-center gap-1.5 rounded-md bg-emerald-50 px-2 py-0.5 text-xs font-semibold text-emerald-700 dark:bg-emerald-950/50 dark:text-emerald-400"
                >
                  <span class="size-1.5 rounded-full bg-emerald-500 animate-pulse"></span>
                  Aktivní
                </span>
                <span
                  v-else
                  class="inline-flex items-center rounded-md bg-zinc-100 px-2 py-0.5 text-xs font-semibold text-zinc-600 dark:bg-zinc-800 dark:text-zinc-400"
                >
                  Vypnuto
                </span>
              </div>
              <p class="mt-0.5 text-xs text-zinc-500 dark:text-zinc-400">
                Upozornění do mobilu i na počítač přímo z PWA aplikace, i když je zavřená.
              </p>
            </div>
          </div>

          <!-- Hlavní tlačítko aktivace / deaktivace -->
          <div v-if="notifications.isSupported && notifications.permission !== 'denied'">
            <button
              v-if="!notifications.isSubscribed"
              type="button"
              class="inline-flex items-center gap-2 rounded-xl bg-blue-600 px-3.5 text-xs font-semibold text-white shadow-sm shadow-blue-500/25 transition hover:bg-blue-700 disabled:opacity-50 min-h-11 fine:min-h-9"
              :disabled="notifications.isLoading"
              @click="notifications.enableNotifications()"
            >
              <RefreshCw v-if="notifications.isLoading" :size="14" class="animate-spin" />
              <Bell v-else :size="14" />
              <span>{{ notifications.isLoading ? 'Aktivuji...' : 'Povolit oznámení' }}</span>
            </button>
            <button
              v-else
              type="button"
              class="inline-flex items-center gap-1.5 rounded-xl border border-zinc-200 px-3 text-xs font-medium text-zinc-600 transition hover:border-rose-200 hover:bg-rose-50 hover:text-rose-600 dark:border-zinc-700 dark:text-zinc-300 dark:hover:border-rose-900/60 dark:hover:bg-rose-950/40 dark:hover:text-rose-400 min-h-11 fine:min-h-9"
              :disabled="notifications.isLoading"
              @click="notifications.disableNotifications()"
            >
              <BellOff :size="13" />
              <span>Vypnout odběr</span>
            </button>
          </div>
        </div>

        <!-- Upozornění, pokud prohlížeč Web Push nepodporuje -->
        <div
          v-if="!notifications.isSupported"
          class="flex items-start gap-3 rounded-xl border border-amber-200/80 bg-amber-50/70 p-3.5 text-xs text-amber-900 dark:border-amber-900/50 dark:bg-amber-950/30 dark:text-amber-300"
        >
          <Smartphone :size="17" class="mt-0.5 shrink-0 text-amber-700 dark:text-amber-400" />
          <p>
            Tento prohlížeč nepodporuje standard Web Push notifikací. Pokud používáš iOS (iPhone), nainstaluj Campusello na plochu přes <strong>Sdílet → Přidat na plochu</strong> (vyžaduje iOS 16.4+).
          </p>
        </div>

        <!-- Upozornění na zablokovaná oznámení -->
        <div
          v-else-if="notifications.permission === 'denied'"
          class="flex items-start gap-3 rounded-xl border border-rose-200/80 bg-rose-50/70 p-3.5 text-xs text-rose-900 dark:border-rose-900/50 dark:bg-rose-950/30 dark:text-rose-300"
        >
          <AlertTriangle :size="17" class="mt-0.5 shrink-0 text-rose-600 dark:text-rose-400" />
          <p>
            Oznámení pro tuto stránku jsou v prohlížeči blokována. Klikni na ikonu zámečku nebo nastavení webu v adresním řádku prohlížeče a přepni <strong>Oznámení</strong> na <strong>Povolit</strong>.
          </p>
        </div>

        <!-- Detailní nastavení spouštěčů (když jsou notifikace aktivní) -->
        <div
          v-if="notifications.isSubscribed"
          class="space-y-3 rounded-xl border border-zinc-200/80 bg-zinc-50/90 p-4 dark:border-zinc-800 dark:bg-zinc-800/50"
        >
          <p class="text-[11px] uppercase tracking-wider font-semibold text-zinc-500 dark:text-zinc-400">
            Předvolby upozornění · jen toto zařízení
          </p>

          <!-- 1. Limit výdajů -->
          <div class="flex items-start justify-between gap-4 py-2 border-b border-zinc-200/60 dark:border-zinc-700/60">
            <div class="flex items-start gap-3">
              <span class="mt-0.5 grid size-7 shrink-0 place-items-center rounded-lg bg-amber-100 text-amber-700 dark:bg-amber-950/60 dark:text-amber-400">
                <AlertTriangle :size="15" />
              </span>
              <div>
                <h3 class="text-xs font-semibold text-zinc-900 dark:text-zinc-100">
                  Překročení denního limitu
                </h3>
                <p class="mt-0.5 text-xs text-zinc-500 dark:text-zinc-400">
                  Okamžité upozornění, jakmile nová platba překročí tvůj doporučený denní studentský limit.
                </p>
              </div>
            </div>
            <button
              type="button"
              role="switch"
              :aria-checked="notifications.notifyDailyLimit"
              class="relative inline-flex h-5 w-9 shrink-0 cursor-pointer rounded-full border-2 border-transparent transition-colors duration-200 ease-in-out after:absolute after:-inset-3 after:content-['']"
              :class="notifications.notifyDailyLimit ? 'bg-blue-600' : 'bg-zinc-300 dark:bg-zinc-700'"
              @click="notifications.updateSetting('notifyDailyLimit', !notifications.notifyDailyLimit)"
            >
              <span
                class="pointer-events-none inline-block size-4 transform rounded-full bg-white shadow-sm ring-0 transition duration-200 ease-in-out"
                :class="notifications.notifyDailyLimit ? 'translate-x-4' : 'translate-x-0'"
              />
            </button>
          </div>

          <!-- 2. Fixní výdaje (2 dny předem) -->
          <div class="flex items-start justify-between gap-4 py-2 border-b border-zinc-200/60 dark:border-zinc-700/60">
            <div class="flex items-start gap-3">
              <span class="mt-0.5 grid size-7 shrink-0 place-items-center rounded-lg bg-blue-100 text-blue-700 dark:bg-blue-950/60 dark:text-blue-400">
                <CalendarClock :size="15" />
              </span>
              <div>
                <h3 class="text-xs font-semibold text-zinc-900 dark:text-zinc-100">
                  Blížící se fixní výdaje (2 dny předem)
                </h3>
                <p class="mt-0.5 text-xs text-zinc-500 dark:text-zinc-400">
                  Upozornění na pravidelné platby (kolej, nájem, lítačka, předplatné), které mají splatnost za 1–2 dny.
                </p>
              </div>
            </div>
            <button
              type="button"
              role="switch"
              :aria-checked="notifications.notifyRecurringBills"
              class="relative inline-flex h-5 w-9 shrink-0 cursor-pointer rounded-full border-2 border-transparent transition-colors duration-200 ease-in-out after:absolute after:-inset-3 after:content-['']"
              :class="notifications.notifyRecurringBills ? 'bg-blue-600' : 'bg-zinc-300 dark:bg-zinc-700'"
              @click="notifications.updateSetting('notifyRecurringBills', !notifications.notifyRecurringBills)"
            >
              <span
                class="pointer-events-none inline-block size-4 transform rounded-full bg-white shadow-sm ring-0 transition duration-200 ease-in-out"
                :class="notifications.notifyRecurringBills ? 'translate-x-4' : 'translate-x-0'"
              />
            </button>
          </div>

          <!-- 3. Tichý režim (jen toto zařízení) -->
          <div class="py-2 border-b border-zinc-200/60 dark:border-zinc-700/60">
            <div class="flex items-start justify-between gap-4">
              <div class="flex items-start gap-3">
                <span class="mt-0.5 grid size-7 shrink-0 place-items-center rounded-lg bg-indigo-100 text-indigo-700 dark:bg-indigo-950/60 dark:text-indigo-400">
                  <Moon :size="15" />
                </span>
                <div>
                  <h3 class="text-xs font-semibold text-zinc-900 dark:text-zinc-100">
                    Tichý režim
                  </h3>
                  <p class="mt-0.5 text-xs text-zinc-500 dark:text-zinc-400">
                    V tomto čase toto zařízení oznámení nedostane.
                  </p>
                </div>
              </div>
              <button
                type="button"
                role="switch"
                :aria-checked="quietEnabled"
                class="relative inline-flex h-5 w-9 shrink-0 cursor-pointer rounded-full border-2 border-transparent transition-colors duration-200 ease-in-out after:absolute after:-inset-3 after:content-['']"
                :class="quietEnabled ? 'bg-blue-600' : 'bg-zinc-300 dark:bg-zinc-700'"
                @click="toggleQuietHours"
              >
                <span
                  class="pointer-events-none inline-block size-4 transform rounded-full bg-white shadow-sm ring-0 transition duration-200 ease-in-out"
                  :class="quietEnabled ? 'translate-x-4' : 'translate-x-0'"
                />
              </button>
            </div>
            <div v-if="quietEnabled" class="mt-3 flex items-center gap-2 pl-10 text-xs text-zinc-600 dark:text-zinc-300">
              <label class="flex items-center gap-1.5">
                <span>Od</span>
                <input
                  type="time"
                  class="rounded-lg border border-zinc-200 bg-white px-2 py-1 dark:border-zinc-700 dark:bg-zinc-900"
                  :value="notifications.quietStart"
                  @change="setQuietTime('start', ($event.target as HTMLInputElement).value)"
                />
              </label>
              <label class="flex items-center gap-1.5">
                <span>do</span>
                <input
                  type="time"
                  class="rounded-lg border border-zinc-200 bg-white px-2 py-1 dark:border-zinc-700 dark:bg-zinc-900"
                  :value="notifications.quietEnd"
                  @change="setQuietTime('end', ($event.target as HTMLInputElement).value)"
                />
              </label>
            </div>
          </div>

          <!-- Spodní lišta s testovacími tlačítky -->
          <div class="space-y-2 pt-2">
            <span class="block text-xs text-zinc-500 dark:text-zinc-400">
              Ověř funkčnost jednotlivých oznámení v systému:
            </span>
            <div class="flex flex-wrap items-center gap-2">
              <button
                type="button"
                class="inline-flex items-center gap-1.5 rounded-xl border border-zinc-200 bg-white px-2.5 text-xs font-medium text-zinc-700 shadow-xs transition hover:border-amber-200 hover:bg-amber-50 hover:text-amber-800 disabled:opacity-50 dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-200 dark:hover:border-amber-900 dark:hover:bg-amber-950/40 dark:hover:text-amber-300 min-h-11 fine:min-h-9"
                :disabled="notifications.isTesting"
                @click="notifications.testNotification('limit')"
              >
                <AlertTriangle :size="13" class="text-amber-500" />
                <span>Test překročení limitu</span>
              </button>

              <button
                type="button"
                class="inline-flex items-center gap-1.5 rounded-xl border border-zinc-200 bg-white px-2.5 text-xs font-medium text-zinc-700 shadow-xs transition hover:border-blue-200 hover:bg-blue-50 hover:text-blue-600 disabled:opacity-50 dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-200 dark:hover:border-blue-900 dark:hover:bg-blue-950/40 dark:hover:text-blue-300 min-h-11 fine:min-h-9"
                :disabled="notifications.isTesting"
                @click="notifications.testNotification('bill')"
              >
                <CalendarClock :size="13" class="text-blue-500" />
                <span>Test blížící se platby</span>
              </button>

              <button
                type="button"
                class="inline-flex items-center gap-1.5 rounded-xl border border-zinc-200 bg-white px-2.5 text-xs font-medium text-zinc-700 shadow-xs transition hover:border-zinc-300 hover:bg-zinc-100 disabled:opacity-50 dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-200 dark:hover:bg-zinc-800 min-h-11 fine:min-h-9"
                :disabled="notifications.isTesting"
                @click="notifications.testNotification('general')"
              >
                <RefreshCw v-if="notifications.isTesting" :size="13" class="animate-spin" />
                <Send v-else :size="13" />
                <span>Obecný test</span>
              </button>
            </div>
          </div>
        </div>

        <!-- Zprávy o stavu a chybách -->
        <p
          v-if="notifications.statusMessage"
          class="rounded-xl border border-emerald-200/80 bg-emerald-50/80 p-3 text-xs font-medium text-emerald-800 dark:border-emerald-900/50 dark:bg-emerald-950/40 dark:text-emerald-300"
        >
          ✓ {{ notifications.statusMessage }}
        </p>
        <p
          v-if="notifications.errorMessage"
          class="rounded-xl border border-rose-200/80 bg-rose-50/80 p-3 text-xs font-medium text-rose-800 dark:border-rose-900/50 dark:bg-rose-950/40 dark:text-rose-300"
        >
          ⚠ {{ notifications.errorMessage }}
        </p>
      </div>

      <div class="flex items-center gap-4 p-5 sm:p-6">
        <span class="grid size-10 shrink-0 place-items-center rounded-xl bg-blue-50 text-blue-600 dark:bg-blue-950/40 dark:text-blue-400"><Download :size="18" /></span>
        <div class="min-w-0 flex-1"><h2 class="text-[13px] font-semibold">Exportovat data</h2><p class="mt-1 text-xs text-zinc-500 dark:text-zinc-400">Stáhni si transakce ve formátu podle svého výběru.</p></div>
        <div class="flex gap-2"><button class="rounded-xl border border-zinc-200 px-3 text-xs font-medium transition hover:border-blue-200 hover:bg-blue-50 hover:text-blue-600 dark:border-zinc-700 dark:hover:border-blue-900 dark:hover:bg-blue-950/40 dark:hover:text-blue-300 min-h-11 fine:min-h-9" @click="downloadExport('csv')">CSV</button><button class="rounded-xl border border-zinc-200 px-3 text-xs font-medium transition hover:border-blue-200 hover:bg-blue-50 hover:text-blue-600 dark:border-zinc-700 dark:hover:border-blue-900 dark:hover:bg-blue-950/40 dark:hover:text-blue-300 min-h-11 fine:min-h-9" @click="downloadExport('json')">JSON</button></div>
      </div>
    </section>
    <p class="px-1 text-xs leading-relaxed text-zinc-500 dark:text-zinc-400">Campusello je studentský nástroj pro osobní přehled. Kurzovní lístek pro přepočet do EUR je automaticky stahován z České národní banky (ČNB).</p>
  </div>
</template>

