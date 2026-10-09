<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { X } from 'lucide-vue-next'
import { budgetApi } from '../services/api'
import type { BudgetLimit, Category } from '../types/budget'

const props = defineProps<{
  open: boolean
  budget: BudgetLimit | null
  existingBudgets: BudgetLimit[]
}>()

const emit = defineEmits<{
  close: []
  saved: []
}>()

const categories = ref<Category[]>([])
const selectedCategoryId = ref<number | ''>('')
const monthlyLimit = ref<number | ''>('')
const saving = ref(false)
const error = ref('')

const availableCategories = computed(() => {
  const existingCategoryIds = new Set(
    props.existingBudgets
      .filter((b) => !props.budget || b.category_id !== props.budget.category_id)
      .map((b) => b.category_id)
  )
  return categories.value.filter(
    (c) => c.kind === 'expense' && !existingCategoryIds.has(c.id)
  )
})

const selectableCategories = computed(() => {
  if (props.budget) {
    const b = props.budget
    return categories.value.filter((c) => c.id === b.category_id)
  }
  return availableCategories.value
})

watch(() => props.open, async (open) => {
  if (!open) return
  error.value = ''
  try {
    categories.value = await budgetApi.categories()
  } catch {
    error.value = 'Nepodařilo se načíst kategorie.'
  }

  if (props.budget) {
    selectedCategoryId.value = props.budget.category_id
    monthlyLimit.value = props.budget.monthly_limit
  } else {
    selectedCategoryId.value = availableCategories.value[0]?.id ?? ''
    monthlyLimit.value = ''
  }
})

async function submit() {
  const categoryId = Number(selectedCategoryId.value)
  const limit = Number(monthlyLimit.value)

  if (!categoryId) {
    error.value = 'Vyber kategorii.'
    return
  }
  if (!Number.isSafeInteger(limit) || limit < 0 || limit > 10_000_000) {
    error.value = 'Zadej limit od 0 do 10 000 000 Kč.'
    return
  }

  saving.value = true
  error.value = ''
  try {
    if (props.budget) {
      await budgetApi.updateBudget(categoryId, limit)
    } else {
      await budgetApi.createBudget(categoryId, limit)
    }
    emit('saved')
    emit('close')
  } catch {
    error.value = 'Rozpočet se nepodařilo uložit.'
  } finally {
    saving.value = false
  }
}
</script>

<template>
  <Teleport to="body">
    <div v-if="open" class="fixed inset-0 z-50 flex items-end justify-center bg-zinc-950/35 p-0 backdrop-blur-[2px] sm:items-center sm:p-4" @click.self="emit('close')">
      <section role="dialog" aria-modal="true" aria-labelledby="budget-title" class="w-full max-w-md rounded-t-3xl border border-zinc-200 bg-white p-6 shadow-2xl dark:border-zinc-800 dark:bg-zinc-900 sm:rounded-3xl">
        <div class="mb-6 flex items-start justify-between">
          <div>
            <p class="text-xs font-semibold uppercase tracking-[0.16em] text-zinc-400">Rozpočty</p>
            <h2 id="budget-title" class="mt-1 text-xl font-semibold tracking-tight text-zinc-900 dark:text-white">
              {{ budget ? 'Upravit rozpočet' : 'Nový rozpočet' }}
            </h2>
          </div>
          <button aria-label="Zavřít" class="rounded-xl p-2 text-zinc-500 hover:bg-zinc-100 dark:hover:bg-zinc-800" @click="emit('close')">
            <X :size="18" />
          </button>
        </div>

        <form class="space-y-4" @submit.prevent="submit">
          <label class="block text-xs font-medium text-zinc-700 dark:text-zinc-300">
            Kategorie
            <select
              v-model="selectedCategoryId"
              :disabled="!!budget"
              required
              class="mt-1.5 w-full rounded-xl border border-zinc-200 bg-white px-3 py-2.5 text-sm outline-none transition focus:border-blue-500 focus:ring-1 focus:ring-blue-500/20 disabled:bg-zinc-50 disabled:opacity-60 dark:border-zinc-700 dark:bg-zinc-950 dark:text-zinc-100"
            >
              <option v-for="cat in selectableCategories" :key="cat.id" :value="cat.id">
                {{ cat.name }}
              </option>
            </select>
          </label>

          <label class="block text-xs font-medium text-zinc-700 dark:text-zinc-300">
            Měsíční limit (Kč)
            <input
              v-model.number="monthlyLimit"
              required
              type="number"
              min="0"
              max="10000000"
              step="1"
              class="mt-1.5 w-full rounded-xl border border-zinc-200 bg-white px-3 py-2.5 text-sm outline-none transition focus:border-blue-500 focus:ring-1 focus:ring-blue-500/20 dark:border-zinc-700 dark:bg-zinc-950 dark:text-zinc-100"
              placeholder="3 000"
            />
          </label>

          <p v-if="error" role="alert" class="text-xs text-rose-600">{{ error }}</p>

          <div class="pt-2">
            <button
              :disabled="saving"
              class="w-full rounded-xl bg-blue-600 py-3 text-xs font-semibold text-white shadow-sm shadow-blue-500/25 transition hover:bg-blue-700 disabled:opacity-50 dark:bg-blue-600 dark:hover:bg-blue-500"
            >
              {{ saving ? 'Ukládám…' : (budget ? 'Uložit rozpočet' : 'Přidat rozpočet') }}
            </button>
          </div>
        </form>
      </section>
    </div>
  </Teleport>
</template>
