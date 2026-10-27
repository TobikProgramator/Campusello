import { defineStore } from 'pinia'
import { computed, ref } from 'vue'
import { budgetApi } from '../services/api'
import { useProfileStore } from './profile'
import { useTransactionsStore } from './transactions'
import { useNotificationsStore } from './notifications'
import type { RegisterDraft, StudentProfile } from '../types/budget'

const TOKEN_KEY = 'budget.authToken'

export const useAuthStore = defineStore('auth', () => {
  const token = ref(localStorage.getItem(TOKEN_KEY))
  const user = ref<StudentProfile | null>(null)
  const initialized = ref(false)
  const loading = ref(false)
  const error = ref('')
  const authenticated = computed(() => Boolean(token.value))
  budgetApi.setAuthToken(token.value)

  function setToken(value: string | null) {
    token.value = value
    if (value) localStorage.setItem(TOKEN_KEY, value)
    else localStorage.removeItem(TOKEN_KEY)
    budgetApi.setAuthToken(value)
  }

  function clearAccountData() {
    useProfileStore().clear()
    useTransactionsStore().clear()
  }

  async function login(email: string, password: string) {
    loading.value = true
    error.value = ''
    try {
      const result = await budgetApi.login(email, password)
      clearAccountData()
      setToken(result.access_token)
      user.value = result.user
      initialized.value = true
    } catch {
      error.value = 'E-mail nebo heslo není správné.'
      throw new Error(error.value)
    } finally {
      loading.value = false
    }
  }

  async function register(payload: RegisterDraft) {
    loading.value = true
    error.value = ''
    try {
      const result = await budgetApi.register(payload)
      clearAccountData()
      setToken(result.access_token)
      user.value = result.user
      initialized.value = true
    } catch (err) {
      error.value = 'Účet se nepodařilo vytvořit. Zkontroluj údaje, e-mail možná už je zaregistrován.'
      throw err
    } finally {
      loading.value = false
    }
  }

  async function restore() {
    if (initialized.value) return
    initialized.value = true
    if (!token.value) return
    // Don't hold the first paint hostage to this round trip: validate in the background and
    // only sign out when the server actually rejects the token (not on a network hiccup).
    budgetApi
      .currentUser()
      .then((current) => { user.value = current })
      .catch((err) => {
        if (err?.response?.status !== 401) return
        setToken(null)
        user.value = null
        clearAccountData()
        window.location.replace('/prihlaseni')
      })
  }

  async function loginWithGoogle(credential: string) {
    loading.value = true
    error.value = ''
    try {
      const result = await budgetApi.loginWithGoogle(credential)
      clearAccountData()
      setToken(result.access_token)
      user.value = result.user
      initialized.value = true
    } catch (err: any) {
      error.value = err?.response?.data?.detail || 'Přihlášení přes Google se nezdařilo.'
      throw new Error(error.value)
    } finally {
      loading.value = false
    }
  }

  async function logout() {
    // Needs the token, so unregister this device before it is cleared
    await useNotificationsStore().releaseDevice().catch(() => {})
    setToken(null)
    user.value = null
    initialized.value = true
    clearAccountData()
  }

  return { token, user, initialized, loading, error, authenticated, login, register, loginWithGoogle, restore, logout }
})
