<script setup lang="ts">
import { confirmAction } from '../services/confirm'
import { onMounted, reactive, ref, watch } from 'vue'
import { Trash2, Upload, UserRound } from 'lucide-vue-next'
import { useProfileStore } from '../stores/profile'
import { useAuthStore } from '../stores/auth'
import { useRouter } from 'vue-router'
import { budgetApi } from '../services/api'

const profileStore = useProfileStore()
const auth = useAuthStore()
const router = useRouter()
const profileForm = reactive({ name: '', email: '', university: '', study_program: '' })
const profileMessage = ref('')
const avatarInput = ref<HTMLInputElement | null>(null)
const savingProfile = ref(false)
const uploadingAvatar = ref(false)
const deletingAccount = ref(false)

watch(() => profileStore.profile, (profile) => {
  if (!profile) return
  profileForm.name = profile.name
  profileForm.email = profile.email ?? ''
  profileForm.university = profile.university
  profileForm.study_program = profile.study_program
}, { immediate: true })

onMounted(() => { void profileStore.load() })

async function saveProfile() {
  savingProfile.value = true
  profileMessage.value = ''
  try {
    await profileStore.save(profileForm)
    profileMessage.value = 'Profil byl uložen.'
  } catch {
    profileMessage.value = 'Profil se nepodařilo uložit.'
  } finally {
    savingProfile.value = false
  }
}

async function uploadAvatar(event: Event) {
  const input = event.target as HTMLInputElement
  const file = input.files?.[0]
  input.value = ''
  if (!file) return
  if (!['image/jpeg', 'image/png', 'image/webp'].includes(file.type) || file.size > 5 * 1024 * 1024) {
    profileMessage.value = 'Vyber JPG, PNG nebo WebP do velikosti 5 MB.'
    return
  }
  uploadingAvatar.value = true
  profileMessage.value = ''
  try {
    await profileStore.uploadAvatar(file)
    profileMessage.value = 'Profilová fotografie byla změněna.'
  } catch {
    profileMessage.value = 'Fotografii se nepodařilo nahrát.'
  } finally {
    uploadingAvatar.value = false
  }
}

async function removeAvatar() {
  profileMessage.value = ''
  try {
    await profileStore.removeAvatar()
    profileMessage.value = 'Profilová fotografie byla odstraněna.'
  } catch {
    profileMessage.value = 'Fotografii se nepodařilo odstranit.'
  }
}

async function signOut() {
  await auth.logout()
  router.replace('/prihlaseni')
}

async function deleteAccount() {
  const confirmed = await confirmAction({
    title: 'Smazat účet?',
    body: 'Všechny tvé transakce, rozpočty, fixní výdaje a data budou nenávratně odstraněna.',
    confirmLabel: 'Smazat účet',
  })
  if (!confirmed) return
  deletingAccount.value = true
  try {
    await budgetApi.deleteAccount()
    await auth.logout()
    router.replace('/prihlaseni')
  } catch {
    profileMessage.value = 'Účet se nepodařilo smazat. Zkus to prosím znovu.'
  } finally {
    deletingAccount.value = false
  }
}
</script>

<template>
  <section class="rounded-2xl border border-zinc-200 bg-white p-5 shadow-soft dark:border-zinc-800 dark:bg-zinc-900 sm:p-6">
    <div class="mb-6 flex items-center gap-3"><span class="grid size-10 place-items-center rounded-xl bg-blue-50 text-blue-600 dark:bg-blue-950/40 dark:text-blue-400"><UserRound :size="18" /></span><div><h2 class="text-sm font-semibold">Studentský profil</h2><p class="mt-1 text-xs text-zinc-500 dark:text-zinc-400">Tvoje osobní a studijní údaje.</p></div></div>
    <div class="mb-6 flex items-center gap-4">
      <div class="grid size-16 shrink-0 place-items-center overflow-hidden rounded-full bg-zinc-100 text-lg font-semibold text-zinc-700 dark:bg-zinc-800 dark:text-zinc-300"><img v-if="profileStore.avatarUrl" :src="profileStore.avatarUrl" alt="Profilová fotografie" class="size-full object-cover" /><span v-else>{{ profileForm.name.slice(0, 1).toUpperCase() || 'S' }}</span></div>
      <div class="flex flex-wrap gap-2">
        <input ref="avatarInput" type="file" accept="image/jpeg,image/png,image/webp" class="hidden" @change="uploadAvatar" />
        <button type="button" :disabled="uploadingAvatar" class="inline-flex min-h-11 items-center gap-2 rounded-xl border border-zinc-200 px-3 text-xs font-medium hover:bg-zinc-50 disabled:opacity-50 dark:border-zinc-700 dark:hover:bg-zinc-800" @click="avatarInput?.click()"><Upload :size="14" />{{ uploadingAvatar ? 'Nahrávám…' : 'Změnit fotografii' }}</button>
        <button v-if="profileStore.profile?.avatar_url" class="inline-flex items-center gap-2 rounded-xl px-3 py-2 text-xs font-medium text-zinc-500 hover:bg-rose-50 hover:text-rose-600 dark:hover:bg-rose-950/40 dark:text-zinc-400" @click="removeAvatar"><Trash2 :size="14" />Odstranit</button>
        <p class="basis-full text-xs text-zinc-500 dark:text-zinc-400">JPG, PNG nebo WebP, maximálně 5 MB.</p>
      </div>
    </div>
    <form class="grid gap-4 sm:grid-cols-2" @submit.prevent="saveProfile">
      <label class="text-xs font-medium text-zinc-600 dark:text-zinc-300">Jméno<input v-model="profileForm.name" required maxlength="100" autocomplete="name" class="field mt-1.5" placeholder="Tvoje jméno" /></label>
      <label class="text-xs font-medium text-zinc-600 dark:text-zinc-300">E-mail<input v-model="profileForm.email" required type="email" maxlength="254" autocomplete="email" class="field mt-1.5" placeholder="student@example.cz" /></label>
      <label class="text-xs font-medium text-zinc-600 dark:text-zinc-300">Univerzita<input v-model="profileForm.university" maxlength="160" autocomplete="organization" class="field mt-1.5" placeholder="Název univerzity" /></label>
      <label class="text-xs font-medium text-zinc-600 dark:text-zinc-300">Studijní program<input v-model="profileForm.study_program" maxlength="160" class="field mt-1.5" placeholder="Např. Informatika" /></label>
      <div class="flex flex-wrap items-center gap-3 sm:col-span-2">
        <button :disabled="savingProfile || profileStore.loading" class="min-h-11 rounded-xl bg-blue-600 px-4 text-xs font-semibold text-white shadow-sm shadow-blue-500/20 hover:bg-blue-700 disabled:opacity-50 dark:bg-blue-600 dark:hover:bg-blue-500">{{ savingProfile ? 'Ukládám…' : 'Uložit profil' }}</button>
        <button type="button" class="min-h-11 rounded-xl border border-zinc-200 px-4 text-xs font-medium text-zinc-600 hover:bg-zinc-50 dark:border-zinc-700 dark:text-zinc-300 dark:hover:bg-zinc-800" @click="signOut">Odhlásit se</button>
        <p v-if="profileMessage || profileStore.error" role="status" class="text-xs text-zinc-500 dark:text-zinc-400">{{ profileMessage || profileStore.error }}</p>
      </div>
    </form>

    <div class="mt-8 border-t border-zinc-100 pt-6 dark:border-zinc-800">
      <h3 class="text-xs font-semibold text-rose-600 dark:text-rose-400">Nebezpečná zóna</h3>
      <p class="mt-1 text-xs text-zinc-500 dark:text-zinc-400">Smazáním účtu dojde k nevratnému odstranění všech tvých dat, transakcí a rozpočtů.</p>
      <button
        type="button"
        :disabled="deletingAccount"
        class="mt-3 inline-flex items-center gap-2 rounded-xl border border-rose-200 bg-rose-50 px-3.5 py-2 text-xs font-semibold text-rose-700 transition hover:bg-rose-100 disabled:opacity-50 dark:border-rose-900/50 dark:bg-rose-950/30 dark:text-rose-400 dark:hover:bg-rose-950/60"
        @click="deleteAccount"
      >
        <Trash2 :size="14" />
        {{ deletingAccount ? 'Mazání účtu…' : 'Smazat účet a data' }}
      </button>
    </div>
  </section>
</template>

<style scoped>
.field { @apply min-h-11 w-full rounded-xl border border-zinc-200 bg-white px-3 py-2.5 text-xs outline-none transition focus:border-blue-500 focus:ring-2 focus:ring-blue-500/30 dark:border-zinc-700 dark:bg-zinc-950 dark:text-zinc-100 dark:focus:border-blue-400; }
</style>
