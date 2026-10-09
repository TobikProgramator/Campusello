<script setup lang="ts">
import { ref, watch } from 'vue'
import { X } from 'lucide-vue-next'
import { budgetApi } from '../services/api'
import type { Category, TransactionKind } from '../types/budget'

const props = defineProps<{
  open: boolean
  kind: TransactionKind
  isFixed: boolean
  category: Category | null
}>()

const emit = defineEmits<{
  close: []
  saved: []
}>()

const name = ref('')
const color = ref('zinc')
const saving = ref(false)
const error = ref('')

const colors = [
  { id: 'emerald', label: 'Smaragdová', bg: 'bg-emerald-500' },
  { id: 'amber', label: 'Jantarová', bg: 'bg-amber-500' },
  { id: 'rose', label: 'Růžová', bg: 'bg-rose-500' },
  { id: 'blue', label: 'Modrá', bg: 'bg-blue-500' },
  { id: 'indigo', label: 'Indigová', bg: 'bg-indigo-500' },
  { id: 'violet', label: 'Fialová', bg: 'bg-violet-500' },
  { id: 'cyan', label: 'Tyrkysová', bg: 'bg-cyan-500' },
  { id: 'teal', label: 'Teal', bg: 'bg-teal-500' },
]

watch(
  () => [props.open, props.category, props.kind, props.isFixed] as const,
  ([open, cat, kind, isFixed]) => {
    if (!open) return
    name.value = cat?.name ?? ''
    color.value = cat?.color ?? (kind === 'income' ? 'emerald' : isFixed ? 'amber' : 'rose')
    error.value = ''
  }
)

async function submit() {
  if (!name.value.trim()) {
    error.value = 'Zadej název kategorie.'
    return
  }

  saving.value = true
  error.value = ''

  try {
    if (props.category) {
      await budgetApi.updateCategory(props.category.id, {
        name: name.value.trim(),
        color: color.value,
      })
    } else {
      await budgetApi.createCategory({
        name: name.value.trim(),
        kind: props.kind,
        is_fixed: props.isFixed,
        color: color.value,
      })
    }
    emit('saved')
    emit('close')
  } catch (err: any) {
    error.value = err?.response?.data?.detail || 'Kategorii se nepodařilo uložit.'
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
        aria-labelledby="category-title"
        class="w-full max-w-md rounded-t-3xl border border-zinc-200 bg-white p-6 shadow-2xl dark:border-zinc-800 dark:bg-zinc-900 sm:rounded-3xl"
      >
        <div class="mb-6 flex items-start justify-between">
          <div>
            <p class="text-xs font-semibold uppercase tracking-[0.16em] text-zinc-400">
              {{ isFixed ? 'Fixní platby' : kind === 'income' ? 'Příjmy' : 'Kategorie' }}
            </p>
            <h2 id="category-title" class="mt-1 text-xl font-semibold tracking-tight text-zinc-900 dark:text-white">
              {{
                category
                  ? 'Upravit kategorii'
                  : isFixed
                    ? 'Nová kategorie fixních plateb'
                    : 'Nová kategorie příjmů'
              }}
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
            Název kategorie
            <input
              v-model="name"
              required
              maxlength="80"
              class="mt-1.5 w-full rounded-xl border border-zinc-200 bg-white px-3 py-2.5 text-sm outline-none transition focus:border-blue-500 focus:ring-1 focus:ring-blue-500/20 dark:border-zinc-700 dark:bg-zinc-950 dark:text-zinc-100"
              :placeholder="isFixed ? 'Např. Nájem / Kolej' : 'Např. Brigáda (DPP/DPČ)'"
            />
          </label>

          <div>
            <label class="block text-xs font-medium text-zinc-700 dark:text-zinc-300">Barva</label>
            <div class="mt-2 flex flex-wrap gap-2">
              <button
                v-for="c in colors"
                :key="c.id"
                type="button"
                :title="c.label"
                class="size-7 rounded-full transition-transform active:scale-95"
                :class="[
                  c.bg,
                  color === c.id ? 'ring-2 ring-blue-500 ring-offset-2 dark:ring-offset-zinc-900 scale-110' : 'opacity-80 hover:opacity-100'
                ]"
                @click="color = c.id"
              ></button>
            </div>
          </div>

          <p v-if="error" role="alert" class="text-xs text-rose-600">{{ error }}</p>

          <div class="pt-2">
            <button
              :disabled="saving"
              class="w-full rounded-xl bg-blue-600 py-3 text-xs font-semibold text-white shadow-sm shadow-blue-500/25 transition hover:bg-blue-700 disabled:opacity-50 dark:bg-blue-600 dark:hover:bg-blue-500"
            >
              {{ saving ? 'Ukládám…' : category ? 'Uložit změny' : 'Přidat kategorii' }}
            </button>
          </div>
        </form>
      </section>
    </div>
  </Teleport>
</template>
