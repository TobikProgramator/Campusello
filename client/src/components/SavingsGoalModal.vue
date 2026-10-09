<script setup lang="ts">
import { ref, watch } from 'vue'
import { X } from 'lucide-vue-next'
import { budgetApi } from '../services/api'
import type { SavingsGoal } from '../types/budget'

const props = defineProps<{
  open: boolean
  goal: SavingsGoal | null
}>()

const emit = defineEmits<{
  close: []
  saved: []
}>()

const name = ref('')
const targetAmount = ref<number | ''>('')
const currentAmount = ref<number | ''>(0)
const saving = ref(false)
const error = ref('')

watch(() => [props.open, props.goal] as const, ([open, goal]) => {
  if (!open) return
  if (goal) {
    name.value = goal.name
    targetAmount.value = goal.target_amount
    currentAmount.value = goal.current_amount
  } else {
    name.value = ''
    targetAmount.value = ''
    currentAmount.value = 0
  }
  error.value = ''
})

async function submit() {
  const trimmedName = name.value.trim()
  const target = Number(targetAmount.value)
  const current = Number(currentAmount.value) || 0

  if (!trimmedName) {
    error.value = 'Zadej název cíle.'
    return
  }
  if (!target || target <= 0) {
    error.value = 'Zadej platnou cílovou částku.'
    return
  }

  saving.value = true
  error.value = ''
  try {
    if (props.goal) {
      await budgetApi.updateSavingsGoal(props.goal.id, {
        name: trimmedName,
        target_amount: target,
        current_amount: current,
        color: props.goal.color || 'blue',
      })
    } else {
      await budgetApi.createSavingsGoal({
        name: trimmedName,
        target_amount: target,
        current_amount: current,
        color: 'blue',
      })
    }
    emit('saved')
    emit('close')
  } catch {
    error.value = 'Cíl se nepodařilo uložit.'
  } finally {
    saving.value = false
  }
}
</script>

<template>
  <Teleport to="body">
    <div v-if="open" class="fixed inset-0 z-50 flex items-end justify-center bg-zinc-950/35 p-0 backdrop-blur-[2px] sm:items-center sm:p-4" @click.self="emit('close')">
      <section role="dialog" aria-modal="true" aria-labelledby="goal-title" class="w-full max-w-md rounded-t-3xl border border-zinc-200 bg-white p-6 shadow-2xl dark:border-zinc-800 dark:bg-zinc-900 sm:rounded-3xl">
        <div class="mb-6 flex items-start justify-between">
          <div>
            <p class="text-xs font-semibold uppercase tracking-[0.16em] text-zinc-400">Spoření</p>
            <h2 id="goal-title" class="mt-1 text-xl font-semibold tracking-tight text-zinc-900 dark:text-white">
              {{ goal ? 'Upravit spořicí cíl' : 'Nový spořicí cíl' }}
            </h2>
          </div>
          <button aria-label="Zavřít" class="rounded-xl p-2 text-zinc-500 hover:bg-zinc-100 dark:hover:bg-zinc-800" @click="emit('close')">
            <X :size="18" />
          </button>
        </div>

        <form class="space-y-4" @submit.prevent="submit">
          <label class="block text-xs font-medium text-zinc-700 dark:text-zinc-300">
            Název cíle
            <input
              v-model="name"
              autofocus
              required
              maxlength="100"
              class="mt-1.5 w-full rounded-xl border border-zinc-200 bg-white px-3 py-2.5 text-sm outline-none transition focus:border-blue-500 focus:ring-1 focus:ring-blue-500/20 dark:border-zinc-700 dark:bg-zinc-950 dark:text-zinc-100"
              placeholder="Např. Kauce na byt, Festival, Nový notebook"
            />
          </label>

          <label class="block text-xs font-medium text-zinc-700 dark:text-zinc-300">
            Cílová částka (Kč)
            <input
              v-model.number="targetAmount"
              required
              type="number"
              min="1"
              max="100000000"
              step="1"
              class="mt-1.5 w-full rounded-xl border border-zinc-200 bg-white px-3 py-2.5 text-sm outline-none transition focus:border-blue-500 focus:ring-1 focus:ring-blue-500/20 dark:border-zinc-700 dark:bg-zinc-950 dark:text-zinc-100"
              placeholder="15 000"
            />
          </label>

          <label class="block text-xs font-medium text-zinc-700 dark:text-zinc-300">
            Aktuálně odloženo (Kč)
            <input
              v-model.number="currentAmount"
              type="number"
              min="0"
              max="100000000"
              step="1"
              class="mt-1.5 w-full rounded-xl border border-zinc-200 bg-white px-3 py-2.5 text-sm outline-none transition focus:border-blue-500 focus:ring-1 focus:ring-blue-500/20 dark:border-zinc-700 dark:bg-zinc-950 dark:text-zinc-100"
              placeholder="0"
            />
          </label>

          <p v-if="error" role="alert" class="text-xs text-rose-600">{{ error }}</p>

          <div class="pt-2">
            <button
              :disabled="saving"
              class="w-full rounded-xl bg-blue-600 py-3 text-xs font-semibold text-white shadow-sm shadow-blue-500/25 transition hover:bg-blue-700 disabled:opacity-50 dark:bg-blue-600 dark:hover:bg-blue-500"
            >
              {{ saving ? 'Ukládám…' : (goal ? 'Uložit cíl' : 'Vytvořit cíl') }}
            </button>
          </div>
        </form>
      </section>
    </div>
  </Teleport>
</template>
