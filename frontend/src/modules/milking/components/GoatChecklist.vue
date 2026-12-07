<script setup lang="ts">
import { computed, ref, watch } from 'vue'

import { UiField, UiPager } from '../../../shared/components'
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
// De 20 en 20; «Marcar todas» marca todas, no solo las de la página.
const page = ref(1)
const pageGoats = computed(() => visible.value.slice((page.value - 1) * 20, page.value * 20))
watch(term, () => (page.value = 1))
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

// Clic en cualquier parte de la fila marca o desmarca (la casilla y el arete ya lo hacen solos).
function onRow(event: MouseEvent, id: number): void {
  if ((event.target as HTMLElement).closest('input, label')) return
  toggle(id, !selected.value.includes(id))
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
    <div v-else class="table-wrap mk-table" role="group" aria-label="Cabras ordeñadas">
      <table>
        <thead>
          <tr>
            <th scope="col" class="mk-check"><span class="visually-hidden">Ordeñada</span></th>
            <th scope="col">Arete</th>
            <th scope="col">Nombre</th>
            <th scope="col">Raza</th>
            <th scope="col">Situación</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="goat in pageGoats" :key="goat.animalId" class="mk-row" :class="{ 'mk-row--on': selected.includes(goat.animalId) }" @click="onRow($event, goat.animalId)">
            <td class="mk-check">
              <input
                :id="`mk-${goat.animalId}`"
                type="checkbox"
                :checked="selected.includes(goat.animalId)"
                @change="toggle(goat.animalId, ($event.target as HTMLInputElement).checked)"
              />
            </td>
            <td><label class="mk-tag" :for="`mk-${goat.animalId}`">{{ goat.visualTag }}</label></td>
            <td>{{ goat.name ?? '—' }}</td>
            <td>{{ goat.breedName ?? '—' }}</td>
            <td>
              <span v-if="isDry(goat)" class="mk-dry">Seca, no se marca sola</span>
              <template v-else>{{ goat.lotCode ?? '—' }}</template>
            </td>
          </tr>
          <tr v-if="visible.length === 0"><td colspan="5" class="panel-muted">Ninguna cabra coincide.</td></tr>
        </tbody>
      </table>
    </div>
    <UiPager v-model="page" :total="visible.length" label="Páginas de cabras" />

    <p v-if="blockedSummary" class="panel-muted mk-note">{{ blockedSummary }}</p>
  </div>
</template>

<style scoped>
.mk { display: grid; gap: 12px; }
.mk-head { display: flex; flex-wrap: wrap; align-items: end; justify-content: space-between; gap: 12px 16px; }
.mk-head :deep(.field) { flex: 1 1 220px; max-width: 360px; margin-bottom: 0; }
.mk-count { margin: 0; align-self: center; }
.mk-all { flex: none; }
.mk-table { max-height: 460px; overflow-y: auto; }
.mk-table thead th { position: sticky; top: 0; z-index: 1; }
.mk-check { width: 44px; text-align: center; }
.mk-check input { width: 18px; height: 18px; accent-color: var(--color-primary); cursor: pointer; vertical-align: middle; }
.mk-row { cursor: pointer; }
.mk-row--on td { background: color-mix(in srgb, var(--color-border-focus) 8%, transparent); }
.mk-tag { font-weight: 700; font-variant-numeric: tabular-nums; cursor: pointer; }
.mk-dry { font-size: 0.85rem; color: var(--color-text-muted); }
.mk-none { padding: 8px; }
.mk-note { margin: 4px 0 0; }
</style>
