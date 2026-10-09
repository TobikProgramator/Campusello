<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { ArrowDownLeft, ArrowUpRight, X } from 'lucide-vue-next'
import { budgetApi } from '../services/api'
import type { Category, RecurringBill, TransactionKind } from '../types/budget'

const props = defineProps<{
  open: boolean
  bill: RecurringBill | null
  defaultKind?: TransactionKind
}>()

const emit = defineEmits<{ close: []; saved: [] }>()

const name = ref('')
const amount = ref('')
const dueDay = ref('1')
const kind = ref<TransactionKind>('expense')
const categoryId = ref<number | ''>('')
const paymentMethod = ref('Hlavní účet')
const active = ref(true)
const categories = ref<Category[]>([])
const userWallets = ref<string[]>([])
const error = ref('')
const saving = ref(false)

const paymentMethods = computed(() => {
  const set = new Set([...userWallets.value, 'Hlavní účet', 'Hotovost'])
  return Array.from(set)
})

const relevantCategories = computed(() => {
  return categories.value.filter((c) => c.kind === kind.value)
})

watch(() => [props.open, props.bill, props.defaultKind] as const, async ([open, bill, defaultKind]) => {
  if (!open) return
  error.value = ''
  try {
    const [cats, wals] = await Promise.all([
      budgetApi.categories(),
      budgetApi.wallets(),
    ])
    categories.value = cats
    userWallets.value = wals.map((w) => w.name)
  } catch {
    // fallback
  }

  if (bill) {
    name.value = bill.name
    amount.value = String(bill.amount)
    dueDay.value = String(bill.due_day)
    kind.value = bill.kind ?? 'expense'
    categoryId.value = bill.category_id ?? ''
    paymentMethod.value = bill.payment_method ?? 'Hlavní účet'
    active.value = bill.active
  } else {
    name.value = ''
    amount.value = ''
    dueDay.value = '1'
    kind.value = defaultKind ?? 'expense'
    const defaultCat = categories.value.find((c) => c.kind === kind.value)
    categoryId.value = defaultCat ? defaultCat.id : ''
    paymentMethod.value = 'Hlavní účet'
    active.value = true
  }
})

watch(kind, (newKind) => {
  const currentCat = categories.value.find((c) => c.id === categoryId.value)
  if (!currentCat || currentCat.kind !== newKind) {
    const firstMatching = categories.value.find((c) => c.kind === newKind)
    categoryId.value = firstMatching ? firstMatching.id : ''
  }
})

async function submit() {
  if (!name.value.trim() || !Number(amount.value) || !Number(dueDay.value)) {
    error.value = 'Vyplň název, částku a den v měsíci.'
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
      kind: kind.value,
      category_id: categoryId.value ? Number(categoryId.value) : null,
      payment_method: paymentMethod.value,
      last_paid: props.bill?.last_paid ?? null,
    }

    if (props.bill) {
      await budgetApi.replaceRecurringBill(props.bill.id, payload)
    } else {
      await budgetApi.createRecurringBill(payload)
    }

    emit('saved')
    emit('close')
  } catch (err: any) {
    error.value = err?.response?.data?.detail || 'Položku se nepodařilo uložit.'
  } finally {
    saving.value = false
  }
}
</script>

<template>
  <Teleport to="body">
    <div
      v-if="open"
      class="fixed inset-0 z-50 flex items-end justify-center bg-zinc-950/35 p-0 backdrop-blur-[2px] sm:items-center sm:p-4"
      @click.self="emit('close')"
    >
      <section
        role="dialog"
        aria-modal="true"
        aria-labelledby="bill-title"
        class="w-full max-w-md rounded-t-3xl border border-zinc-200 bg-white p-6 shadow-2xl dark:border-zinc-800 dark:bg-zinc-900 sm:rounded-3xl"
      >
        <div class="mb-5 flex items-start justify-between">
          <div>
            <p class="text-xs font-semibold uppercase tracking-[0.16em] text-zinc-400">
              {{ kind === 'income' ? 'Fixní příjem' : 'Fixní výdaj' }}
            </p>
            <h2 id="bill-title" class="mt-1 text-xl font-semibold tracking-tight text-zinc-900 dark:text-white">
              {{ bill ? 'Upravit položku' : kind === 'income' ? 'Přidat fixní příjem' : 'Přidat fixní výdaj' }}
            </h2>
          </div>
          <button
            aria-label="Zavřít"
            class="rounded-xl p-2 text-zinc-500 hover:bg-zinc-100 dark:hover:bg-zinc-800"
            @click="emit('close')"
          >
            <X :size="18" />
          </button>
        </div>

        <form class="space-y-4" @submit.prevent="submit">
          <!-- Type switch if new -->
          <div v-if="!bill" class="grid grid-cols-2 gap-2 rounded-xl bg-zinc-100 p-1 dark:bg-zinc-800">
            <button
              type="button"
              class="flex items-center justify-center gap-1.5 rounded-lg py-2 text-xs font-medium transition"
              :class="kind === 'expense' ? 'bg-white text-zinc-900 shadow-sm dark:bg-zinc-700 dark:text-white' : 'text-zinc-500 hover:text-zinc-900 dark:hover:text-white'"
              @click="kind = 'expense'"
            >
              <ArrowUpRight :size="14" class="text-rose-500" />
              Fixní výdaj
            </button>
            <button
              type="button"
              class="flex items-center justify-center gap-1.5 rounded-lg py-2 text-xs font-medium transition"
              :class="kind === 'income' ? 'bg-white text-zinc-900 shadow-sm dark:bg-zinc-700 dark:text-white' : 'text-zinc-500 hover:text-zinc-900 dark:hover:text-white'"
              @click="kind = 'income'"
            >
              <ArrowDownLeft :size="14" class="text-emerald-500" />
              Fixní příjem
            </button>
          </div>

          <label class="block text-xs font-medium text-zinc-700 dark:text-zinc-300">
            Název
            <input
              v-model="name"
              required
              maxlength="100"
              :placeholder="kind === 'income' ? 'Např. Child Support, Stipendium' : 'Např. Nájem / Kolej'"
              class="mt-1.5 w-full rounded-xl border border-zinc-200 bg-white px-3 py-2.5 text-sm outline-none transition focus:border-blue-500 focus:ring-1 focus:ring-blue-500/20 dark:border-zinc-700 dark:bg-zinc-950 dark:text-zinc-100"
            />
          </label>

          <div class="grid grid-cols-2 gap-3">
            <label class="block text-xs font-medium text-zinc-700 dark:text-zinc-300">
              Částka v Kč
              <input
                v-model="amount"
                required
                type="number"
                min="1"
                max="10000000"
                step="1"
                inputmode="numeric"
                placeholder="0"
                class="mt-1.5 w-full rounded-xl border border-zinc-200 bg-white px-3 py-2.5 text-sm outline-none transition focus:border-blue-500 focus:ring-1 focus:ring-blue-500/20 dark:border-zinc-700 dark:bg-zinc-950 dark:text-zinc-100"
              />
            </label>

            <label class="block text-xs font-medium text-zinc-700 dark:text-zinc-300">
              {{ kind === 'income' ? 'Den příchodu' : 'Den splatnosti' }}
              <input
                v-model="dueDay"
                required
                type="number"
                min="1"
                max="31"
                step="1"
                class="mt-1.5 w-full rounded-xl border border-zinc-200 bg-white px-3 py-2.5 text-sm outline-none transition focus:border-blue-500 focus:ring-1 focus:ring-blue-500/20 dark:border-zinc-700 dark:bg-zinc-950 dark:text-zinc-100"
              />
            </label>
          </div>

          <div class="grid grid-cols-2 gap-3">
            <label class="block text-xs font-medium text-zinc-700 dark:text-zinc-300">
              Kategorie
              <select
                v-model="categoryId"
                class="mt-1.5 w-full rounded-xl border border-zinc-200 bg-white px-3 py-2.5 text-sm outline-none transition focus:border-blue-500 focus:ring-1 focus:ring-blue-500/20 dark:border-zinc-700 dark:bg-zinc-950 dark:text-zinc-100"
              >
                <option value="">Bez kategorie</option>
                <option v-for="cat in relevantCategories" :key="cat.id" :value="cat.id">
                  {{ cat.name }}
                </option>
              </select>
            </label>

            <label class="block text-xs font-medium text-zinc-700 dark:text-zinc-300">
              Účet / Platba
              <select
                v-model="paymentMethod"
                class="mt-1.5 w-full rounded-xl border border-zinc-200 bg-white px-3 py-2.5 text-sm outline-none transition focus:border-blue-500 focus:ring-1 focus:ring-blue-500/20 dark:border-zinc-700 dark:bg-zinc-950 dark:text-zinc-100"
              >
                <option v-for="pm in paymentMethods" :key="pm" :value="pm">
                  {{ pm }}
                </option>
              </select>
            </label>
          </div>

          <label class="flex items-center gap-2 pt-1 text-xs text-zinc-600 dark:text-zinc-300">
            <input
              v-model="active"
              type="checkbox"
              class="size-4 rounded border-zinc-300 accent-blue-600 dark:border-zinc-700"
            />
            {{
              kind === 'income'
                ? 'Započítat do očekávaného příjmu v denním rozpočtu'
                : 'Započítat do nezaplacených fixních výdajů'
            }}
          </label>

          <p v-if="error" role="alert" class="text-xs text-rose-600">{{ error }}</p>

          <div class="pt-2">
            <button
              :disabled="saving"
              class="w-full rounded-xl bg-blue-600 py-3 text-xs font-semibold text-white shadow-sm shadow-blue-500/25 transition hover:bg-blue-700 disabled:opacity-50 dark:bg-blue-600 dark:hover:bg-blue-500"
            >
              {{ saving ? 'Ukládám…' : bill ? 'Uložit změny' : kind === 'income' ? 'Přidat fixní příjem' : 'Přidat fixní výdaj' }}
            </button>
          </div>
        </form>
      </section>
    </div>
  </Teleport>
</template>

<style scoped></style>
