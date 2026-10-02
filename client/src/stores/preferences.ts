import { defineStore } from 'pinia'
import { computed, ref, watch } from 'vue'

export const usePreferencesStore = defineStore('preferences', () => {
  const darkMode = ref(localStorage.getItem('darkMode') === 'true')
  const currency = ref<'CZK' | 'EUR'>((localStorage.getItem('currency') as 'CZK' | 'EUR') || 'CZK')
  const euroRate = ref(Number(localStorage.getItem('euroRate') || 25))
  const displayCurrency = computed(() => currency.value)

  watch(darkMode, (value) => {
    localStorage.setItem('darkMode', String(value))
    document.documentElement.classList.toggle('dark', value)
  }, { immediate: true })
  watch(currency, (value) => localStorage.setItem('currency', value))
  watch(euroRate, (value) => localStorage.setItem('euroRate', String(value)))

  function displayMoney(czk: number) {
    return new Intl.NumberFormat('cs-CZ', {
      style: 'currency',
      currency: currency.value,
      maximumFractionDigits: 0,
    }).format(currency.value === 'EUR' ? czk / Math.max(euroRate.value || 0, 0.01) : czk)
  }

  return { darkMode, currency, euroRate, displayCurrency, displayMoney }
})
