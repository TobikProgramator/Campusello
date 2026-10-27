import { defineStore } from 'pinia'
import { computed, ref, watch } from 'vue'
import { budgetApi } from '../services/api'

export const usePreferencesStore = defineStore('preferences', () => {
  // Until the user picks a theme, follow the system setting
  const storedTheme = localStorage.getItem('darkMode')
  const darkMode = ref(storedTheme === null ? window.matchMedia?.('(prefers-color-scheme: dark)').matches ?? false : storedTheme === 'true')
  const currency = ref<'CZK' | 'EUR'>((localStorage.getItem('currency') as 'CZK' | 'EUR') || 'CZK')
  const euroRate = ref(Number(localStorage.getItem('euroRate') || 24.365))
  const euroRateValidFor = ref<string | null>(localStorage.getItem('euroRateValidFor') || null)
  const euroRateFetchedAt = ref<string | null>(localStorage.getItem('euroRateFetchedAt') || null)
  const euroRateSource = ref(localStorage.getItem('euroRateSource') || 'ČNB')
  const isFetchingEuroRate = ref(false)
  const euroRateError = ref<string | null>(null)

  const displayCurrency = computed(() => currency.value)

  watch(darkMode, (value) => {
    document.documentElement.classList.toggle('dark', value)
    document.querySelector('meta[name="theme-color"]')?.setAttribute('content', value ? '#09090b' : '#fafafa')
  }, { immediate: true })
  // Only an explicit choice is remembered, so the system default keeps applying until then
  watch(darkMode, (value) => localStorage.setItem('darkMode', String(value)))

  watch(currency, (value) => {
    localStorage.setItem('currency', value)
    if (value === 'EUR') {
      void fetchEuroRate()
    }
  })

  watch(euroRate, (value) => localStorage.setItem('euroRate', String(value)))
  watch(euroRateValidFor, (value) => {
    if (value) localStorage.setItem('euroRateValidFor', value)
    else localStorage.removeItem('euroRateValidFor')
  })
  watch(euroRateFetchedAt, (value) => {
    if (value) localStorage.setItem('euroRateFetchedAt', value)
    else localStorage.removeItem('euroRateFetchedAt')
  })
  watch(euroRateSource, (value) => localStorage.setItem('euroRateSource', value))

  async function fetchEuroRate(force = false) {
    if (isFetchingEuroRate.value) return

    // If not forcing, check if fetched within last 4 hours
    if (!force && euroRateFetchedAt.value) {
      const lastFetch = new Date(euroRateFetchedAt.value).getTime()
      if (!Number.isNaN(lastFetch) && Date.now() - lastFetch < 4 * 3600 * 1000) {
        return
      }
    }

    isFetchingEuroRate.value = true
    euroRateError.value = null
    try {
      const data = await budgetApi.getExchangeRate('EUR', force)
      if (data && typeof data.rate === 'number' && data.rate > 0) {
        euroRate.value = data.rate
        euroRateSource.value = data.source || 'ČNB'
        euroRateValidFor.value = data.valid_for || null
        euroRateFetchedAt.value = data.fetched_at || new Date().toISOString()
      }
    } catch (err) {
      console.warn('Nepodařilo se stáhnout kurz ČNB:', err)
      euroRateError.value = 'Nepodařilo se aktualizovat kurz z ČNB. Používám uložený kurz.'
    } finally {
      isFetchingEuroRate.value = false
    }
  }

  function toggleCurrency() {
    currency.value = currency.value === 'CZK' ? 'EUR' : 'CZK'
  }

  function displayMoney(czk: number) {
    if (currency.value === 'EUR') {
      const eurVal = czk / Math.max(euroRate.value || 0, 0.01)
      return new Intl.NumberFormat('cs-CZ', {
        style: 'currency',
        currency: 'EUR',
        minimumFractionDigits: Math.abs(eurVal) % 1 === 0 ? 0 : 2,
        maximumFractionDigits: 2,
      }).format(eurVal)
    }

    return new Intl.NumberFormat('cs-CZ', {
      style: 'currency',
      currency: 'CZK',
      maximumFractionDigits: 0,
    }).format(czk)
  }

  // Pre-fetch rate if EUR is selected or rate has never been fetched
  if (currency.value === 'EUR' || !euroRateFetchedAt.value) {
    void fetchEuroRate()
  }

  return {
    darkMode,
    currency,
    euroRate,
    euroRateValidFor,
    euroRateFetchedAt,
    euroRateSource,
    isFetchingEuroRate,
    euroRateError,
    displayCurrency,
    displayMoney,
    fetchEuroRate,
    toggleCurrency,
  }
})
