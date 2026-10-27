<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { RouterLink, RouterView, useRoute, useRouter } from 'vue-router'
import { ArrowLeftRight, ChartNoAxesCombined, CircleHelp, Home, LogOut, Moon, Plus, Settings2, Sun, UserRound, WalletCards } from 'lucide-vue-next'
import CampuselloLogo from '../components/CampuselloLogo.vue'
import TransactionModal from '../components/TransactionModal.vue'
import NoticeBanner from '../components/NoticeBanner.vue'
import { usePreferencesStore } from '../stores/preferences'
import { useProfileStore } from '../stores/profile'
import { useAuthStore } from '../stores/auth'
import { useNotificationsStore } from '../stores/notifications'
import { budgetApi } from '../services/api'
import { getRandomStudentTip, type StudentTip } from '../constants/studentTips'

const route = useRoute()
const router = useRouter()
const preferences = usePreferencesStore()
const profile = useProfileStore()
const auth = useAuthStore()
const notifications = useNotificationsStore()
const modalOpen = ref(false)
const studentTip = ref<StudentTip>(getRandomStudentTip())

function nextStudentTip() {
  studentTip.value = getRandomStudentTip(studentTip.value.id)
}
async function signOut() {
  await auth.logout()
  router.replace('/prihlaseni')
}
const title = computed(() => String(route.meta.title || 'Dashboard'))
const nav = [
  { label: 'Dashboard', mobileLabel: 'Domů', path: '/', icon: Home },
  { label: 'Transakce', mobileLabel: 'Platby', path: '/transakce', icon: ArrowLeftRight },
  { label: 'Rozpočty', path: '/rozpocty', icon: WalletCards },
  { label: 'Přehledy', path: '/prehledy', icon: ChartNoAxesCombined },
  { label: 'Nastavení', path: '/nastaveni', icon: Settings2 },
]
onMounted(async () => {
  void profile.load()
  try {
    await notifications.init()
    if (notifications.isSubscribed) {
      await budgetApi.checkRecurringBillsPush().catch(() => {})
    }
  } catch {
    // Non-blocking notification init
  }
})
</script>

<template>
  <div class="min-h-screen bg-[#fafafa] text-zinc-900 transition-colors dark:bg-zinc-950 dark:text-zinc-100">
    <aside class="fixed inset-y-0 left-0 z-20 hidden w-[244px] flex-col border-r border-zinc-200/80 bg-white px-4 py-5 dark:border-zinc-800 dark:bg-zinc-950 md:flex">
      <RouterLink to="/" class="mb-10 flex items-center gap-3 px-2">
        <CampuselloLogo :size="38" show-text subtitle="Finance pod kontrolou" />
      </RouterLink>
      <p class="mb-3 px-3 text-[10px] font-semibold uppercase tracking-[0.16em] text-zinc-400">Menu</p>
      <nav class="space-y-1">
        <RouterLink v-for="item in nav" :key="item.path" :to="item.path" class="nav-link" active-class="nav-active" :exact-active-class="item.path === '/' ? 'nav-active' : ''">
          <component :is="item.icon" :size="17" :stroke-width="1.8" /><span>{{ item.label }}</span>
        </RouterLink>
      </nav>
      <div class="mt-auto">
        <!-- Studentský tip (náhodný při každém načtení + kliknutím další) -->
        <div
          class="group relative mb-4 cursor-pointer rounded-2xl border border-blue-100/90 bg-blue-50/70 p-3.5 transition-all hover:border-blue-200 hover:bg-blue-50/90 hover:shadow-xs dark:border-blue-950/60 dark:bg-blue-950/30 dark:hover:border-blue-900 dark:hover:bg-blue-950/50"
          title="Klepnutím zobrazíš další tip"
          @click="nextStudentTip"
        >
          <div class="mb-2 flex items-center justify-between text-xs font-semibold text-blue-900 dark:text-blue-300">
            <span class="flex items-center gap-1.5">
              <CircleHelp :size="15" class="text-blue-600 dark:text-blue-400" />
              <span>Studentský tip</span>
            </span>
            <span
              v-if="studentTip.tag"
              class="rounded-md bg-blue-100/80 px-1.5 py-0.5 text-[9px] font-semibold text-blue-700 transition group-hover:bg-blue-200/90 dark:bg-blue-900/40 dark:text-blue-300"
            >
              {{ studentTip.tag }}
            </span>
          </div>
          <p class="text-[11px] leading-relaxed text-blue-950/80 dark:text-blue-200/90">
            {{ studentTip.text }}
          </p>
          <div class="mt-2 flex items-center justify-end text-[10px] font-medium text-blue-600/70 dark:text-blue-400/70 transition-opacity">
            <span class="group-hover:underline">Další tip ↻</span>
          </div>
        </div>
        <button class="nav-link w-full" @click="preferences.darkMode = !preferences.darkMode">
          <component :is="preferences.darkMode ? Sun : Moon" :size="17" /><span>{{ preferences.darkMode ? 'Světlý režim' : 'Tmavý režim' }}</span>
        </button>
        <div class="mt-4 flex items-center gap-3 border-t border-zinc-100 px-2 pt-4 dark:border-zinc-800">
          <RouterLink to="/profil" class="flex min-w-0 flex-1 items-center gap-3 rounded-xl p-1 text-left transition hover:bg-zinc-100 dark:hover:bg-zinc-900">
            <div class="grid size-9 shrink-0 place-items-center overflow-hidden rounded-full bg-zinc-100 text-xs font-semibold text-zinc-600 dark:bg-zinc-800 dark:text-zinc-300"><img v-if="profile.avatarUrl" :src="profile.avatarUrl" alt="" class="size-full object-cover" /><span v-else>{{ profile.profile?.name.slice(0, 1).toUpperCase() || 'S' }}</span></div>
            <div class="min-w-0"><p class="truncate text-xs font-medium">{{ profile.profile?.name || 'Student' }}</p><p class="truncate text-[11px] text-zinc-400">{{ profile.profile?.university || 'Osobní rozpočet' }}</p></div>
          </RouterLink>
          <button aria-label="Odhlásit se" title="Odhlásit se" class="ml-auto rounded-lg p-2 text-zinc-400 hover:bg-zinc-100 hover:text-zinc-900 dark:hover:bg-zinc-800 dark:hover:text-white" @click="signOut"><LogOut :size="16" /></button>
        </div>
      </div>
    </aside>

    <div class="md:pl-[244px]">
      <header class="relative z-10 md:sticky md:top-0 border-b pt-[calc(env(safe-area-inset-top)+0.75rem)] md:pt-[env(safe-area-inset-top)] border-zinc-200/70 bg-[#fafafa] px-3.5 dark:border-zinc-800 dark:bg-zinc-950 sm:px-6 md:bg-[#fafafa]/85 md:backdrop-blur-xl md:dark:bg-zinc-950/85 md:px-10">
        <div class="mx-auto flex h-14 max-w-[1160px] items-center justify-between sm:h-[68px]">
          <RouterLink to="/" class="sm:hidden" aria-label="Campusello"><CampuselloLogo :size="30" show-text /></RouterLink>
          <div class="hidden sm:block"><p class="text-[11px] text-zinc-400">Osobní finance <span class="px-1">/</span> <span class="text-zinc-600 dark:text-zinc-300">{{ title }}</span></p><h1 class="mt-0.5 text-[15px] font-semibold tracking-tight">{{ title }}</h1></div>
          <div class="flex items-center gap-2">
            <!-- Quick Currency Switcher (CZK / EUR) -->
            <button
              type="button"
              @click="preferences.toggleCurrency()"
              :title="preferences.currency === 'EUR' ? `Měna EUR (kurz ČNB: ${preferences.euroRate.toFixed(2)} Kč / €)` : 'Přepnout na EUR (kurz ČNB)'"
              class="flex items-center gap-1 rounded-xl border border-zinc-200 bg-white/90 px-3 py-2 text-xs font-semibold shadow-xs transition hover:border-blue-200 hover:bg-blue-50/50 hover:text-blue-600 dark:border-zinc-800 dark:bg-zinc-900/90 dark:hover:border-blue-900 dark:hover:bg-blue-950/40 dark:hover:text-blue-300"
            >
              <span :class="preferences.currency === 'CZK' ? 'font-bold text-blue-600 dark:text-blue-400' : 'font-normal text-zinc-400'">Kč</span>
              <span class="text-zinc-300 dark:text-zinc-700">/</span>
              <span :class="preferences.currency === 'EUR' ? 'font-bold text-blue-600 dark:text-blue-400' : 'font-normal text-zinc-400'">€</span>
            </button>

            <button aria-label="Přepnout vzhled" class="grid size-10 place-items-center rounded-xl text-zinc-500 hover:bg-zinc-100 dark:hover:bg-zinc-800 md:hidden" @click="preferences.darkMode = !preferences.darkMode"><component :is="preferences.darkMode ? Sun : Moon" :size="17" /></button>
            <button class="hidden items-center gap-2 rounded-xl bg-blue-600 px-3.5 py-2.5 text-xs font-semibold text-white shadow-sm shadow-blue-500/25 transition hover:bg-blue-700 active:scale-95 sm:flex" @click="modalOpen = true"><Plus :size="15" /> Přidat transakci</button>
          </div>
        </div>
      </header>

      <main class="mx-auto max-w-[1160px] px-3.5 pb-[calc(6.5rem+env(safe-area-inset-bottom))] pt-4 sm:px-6 sm:pt-5 md:px-10 md:pb-10 md:pt-9">
        <RouterView v-slot="{ Component }"><component :is="Component" @add-transaction="modalOpen = true" /></RouterView>
      </main>
    </div>

    <nav class="fixed inset-x-0 bottom-0 z-30 border-t border-zinc-200/90 bg-white/95 pb-[env(safe-area-inset-bottom)] backdrop-blur-xl dark:border-zinc-800 dark:bg-zinc-950/95 md:hidden" aria-label="Hlavní navigace">
      <div class="mx-auto grid h-16 max-w-md grid-cols-[repeat(3,1fr)_auto_repeat(3,1fr)] items-stretch">
        <RouterLink v-for="item in nav.slice(0, 3)" :key="item.path" :to="item.path" class="mobile-nav" active-class="mobile-active" :exact-active-class="item.path === '/' ? 'mobile-active' : ''"><component :is="item.icon" :size="21" :stroke-width="1.8" /><span>{{ item.mobileLabel || item.label }}</span></RouterLink>
        <div class="grid w-14 place-items-center"><button aria-label="Přidat transakci" class="grid size-12 place-items-center rounded-2xl bg-blue-600 text-white shadow-md shadow-blue-600/30 transition active:scale-95" @click="modalOpen = true"><Plus :size="22" :stroke-width="2.2" /></button></div>
        <RouterLink v-for="item in nav.slice(3, 5)" :key="item.path" :to="item.path" class="mobile-nav" active-class="mobile-active"><component :is="item.icon" :size="21" :stroke-width="1.8" /><span>{{ item.label }}</span></RouterLink>
        <RouterLink to="/profil" class="mobile-nav" active-class="mobile-active"><component :is="UserRound" :size="21" :stroke-width="1.8" /><span>Profil</span></RouterLink>
      </div>
    </nav>
    <TransactionModal :open="modalOpen" @close="modalOpen = false" />
    <NoticeBanner />
  </div>
</template>

<style scoped>
.nav-link { @apply flex items-center gap-3 rounded-xl px-3 py-2.5 text-[13px] font-medium text-zinc-500 transition hover:bg-blue-50 hover:text-blue-600 dark:text-zinc-400 dark:hover:bg-blue-950/40 dark:hover:text-blue-300; }
.nav-active { @apply bg-blue-50 text-blue-600 font-semibold dark:bg-blue-950/60 dark:text-blue-400; }
.mobile-nav { @apply flex min-w-0 flex-col items-center justify-center gap-1 whitespace-nowrap text-[10px] font-medium leading-none text-zinc-400 transition active:text-blue-600; }
.mobile-active { @apply text-blue-600 font-semibold dark:text-blue-400; }
</style>

