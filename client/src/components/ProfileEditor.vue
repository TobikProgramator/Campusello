<script setup lang="ts">
import { onMounted, reactive, ref, watch } from 'vue'
import { Trash2, Upload, UserRound } from 'lucide-vue-next'
import { useProfileStore } from '../stores/profile'
import { useAuthStore } from '../stores/auth'
import { useRouter } from 'vue-router'

const profileStore = useProfileStore()
const auth = useAuthStore()
const router = useRouter()
const profileForm = reactive({ name: '', email: '', university: '', study_program: '' })
const profileMessage = ref('')
const avatarInput = ref<HTMLInputElement | null>(null)
const savingProfile = ref(false)
const uploadingAvatar = ref(false)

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
</script>

<template>
  <section class="rounded-2xl border border-zinc-200 bg-white p-5 shadow-soft dark:border-zinc-800 dark:bg-zinc-900 sm:p-6">
    <div class="mb-6 flex items-center gap-3"><span class="grid size-10 place-items-center rounded-xl bg-zinc-100 text-zinc-600 dark:bg-zinc-800 dark:text-zinc-300"><UserRound :size="18" /></span><div><h2 class="text-sm font-semibold">Studentský profil</h2><p class="mt-1 text-xs text-zinc-400">Tvoje osobní a studijní údaje.</p></div></div>
    <div class="mb-6 flex items-center gap-4">
      <div class="grid size-16 shrink-0 place-items-center overflow-hidden rounded-full bg-zinc-100 text-lg font-semibold text-zinc-500 dark:bg-zinc-800 dark:text-zinc-300"><img v-if="profileStore.avatarUrl" :src="profileStore.avatarUrl" alt="Profilová fotografie" class="size-full object-cover" /><span v-else>{{ profileForm.name.slice(0, 1).toUpperCase() || 'S' }}</span></div>
      <div class="flex flex-wrap gap-2">
        <input ref="avatarInput" type="file" accept="image/jpeg,image/png,image/webp" class="hidden" @change="uploadAvatar" />
        <button :disabled="uploadingAvatar" class="inline-flex items-center gap-2 rounded-xl border border-zinc-200 px-3 py-2 text-xs font-medium hover:bg-zinc-50 disabled:opacity-50 dark:border-zinc-700 dark:hover:bg-zinc-800" @click="avatarInput?.click()"><Upload :size="14" />{{ uploadingAvatar ? 'Nahrávám…' : 'Změnit fotografii' }}</button>
        <button v-if="profileStore.profile?.avatar_url" class="inline-flex items-center gap-2 rounded-xl px-3 py-2 text-xs font-medium text-zinc-500 hover:bg-rose-50 hover:text-rose-600 dark:hover:bg-rose-950/40" @click="removeAvatar"><Trash2 :size="14" />Odstranit</button>
        <p class="basis-full text-[11px] text-zinc-400">JPG, PNG nebo WebP, maximálně 5 MB.</p>
      </div>
    </div>
    <form class="grid gap-4 sm:grid-cols-2" @submit.prevent="saveProfile">
      <label class="text-xs font-medium text-zinc-600 dark:text-zinc-300">Jméno<input v-model="profileForm.name" required maxlength="100" autocomplete="name" class="field mt-1.5" placeholder="Tvoje jméno" /></label>
      <label class="text-xs font-medium text-zinc-600 dark:text-zinc-300">E-mail<input v-model="profileForm.email" required type="email" maxlength="254" autocomplete="email" class="field mt-1.5" placeholder="student@example.cz" /></label>
      <label class="text-xs font-medium text-zinc-600 dark:text-zinc-300">Univerzita<input v-model="profileForm.university" maxlength="160" autocomplete="organization" class="field mt-1.5" placeholder="Název univerzity" /></label>
      <label class="text-xs font-medium text-zinc-600 dark:text-zinc-300">Studijní program<input v-model="profileForm.study_program" maxlength="160" class="field mt-1.5" placeholder="Např. Informatika" /></label>
      <div class="flex flex-wrap items-center gap-3 sm:col-span-2">
        <button :disabled="savingProfile || profileStore.loading" class="rounded-xl bg-zinc-900 px-4 py-2.5 text-xs font-semibold text-white hover:bg-zinc-700 disabled:opacity-50 dark:bg-white dark:text-zinc-900 dark:hover:bg-zinc-200">{{ savingProfile ? 'Ukládám…' : 'Uložit profil' }}</button>
        <button type="button" class="rounded-xl border border-zinc-200 px-4 py-2.5 text-xs font-medium text-zinc-600 hover:bg-zinc-50 dark:border-zinc-700 dark:text-zinc-300 dark:hover:bg-zinc-800" @click="auth.logout(); router.replace('/prihlaseni')">Odhlásit se</button>
        <p v-if="profileMessage || profileStore.error" role="status" class="text-xs text-zinc-500">{{ profileMessage || profileStore.error }}</p>
      </div>
    </form>
  </section>
</template>

<style scoped>
.field { @apply w-full rounded-xl border border-zinc-200 bg-white px-3 py-2.5 text-xs outline-none transition focus:border-zinc-400 dark:border-zinc-700 dark:bg-zinc-950 dark:text-zinc-100; }
</style>
