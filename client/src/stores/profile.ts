import { defineStore } from 'pinia'
import { computed, ref } from 'vue'
import { budgetApi } from '../services/api'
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
      profile.value = await budgetApi.profile()
    } catch {
      error.value = 'Profil se nepodařilo načíst.'
    } finally {
      loading.value = false
    }
  }

  async function save(payload: StudentProfileDraft) {
    profile.value = await budgetApi.updateProfile(payload)
  }

  async function uploadAvatar(file: File) {
    profile.value = await budgetApi.uploadAvatar(file)
  }

  async function removeAvatar() {
    profile.value = await budgetApi.deleteAvatar()
  }

  function clear() {
    profile.value = null
    error.value = ''
  }

  return { profile, avatarUrl, loading, error, load, save, uploadAvatar, removeAvatar, clear }
})
