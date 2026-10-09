<script setup lang="ts">
import { ref, watch } from 'vue'
import { X } from 'lucide-vue-next'
import { budgetApi } from '../services/api'
import type { RecurringBill } from '../types/budget'

const props = defineProps<{ open: boolean; bill: RecurringBill | null }>()
const emit = defineEmits<{ close: []; saved: [] }>()
const name = ref('')
const amount = ref('')
const dueDay = ref('1')
const active = ref(true)
const error = ref('')
const saving = ref(false)

watch(() => [props.open, props.bill] as const, ([open, bill]) => {
  if (!open) return
  name.value = bill?.name ?? ''
  amount.value = bill ? String(bill.amount) : ''
  dueDay.value = String(bill?.due_day ?? 1)
  active.value = bill?.active ?? true
  error.value = ''
})

async function submit() {
  if (!name.value.trim() || !Number(amount.value) || !Number(dueDay.value)) {
    error.value = 'Vyplň název, částku a den splatnosti.'
    return
  }
  saving.value = true
  error.value = ''
  try {
    const payload = {
      name: name.value.trim(),
      amount: Math.round(Number(amount.value)),
      due_day: Number(dueDay.value),
      active: active.value,
      last_paid: props.bill?.last_paid ?? null,
    }
    if (props.bill) await budgetApi.replaceRecurringBill(props.bill.id, payload)
    else await budgetApi.createRecurringBill(payload)
    emit('saved')
    emit('close')
  } catch {
    error.value = 'Platbu se nepodařilo uložit.'
  } finally {
    saving.value = false
  }
}
</script>

<template>
  <Teleport to="body">
    <div v-if="open" class="fixed inset-0 z-50 flex items-end justify-center bg-zinc-950/35 p-0 backdrop-blur-[2px] sm:items-center sm:p-4" @click.self="emit('close')">
      <section role="dialog" aria-modal="true" aria-labelledby="bill-title" class="w-full max-w-md rounded-t-3xl border border-zinc-200 bg-white p-6 shadow-2xl dark:border-zinc-800 dark:bg-zinc-900 sm:rounded-3xl">
        <div class="mb-6 flex items-start justify-between">
          <div><p class="text-xs font-semibold uppercase tracking-[0.16em] text-zinc-400">Pravidelná platba</p><h2 id="bill-title" class="mt-1 text-xl font-semibold tracking-tight">{{ bill ? 'Upravit platbu' : 'Přidat fixní výdaj' }}</h2></div>
          <button aria-label="Zavřít" class="rounded-xl p-2 text-zinc-500 hover:bg-zinc-100 dark:hover:bg-zinc-800" @click="emit('close')"><X :size="18" /></button>
        </div>
        <form class="space-y-4" @submit.prevent="submit">
          <label class="block text-sm font-medium text-zinc-700 dark:text-zinc-300">Název<input v-model="name" required maxlength="100" placeholder="Např. Koleje" class="field mt-1.5" /></label>
          <label class="block text-sm font-medium text-zinc-700 dark:text-zinc-300">Částka v Kč<input v-model="amount" required type="number" min="1" max="10000000" step="1" inputmode="numeric" placeholder="0" class="field mt-1.5" /></label>
          <label class="block text-sm font-medium text-zinc-700 dark:text-zinc-300">Den splatnosti<input v-model="dueDay" required type="number" min="1" max="31" step="1" class="field mt-1.5" /><span class="mt-1 block text-[11px] font-normal text-zinc-400">Den v měsíci (1–31)</span></label>
          <label class="flex items-center gap-2 text-sm text-zinc-600 dark:text-zinc-300"><input v-model="active" type="checkbox" class="size-4 rounded border-zinc-300 accent-blue-600" /> Započítat do nezaplacených fixních výdajů</label>
          <p v-if="error" role="alert" class="text-sm text-rose-600">{{ error }}</p>
          <button :disabled="saving" class="w-full rounded-xl bg-blue-600 py-3 text-sm font-semibold text-white shadow-sm shadow-blue-500/25 transition hover:bg-blue-700 disabled:opacity-50 dark:bg-blue-600 dark:hover:bg-blue-500">{{ saving ? 'Ukládám…' : bill ? 'Uložit změny' : 'Přidat platbu' }}</button>
        </form>
      </section>
    </div>
  </Teleport>
</template>

<style scoped>
.field { @apply w-full rounded-xl border border-zinc-200 bg-white px-3 py-3 text-sm outline-none transition focus:border-blue-500 focus:ring-2 focus:ring-blue-500/20 dark:border-zinc-700 dark:bg-zinc-950 dark:text-white; }
</style>
