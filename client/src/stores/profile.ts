import { defineStore } from 'pinia'
import { computed, ref } from 'vue'
import { budgetApi } from '../services/api'
import { setCached, swr } from '../services/cache'
import type { StudentProfile, StudentProfileDraft } from '../types/budget'

export const useProfileStore = defineStore('profile', () => {
  const profile = ref<StudentProfile | null>(null)
  const loading = ref(false)
  const error = ref('')
  const avatarUrl = computed(() => budgetApi.mediaUrl(profile.value?.avatar_url ?? null))

  async function load() {
    loading.value = true
    error.value = ''
    try {
      await swr('profile', () => budgetApi.profile(), (d) => { profile.value = d })
    } catch {
      error.value = 'Profil se nepodařilo načíst.'
    } finally {
      loading.value = false
    }
  }

  async function save(payload: StudentProfileDraft) {
    profile.value = await budgetApi.updateProfile(payload)
    setCached('profile', profile.value)
  }

  async function uploadAvatar(file: File) {
    profile.value = await budgetApi.uploadAvatar(file)
    setCached('profile', profile.value)
  }

  async function removeAvatar() {
    profile.value = await budgetApi.deleteAvatar()
    setCached('profile', profile.value)
  }

  function clear() {
    profile.value = null
    error.value = ''
  }

  return { profile, avatarUrl, loading, error, load, save, uploadAvatar, removeAvatar, clear }
})
