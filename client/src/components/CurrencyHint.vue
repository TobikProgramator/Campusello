<script setup lang="ts">
import { usePreferencesStore } from '../stores/preferences'

const preferences = usePreferencesStore()
</script>

<template>
  <!-- Amounts are stored in CZK; only shown while the app displays EUR so the Kč fields don't look like a mistake -->
  <p v-if="preferences.currency === 'EUR'" class="rounded-xl bg-zinc-50 px-3 py-2 text-xs leading-relaxed text-zinc-600 dark:bg-zinc-800/60 dark:text-zinc-300">
    Částky zadáváš v Kč. V přehledech se přepočítají na € podle kurzu ČNB.
  </p>
</template>
