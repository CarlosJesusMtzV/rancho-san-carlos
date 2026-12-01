<script setup lang="ts">
import { computed, ref } from 'vue'

import { UiChip, UiField } from '../../../shared/components'
import { speciesLabels, type AnimalSummary, type SpeciesId } from '../../herd'

const props = defineProps<{ animals: AnimalSummary[] }>()
const selected = defineModel<number[]>({ required: true })

const PILL_LIMIT = 8
const search = ref('')
const species = ref<0 | SpeciesId>(0)

const term = computed(() => search.value.trim().toUpperCase())
const visible = computed(() =>
  props.animals.filter(
    (animal) =>
      (species.value === 0 || animal.speciesId === species.value) &&
      (!term.value ||
        animal.visualTag.includes(term.value) ||
        (animal.officialTag ?? '').includes(term.value) ||
        (animal.name ?? '').toUpperCase().includes(term.value)),
  ),
)
const chosen = computed(() => props.animals.filter((animal) => selected.value.includes(animal.id)))
const pendingVisible = computed(() => visible.value.filter((animal) => !selected.value.includes(animal.id)))

function toggle(id: number, checked: boolean): void {
  selected.value = checked ? [...selected.value, id] : selected.value.filter((item) => item !== id)
}

function selectVisible(): void {
  selected.value = [...selected.value, ...pendingVisible.value.map((animal) => animal.id)]
}

function clear(): void {
  selected.value = []
}

const label = (animal: AnimalSummary) => (animal.name ? `${animal.visualTag} · ${animal.name}` : animal.visualTag)
</script>

<template>
  <div class="ap">
    <div class="ap-tools">
      <UiField v-model="search" label="Buscar por arete o nombre" type="search" autocomplete="off" placeholder="Ej. 5057 o Lola" />
      <div class="panel-chips" role="group" aria-label="Especie">
        <UiChip :pressed="species === 0" @click="species = 0">Todos</UiChip>
        <UiChip :pressed="species === 1" @click="species = 1">Vacas</UiChip>
        <UiChip :pressed="species === 2" @click="species = 2">Chivas</UiChip>
      </div>
    </div>

    <div class="ap-selected" aria-live="polite">
      <div class="ap-selected-head">
        <span><strong>{{ chosen.length }}</strong> seleccionado{{ chosen.length === 1 ? '' : 's' }}</span>
        <button v-if="chosen.length" type="button" class="ap-link" @click="clear">Quitar todos</button>
      </div>
      <ul v-if="chosen.length" class="ap-pills">
        <li v-for="animal in chosen.slice(0, PILL_LIMIT)" :key="animal.id">
          <button type="button" class="ap-pill" :aria-label="`Quitar ${label(animal)}`" @click="toggle(animal.id, false)">
            {{ label(animal) }} <span aria-hidden="true">×</span>
          </button>
        </li>
        <li v-if="chosen.length > PILL_LIMIT" class="ap-more">y {{ chosen.length - PILL_LIMIT }} más</li>
      </ul>
      <p v-else class="panel-muted ap-empty">Marca los animales en la lista.</p>
    </div>

    <p v-if="animals.length === 0" class="panel-muted">No hay animales activos.</p>
    <template v-else>
      <div class="ap-list-head">
        <span class="panel-muted">{{ visible.length }} animal{{ visible.length === 1 ? '' : 'es' }}</span>
        <button v-if="pendingVisible.length" type="button" class="ap-link" @click="selectVisible">
          Seleccionar {{ pendingVisible.length === visible.length ? 'todos' : `los ${pendingVisible.length}` }} de la lista
        </button>
      </div>
      <ul class="ap-list" role="group" aria-label="Animales activos">
        <li v-for="animal in visible" :key="animal.id">
          <label class="ap-row" :class="{ 'ap-row--on': selected.includes(animal.id) }">
            <input type="checkbox" :checked="selected.includes(animal.id)" @change="toggle(animal.id, ($event.target as HTMLInputElement).checked)" />
            <span class="ap-tag">{{ animal.visualTag }}</span>
            <span class="ap-name">{{ animal.name ?? '' }}</span>
            <span class="ap-meta">{{ speciesLabels[animal.speciesId] }} · {{ animal.breedName }}</span>
          </label>
        </li>
        <li v-if="visible.length === 0" class="ap-none panel-muted">Ningún animal coincide.</li>
      </ul>
    </template>
  </div>
</template>

<style scoped>
.ap { display: grid; gap: 14px; }
.ap-tools { display: flex; flex-wrap: wrap; align-items: end; gap: 12px 20px; }
.ap-tools :deep(.field) { flex: 1 1 240px; margin-bottom: 0; }
.ap-selected { padding: 12px 14px; border: 1px solid var(--color-border); border-radius: 8px; background: var(--color-bg-light); }
.ap-selected-head { display: flex; justify-content: space-between; align-items: center; gap: 12px; margin: 0 0 8px; }
.ap-empty { margin: 0; }
.ap-pills { display: flex; flex-wrap: wrap; gap: 6px; margin: 0; padding: 0; list-style: none; }
.ap-pill {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  min-height: 32px;
  padding: 4px 12px;
  border: 1px solid var(--color-border-medium);
  border-radius: 999px;
  background: var(--color-surface-white);
  color: var(--color-text-primary);
  font: inherit;
  font-size: 0.85rem;
  cursor: pointer;
}
.ap-pill:hover { border-color: var(--color-border-focus); }
.ap-more { align-self: center; font-size: 0.85rem; color: var(--color-text-muted); }
.ap-link { min-height: 32px; padding: 0; border: 0; background: none; color: var(--color-text-primary); font: inherit; font-size: 0.9rem; text-decoration: underline; text-underline-offset: 3px; cursor: pointer; }
.ap-list-head { display: flex; justify-content: space-between; align-items: center; gap: 12px; }
.ap-list { max-height: 320px; overflow-y: auto; margin: 0; padding: 0; list-style: none; border: 1px solid var(--color-border); border-radius: 8px; }
.ap-row {
  display: grid;
  grid-template-columns: auto minmax(96px, auto) minmax(0, 1fr) auto;
  align-items: center;
  gap: 12px;
  min-height: 44px;
  padding: 6px 14px;
  border-bottom: 1px solid var(--color-border-light);
  cursor: pointer;
}
.ap-list li:last-child .ap-row { border-bottom: 0; }
.ap-row:hover { background: var(--color-bg-light); }
.ap-row--on { background: color-mix(in srgb, var(--color-border-focus) 10%, transparent); }
.ap-row input { width: 18px; height: 18px; accent-color: var(--color-primary); }
.ap-tag { font-weight: 600; font-variant-numeric: tabular-nums; }
.ap-name { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.ap-meta { font-size: 0.85rem; color: var(--color-text-muted); text-align: right; }
.ap-none { padding: 12px 14px; }
@media (max-width: 600px) {
  .ap-row { grid-template-columns: auto minmax(0, 1fr); row-gap: 2px; }
  .ap-name, .ap-meta { grid-column: 2; text-align: left; }
}
</style>
