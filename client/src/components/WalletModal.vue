<script setup lang="ts">
import { ref, watch } from 'vue'
import { Trash2, X } from 'lucide-vue-next'
import { budgetApi } from '../services/api'
import type { Wallet } from '../types/budget'

const props = defineProps<{
  open: boolean
  wallet: Wallet | null
  canDelete?: boolean
}>()

const emit = defineEmits<{
  close: []
  saved: []
  deleted: []
}>()

const name = ref('')
const balance = ref('0')
const color = ref('blue')
const isDefault = ref(false)
const saving = ref(false)
const deleting = ref(false)
const error = ref('')

const colors = [
  { id: 'blue', label: 'Modrá', bg: 'bg-blue-500' },
  { id: 'emerald', label: 'Smaragdová', bg: 'bg-emerald-500' },
  { id: 'amber', label: 'Jantarová', bg: 'bg-amber-500' },
  { id: 'rose', label: 'Růžová', bg: 'bg-rose-500' },
  { id: 'indigo', label: 'Indigová', bg: 'bg-indigo-500' },
  { id: 'violet', label: 'Fialová', bg: 'bg-violet-500' },
  { id: 'cyan', label: 'Tyrkysová', bg: 'bg-cyan-500' },
  { id: 'zinc', label: 'Šedá', bg: 'bg-zinc-500' },
]

watch(
  () => [props.open, props.wallet] as const,
  ([open, wallet]) => {
    if (!open) return
    error.value = ''
    if (wallet) {
      name.value = wallet.name
      balance.value = String(wallet.balance)
      color.value = wallet.color || 'blue'
      isDefault.value = wallet.is_default
    } else {
      name.value = ''
      balance.value = '0'
      color.value = 'blue'
      isDefault.value = false
    }
  }
)

async function submit() {
  const cleanName = name.value.trim()
  if (!cleanName) {
    error.value = 'Zadej název peněženky.'
    return
  }

  const numBalance = Number(balance.value)
  if (!Number.isFinite(numBalance) || Math.abs(numBalance) > 100_000_000) {
    error.value = 'Zadej platný zůstatek.'
    return
  }

  saving.value = true
  error.value = ''

  try {
    const payload = {
      name: cleanName,
      balance: Math.round(numBalance),
      color: color.value,
      icon: 'wallet',
      is_default: isDefault.value,
    }

    if (props.wallet) {
      await budgetApi.updateWallet(props.wallet.id, payload)
    } else {
      await budgetApi.createWallet(payload)
    }

    emit('saved')
    emit('close')
  } catch (err: any) {
    error.value = err?.response?.data?.detail || 'Peněženku se nepodařilo uložit.'
  } finally {
    saving.value = false
  }
}

async function handleDelete() {
  if (!props.wallet) return
  if (!window.confirm(`Opravdu chceš smazat peněženku „${props.wallet.name}“?`)) return

  deleting.value = true
  error.value = ''

  try {
    await budgetApi.deleteWallet(props.wallet.id)
    emit('deleted')
    emit('close')
  } catch (err: any) {
    error.value = err?.response?.data?.detail || 'Peněženku se nepodařilo smazat.'
  } finally {
    deleting.value = false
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
        aria-labelledby="wallet-modal-title"
        class="w-full max-w-md rounded-t-3xl border border-zinc-200 bg-white p-6 shadow-2xl dark:border-zinc-800 dark:bg-zinc-900 sm:rounded-3xl"
      >
        <div class="mb-5 flex items-start justify-between">
          <div>
            <p class="text-xs font-semibold uppercase tracking-[0.16em] text-zinc-400">
              Peněženky
            </p>
            <h2
              id="wallet-modal-title"
              class="mt-1 text-xl font-semibold tracking-tight text-zinc-900 dark:text-white"
            >
              {{ wallet ? 'Upravit peněženku' : 'Nová peněženka' }}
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
          <label class="block text-xs font-medium text-zinc-700 dark:text-zinc-300">
            Název peněženky
            <input
              v-model="name"
              autofocus
              required
              maxlength="100"
              placeholder="Např. Revolut, Komerční banka, Hotovost…"
              class="mt-1.5 w-full rounded-xl border border-zinc-200 bg-white px-3 py-2.5 text-sm outline-none transition focus:border-blue-500 focus:ring-1 focus:ring-blue-500/20 dark:border-zinc-700 dark:bg-zinc-950 dark:text-zinc-100"
            />
          </label>

          <label class="block text-xs font-medium text-zinc-700 dark:text-zinc-300">
            {{ wallet ? 'Aktuální zůstatek' : 'Počáteční zůstatek' }}
            <div
              class="mt-1.5 flex items-center rounded-xl border border-zinc-200 bg-white px-3 transition focus-within:border-blue-500 focus-within:ring-1 focus-within:ring-blue-500/20 dark:border-zinc-700 dark:bg-zinc-950"
            >
              <input
                v-model="balance"
                type="number"
                step="1"
                min="-100000000"
                max="100000000"
                inputmode="numeric"
                class="w-full border-0 bg-transparent py-2.5 text-sm font-semibold outline-none dark:text-white"
              />
              <span class="text-xs text-zinc-400">Kč</span>
            </div>
          </label>

          <div>
            <span class="block text-xs font-medium text-zinc-700 dark:text-zinc-300">
              Barva
            </span>
            <div class="mt-2 flex flex-wrap gap-2">
              <button
                v-for="c in colors"
                :key="c.id"
                type="button"
                :aria-label="c.label"
                class="flex size-7 items-center justify-center rounded-full transition hover:scale-110"
                :class="[c.bg, color === c.id ? 'ring-2 ring-zinc-900 ring-offset-2 dark:ring-white dark:ring-offset-zinc-900' : 'opacity-70 hover:opacity-100']"
                @click="color = c.id"
              />
            </div>
          </div>

          <label class="flex items-center gap-2 pt-1 text-xs text-zinc-600 dark:text-zinc-300">
            <input
              v-model="isDefault"
              type="checkbox"
              class="size-4 rounded border-zinc-300 accent-blue-600 dark:border-zinc-700"
            />
            Nastavit jako výchozí účet pro platby
          </label>

          <p v-if="error" role="alert" class="text-xs text-rose-600">{{ error }}</p>

          <div class="flex items-center gap-2 pt-2">
            <button
              v-if="wallet && canDelete"
              type="button"
              :disabled="deleting || saving"
              class="inline-flex items-center justify-center rounded-xl border border-rose-200 px-3 py-2.5 text-xs font-semibold text-rose-600 transition hover:bg-rose-50 disabled:opacity-50 dark:border-rose-900 dark:text-rose-400 dark:hover:bg-rose-950/40"
              @click="handleDelete"
            >
              <Trash2 :size="15" />
            </button>
            <button
              :disabled="saving || deleting"
              class="w-full flex-1 rounded-xl bg-blue-600 py-2.5 text-xs font-semibold text-white shadow-sm shadow-blue-500/25 transition hover:bg-blue-700 disabled:opacity-50 dark:bg-blue-600 dark:hover:bg-blue-500"
            >
              {{ saving ? 'Ukládám…' : wallet ? 'Uložit změny' : 'Vytvořit peněženku' }}
            </button>
          </div>
        </form>
      </section>
    </div>
  </Teleport>
</template>
