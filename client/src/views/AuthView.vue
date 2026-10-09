<script setup lang="ts">
import { computed, nextTick, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { KeyRound, ShieldCheck, WalletCards } from 'lucide-vue-next'
import { useAuthStore } from '../stores/auth'
import { usePreferencesStore } from '../stores/preferences'

const auth = useAuthStore()
const preferences = usePreferencesStore()
const route = useRoute()
const router = useRouter()

const googleButtonRef = ref<HTMLDivElement | null>(null)
const error = ref('')
const scriptLoaded = ref(false)
const manualClientId = ref(localStorage.getItem('campusledger.custom_google_client_id') || '')

const clientId = computed(() => {
  const envId = (import.meta.env.VITE_GOOGLE_CLIENT_ID || '').trim()
  return envId || manualClientId.value.trim()
})

function saveManualClientId() {
  if (manualClientId.value.trim()) {
    localStorage.setItem('campusledger.custom_google_client_id', manualClientId.value.trim())
    error.value = ''
    renderGoogleButton()
  }
}

async function handleCredentialResponse(response: { credential: string }) {
  error.value = ''
  try {
    await auth.loginWithGoogle(response.credential)
    const next = typeof route.query.next === 'string' && route.query.next.startsWith('/')
      ? route.query.next
      : '/'
    await router.replace(next)
  } catch {
    error.value = auth.error || 'Přihlášení přes Google se nepodařilo. Zkus to prosím znovu.'
  }
}

function renderGoogleButton() {
  if (!clientId.value) return
  if (!window.google?.accounts?.id) return
  if (!googleButtonRef.value) return

  googleButtonRef.value.innerHTML = ''
  window.google.accounts.id.initialize({
    client_id: clientId.value,
    callback: handleCredentialResponse,
    auto_select: false,
    cancel_on_tap_outside: true,
  })

  window.google.accounts.id.renderButton(googleButtonRef.value, {
    theme: preferences.darkMode ? 'filled_black' : 'outline',
    size: 'large',
    type: 'standard',
    text: 'continue_with',
    shape: 'pill',
    width: 300,
    logo_alignment: 'left',
  })

  try {
    window.google.accounts.id.prompt()
  } catch {
    // Ignore prompt suppression
  }
}

function checkAndInitGoogle() {
  if (window.google?.accounts?.id) {
    scriptLoaded.value = true
    nextTick(() => renderGoogleButton())
  } else {
    let attempts = 0
    const interval = setInterval(() => {
      attempts++
      if (window.google?.accounts?.id) {
        scriptLoaded.value = true
        clearInterval(interval)
        nextTick(() => renderGoogleButton())
      } else if (attempts > 30) {
        clearInterval(interval)
      }
    }, 150)
  }
}

watch(() => preferences.darkMode, () => {
  renderGoogleButton()
})

watch(clientId, () => {
  nextTick(() => renderGoogleButton())
})

onMounted(() => {
  checkAndInitGoogle()
})
</script>

<template>
  <main class="flex min-h-screen items-center justify-center bg-[#fafafa] px-5 py-10 text-zinc-900 dark:bg-zinc-950 dark:text-zinc-100">
    <section class="w-full max-w-md">
      <RouterLink to="/" class="mb-8 flex items-center justify-center gap-3">
        <span class="grid size-10 place-items-center rounded-xl bg-zinc-900 text-white dark:bg-white dark:text-zinc-900">
          <WalletCards :size="20" />
        </span>
        <span class="text-base font-semibold tracking-tight">CampusLedger</span>
      </RouterLink>

      <div class="rounded-3xl border border-zinc-200 bg-white p-6 shadow-soft dark:border-zinc-800 dark:bg-zinc-900 sm:p-8">
        <div class="mb-6 text-center">
          <h1 class="text-xl font-semibold tracking-tight">Přihlášení přes Google</h1>
          <p class="mt-2 text-sm text-zinc-500 dark:text-zinc-400">
            Přihlas se nebo se zaregistruj jedním kliknutím pomocí svého Google účtu.
          </p>
        </div>

        <div v-if="clientId" class="flex flex-col items-center space-y-4 py-3">
          <div v-show="!auth.loading" ref="googleButtonRef" class="flex min-h-[44px] justify-center"></div>

          <div v-if="auth.loading" class="flex items-center gap-2 py-3 text-sm text-zinc-600 dark:text-zinc-300">
            <span class="size-4 animate-spin rounded-full border-2 border-zinc-400 border-t-zinc-900 dark:border-t-white"></span>
            Ověřuji a načítám profil…
          </div>

          <p v-if="error" role="alert" class="text-center text-xs text-rose-600 dark:text-rose-400">
            {{ error }}
          </p>
        </div>

        <!-- Configuration notice when Client ID is not provided -->
        <div v-else class="space-y-4 rounded-2xl border border-amber-200 bg-amber-50/50 p-4 text-xs text-amber-900 dark:border-amber-900/40 dark:bg-amber-950/20 dark:text-amber-200">
          <div class="flex items-start gap-2.5">
            <KeyRound :size="16" class="mt-0.5 shrink-0 text-amber-600 dark:text-amber-400" />
            <div class="space-y-1.5">
              <p class="font-semibold">Google Client ID není nastaven</p>
              <p class="text-amber-700 dark:text-amber-300/90 leading-relaxed">
                Vlož své Google OAuth Client ID do souboru <code class="rounded bg-amber-100 px-1 py-0.5 font-mono text-[11px] dark:bg-amber-900/60">client/.env</code>:
              </p>
              <pre class="overflow-x-auto rounded-lg bg-zinc-900 p-2 text-[11px] text-zinc-200 dark:bg-black">VITE_GOOGLE_CLIENT_ID=your-client-id.apps.googleusercontent.com</pre>
            </div>
          </div>

          <div class="border-t border-amber-200/60 pt-3 dark:border-amber-900/40">
            <label class="block font-medium text-amber-900 dark:text-amber-200 mb-1.5">Nebo zadej Client ID pro okamžité vyzkoušení:</label>
            <div class="flex gap-2">
              <input
                v-model="manualClientId"
                type="text"
                placeholder="...apps.googleusercontent.com"
                class="min-w-0 flex-1 rounded-xl border border-amber-300 bg-white px-3 py-2 text-xs text-zinc-900 outline-none focus:border-amber-500 dark:border-amber-800 dark:bg-zinc-900 dark:text-white"
                @keyup.enter="saveManualClientId"
              />
              <button
                class="rounded-xl bg-amber-600 px-3 py-2 font-semibold text-white transition hover:bg-amber-700 text-xs shrink-0"
                @click="saveManualClientId"
              >
                Uložit
              </button>
            </div>
          </div>
        </div>

        <div class="mt-6 flex items-center justify-center gap-2 text-center text-[12px] text-zinc-400">
          <ShieldCheck :size="15" class="text-emerald-500 shrink-0" />
          <span>Bezpečné ověření bez nutnosti pamatovat si heslo</span>
        </div>
      </div>

      <p class="mt-5 text-center text-[11px] leading-relaxed text-zinc-400">
        Tvůj rozpočet je soukromý a bezpečně propojený s tvým studentským profilem.
      </p>
    </section>
  </main>
</template>
