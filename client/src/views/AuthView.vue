<script setup lang="ts">
import { reactive, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { WalletCards } from 'lucide-vue-next'
import { useAuthStore } from '../stores/auth'

const auth = useAuthStore()
const route = useRoute()
const router = useRouter()
const registering = ref(true)
const form = reactive({ name: '', email: '', password: '', university: '', study_program: '' })
const error = ref('')

async function submit() {
  error.value = ''
  try {
    if (registering.value) await auth.register(form)
    else await auth.login(form.email, form.password)
    const next = typeof route.query.next === 'string' && route.query.next.startsWith('/')
      ? route.query.next
      : '/'
    await router.replace(next)
  } catch {
    error.value = auth.error || 'Přihlášení se nepodařilo.'
  }
}
</script>

<template>
  <main class="flex min-h-screen items-center justify-center bg-[#fafafa] px-5 py-10 text-zinc-900 dark:bg-zinc-950 dark:text-zinc-100">
    <section class="w-full max-w-md">
      <RouterLink to="/" class="mb-8 flex items-center justify-center gap-3">
        <span class="grid size-10 place-items-center rounded-xl bg-zinc-900 text-white dark:bg-white dark:text-zinc-900"><WalletCards :size="20" /></span>
        <span class="text-base font-semibold tracking-tight">CampusLedger</span>
      </RouterLink>
      <div class="rounded-3xl border border-zinc-200 bg-white p-6 shadow-soft dark:border-zinc-800 dark:bg-zinc-900 sm:p-8">
        <div class="mb-6"><h1 class="text-xl font-semibold tracking-tight">{{ registering ? 'Vytvoř si účet' : 'Vítej zpět' }}</h1><p class="mt-1.5 text-sm text-zinc-500">{{ registering ? 'Tvůj rozpočet bude soukromý a přístupný jen tobě.' : 'Přihlas se ke svému studentskému rozpočtu.' }}</p></div>
        <form class="space-y-4" @submit.prevent="submit">
          <label v-if="registering" class="block text-xs font-medium text-zinc-600 dark:text-zinc-300">Jméno<input v-model="form.name" required maxlength="100" autocomplete="name" class="field mt-1.5" placeholder="Tvoje jméno" /></label>
          <label class="block text-xs font-medium text-zinc-600 dark:text-zinc-300">E-mail<input v-model="form.email" required type="email" maxlength="254" autocomplete="email" class="field mt-1.5" placeholder="student@example.cz" /></label>
          <label class="block text-xs font-medium text-zinc-600 dark:text-zinc-300">Heslo<input v-model="form.password" required :minlength="registering ? 8 : 1" maxlength="128" :autocomplete="registering ? 'new-password' : 'current-password'" type="password" class="field mt-1.5" :placeholder="registering ? 'Alespoň 8 znaků' : 'Tvoje heslo'" /></label>
          <template v-if="registering">
            <label class="block text-xs font-medium text-zinc-600 dark:text-zinc-300">Univerzita <span class="font-normal text-zinc-400">· volitelné</span><input v-model="form.university" maxlength="160" autocomplete="organization" class="field mt-1.5" placeholder="Název univerzity" /></label>
            <label class="block text-xs font-medium text-zinc-600 dark:text-zinc-300">Studijní program <span class="font-normal text-zinc-400">· volitelné</span><input v-model="form.study_program" maxlength="160" class="field mt-1.5" placeholder="Např. Informatika" /></label>
          </template>
          <p v-if="error" role="alert" class="text-xs text-rose-600">{{ error }}</p>
          <button :disabled="auth.loading" class="w-full rounded-xl bg-zinc-900 py-3 text-sm font-semibold text-white transition hover:bg-zinc-700 disabled:opacity-50 dark:bg-white dark:text-zinc-900 dark:hover:bg-zinc-200">{{ auth.loading ? 'Chvilku…' : registering ? 'Vytvořit účet' : 'Přihlásit se' }}</button>
        </form>
        <p class="mt-5 text-center text-xs text-zinc-500">{{ registering ? 'Už účet máš?' : 'Ještě účet nemáš?' }} <button class="font-semibold text-zinc-900 underline underline-offset-4 dark:text-white" @click="registering = !registering; error = ''">{{ registering ? 'Přihlas se' : 'Vytvoř si účet' }}</button></p>
      </div>
      <p class="mt-5 text-center text-[11px] leading-relaxed text-zinc-400">Každý účet má vlastní soukromé transakce, rozpočty a fixní platby.</p>
    </section>
  </main>
</template>

<style scoped>
.field { @apply w-full rounded-xl border border-zinc-200 bg-white px-3 py-2.5 text-sm outline-none transition focus:border-zinc-400 dark:border-zinc-700 dark:bg-zinc-950 dark:text-zinc-100; }
</style>
