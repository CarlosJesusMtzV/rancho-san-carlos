<script setup lang="ts">
import { computed, ref } from 'vue'

import { UiField } from '../../../shared/components'
import { formatDate } from '../../../shared/utils/format'
import type { MilkingGoat } from '../types/milking'

/**
 * Cabras para marcar en la ordeña. Solo aparecen las que se pueden ordeñar ese día; las que no
 * (sin parto, calostro o retiro de leche) se cuentan en una línea, sin listarlas.
 */
const props = defineProps<{ goats: MilkingGoat[]; date: string }>()
const selected = defineModel<number[]>({ required: true })

const search = ref('')
const available = computed(() => props.goats.filter((goat) => goat.canBeMilked))
const isDry = (goat: MilkingGoat) => goat.productionStage === 'dry_doe'
const term = computed(() => search.value.trim().toUpperCase())
const visible = computed(() =>
  [...available.value.filter((goat) => !isDry(goat)), ...available.value.filter(isDry)].filter(
    (goat) => !term.value || goat.visualTag.toUpperCase().includes(term.value) || (goat.name ?? '').toUpperCase().includes(term.value),
  ),
)
const allSelected = computed(() => available.value.length > 0 && available.value.every((goat) => selected.value.includes(goat.animalId)))

// Cuántas no se pueden ordeñar y por qué, en una sola línea.
const blockedSummary = computed(() => {
  const blocked = props.goats.filter((goat) => !goat.canBeMilked)
  const count = (prefix: string) => blocked.filter((goat) => (goat.blockReason ?? 'retiro').startsWith(prefix)).length
  const parts = [
    [count('sin parto'), 'sin parto registrado'],
    [count('calostro'), 'en calostro'],
    [count('retiro'), 'con retiro de leche'],
  ].filter(([n]) => (n as number) > 0).map(([n, text]) => `${n} ${text}`)
  return blocked.length ? `No aparecen ${blocked.length} ${blocked.length === 1 ? 'cabra' : 'cabras'} que no se pueden ordeñar el ${formatDate(props.date)}: ${parts.join(', ')}.` : ''
})

function toggle(id: number, checked: boolean): void {
  selected.value = checked ? [...selected.value, id] : selected.value.filter((item) => item !== id)
}

function toggleAll(): void {
  selected.value = allSelected.value ? [] : available.value.map((goat) => goat.animalId)
}
</script>

<template>
  <div class="mk">
    <div class="mk-head">
      <p class="mk-count" aria-live="polite"><strong>{{ selected.length }}</strong> de {{ available.length }} cabras marcadas</p>
      <UiField v-if="available.length > 8" v-model="search" label="Buscar cabra" type="search" autocomplete="off" placeholder="Arete o nombre" />
      <button v-if="available.length" type="button" class="btn secondary mk-all" @click="toggleAll">{{ allSelected ? 'Quitar todas' : 'Marcar todas' }}</button>
    </div>

    <p v-if="available.length === 0" class="panel-muted">Ninguna cabra se puede ordeñar el {{ formatDate(date) }}.</p>
    <ul v-else class="mk-grid" role="group" aria-label="Cabras ordeñadas">
      <li v-for="goat in visible" :key="goat.animalId">
        <label class="mk-goat" :class="{ 'mk-goat--on': selected.includes(goat.animalId) }">
          <input type="checkbox" :checked="selected.includes(goat.animalId)" @change="toggle(goat.animalId, ($event.target as HTMLInputElement).checked)" />
          <span class="mk-text">
            <span class="mk-tag">{{ goat.visualTag }}</span>
            <span class="mk-name">{{ goat.name ?? '' }}</span>
            <span class="mk-meta">
              {{ goat.breedName ?? '' }}<template v-if="goat.breedName && (goat.lotCode || isDry(goat))"> · </template>
              <template v-if="isDry(goat)">Seca, no se marca sola</template>
              <template v-else>{{ goat.lotCode ?? '' }}</template>
            </span>
          </span>
        </label>
      </li>
      <li v-if="visible.length === 0" class="panel-muted mk-none">Ninguna cabra coincide.</li>
    </ul>

    <p v-if="blockedSummary" class="panel-muted mk-note">{{ blockedSummary }}</p>
  </div>
</template>

<style scoped>
.mk { display: grid; gap: 12px; }
.mk-head { display: flex; flex-wrap: wrap; align-items: end; justify-content: space-between; gap: 12px 16px; }
.mk-head :deep(.field) { flex: 1 1 220px; max-width: 360px; margin-bottom: 0; }
.mk-count { margin: 0; align-self: center; }
.mk-all { flex: none; }
.mk-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(min(100%, 200px), 1fr));
  gap: 10px;
  max-height: 420px;
  overflow-y: auto;
  margin: 0;
  padding: 2px;
  list-style: none;
}
.mk-goat {
  display: flex;
  align-items: flex-start;
  gap: 10px;
  height: 100%;
  min-height: 64px;
  padding: 10px 12px;
  border: 1px solid var(--color-border);
  border-radius: 8px;
  background: var(--color-surface-white);
  cursor: pointer;
}
.mk-goat:hover { border-color: var(--color-border-focus); }
.mk-goat--on { border-color: var(--color-border-focus); background: color-mix(in srgb, var(--color-border-focus) 9%, var(--color-surface-white)); }
.mk-goat input { width: 18px; height: 18px; margin-top: 2px; accent-color: var(--color-primary); flex: none; }
.mk-text { display: grid; gap: 1px; min-width: 0; }
.mk-tag { font-weight: 700; font-variant-numeric: tabular-nums; }
.mk-name { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.mk-name:empty { display: none; }
.mk-meta { font-size: 0.82rem; color: var(--color-text-muted); }
.mk-none { padding: 8px; }
.mk-note { margin: 0; }
</style>
