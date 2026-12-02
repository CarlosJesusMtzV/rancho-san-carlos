<script setup lang="ts">
import { computed, ref } from 'vue'

import { UiChip, UiField } from '../../../shared/components'
import type { AnimalSummary, BreedItem } from '../../herd'

/** Elige a la madre: buscador por arete o nombre, filtro por especie y raza. Las crías (becerras y cabritas) no aparecen. */
const props = defineProps<{ females: AnimalSummary[]; breeds: BreedItem[] }>()
const selected = defineModel<string>({ required: true })

const youngStages = ['calf', 'kid']
const search = ref('')
const species = ref<0 | 1 | 2>(0)
const breedId = ref('')

const adults = computed(() => props.females.filter((animal) => !youngStages.includes(animal.productionStage ?? '')))
const breedOptions = computed(() => [
  { value: '', label: 'Todas las razas' },
  ...props.breeds
    .filter((breed) => species.value === 0 || breed.speciesId === species.value)
    .filter((breed) => adults.value.some((animal) => animal.breedName === breed.name && animal.speciesId === breed.speciesId))
    .map((breed) => ({ value: String(breed.id), label: species.value === 0 ? `${breed.name} (${breed.speciesId === 1 ? 'vaca' : 'chiva'})` : breed.name })),
])
const breed = computed(() => props.breeds.find((item) => String(item.id) === breedId.value) ?? null)
const term = computed(() => search.value.trim().toUpperCase())
const visible = computed(() =>
  adults.value.filter(
    (animal) =>
      (species.value === 0 || animal.speciesId === species.value) &&
      (!breed.value || (animal.breedName === breed.value.name && animal.speciesId === breed.value.speciesId)) &&
      (!term.value ||
        animal.visualTag.toUpperCase().includes(term.value) ||
        (animal.officialTag ?? '').includes(term.value) ||
        (animal.name ?? '').toUpperCase().includes(term.value)),
  ),
)
const chosen = computed(() => props.females.find((animal) => String(animal.id) === selected.value) ?? null)
const LIMIT = 60

function setSpecies(value: 0 | 1 | 2): void {
  species.value = value
  if (breed.value && value && breed.value.speciesId !== value) breedId.value = ''
}

const label = (animal: AnimalSummary) => (animal.name ? `${animal.visualTag} - ${animal.name}` : animal.visualTag)
</script>

<template>
  <div class="dp">
    <p class="dp-chosen" aria-live="polite">
      <template v-if="chosen">
        Madre: <strong>{{ label(chosen) }}</strong>
        <span class="panel-muted"> · {{ chosen.speciesId === 1 ? 'Vaca' : 'Chiva' }} {{ chosen.breedName }}</span>
        <button type="button" class="dp-link" @click="selected = ''">Cambiar</button>
      </template>
      <span v-else class="panel-muted">Busca y elige a la madre.</span>
    </p>

    <template v-if="!chosen">
      <div class="dp-tools">
        <UiField v-model="search" label="Buscar madre" type="search" autocomplete="off" placeholder="Arete o nombre, ej. 5057 o Canela" />
        <div class="panel-chips" role="group" aria-label="Especie">
          <UiChip :pressed="species === 0" @click="setSpecies(0)">Todas</UiChip>
          <UiChip :pressed="species === 1" @click="setSpecies(1)">Vacas</UiChip>
          <UiChip :pressed="species === 2" @click="setSpecies(2)">Chivas</UiChip>
        </div>
        <UiField v-model="breedId" as="select" label="Raza" :options="breedOptions" />
      </div>
      <p class="panel-muted dp-count">{{ visible.length }} hembra{{ visible.length === 1 ? '' : 's' }}{{ visible.length > LIMIT ? `; se muestran ${LIMIT}, afina la búsqueda` : '' }}</p>
      <ul class="dp-list" role="radiogroup" aria-label="Madre">
        <li v-for="animal in visible.slice(0, LIMIT)" :key="animal.id">
          <label class="dp-row">
            <input v-model="selected" type="radio" name="dam" :value="String(animal.id)" />
            <span class="dp-tag">{{ animal.visualTag }}</span>
            <span class="dp-name">{{ animal.name ?? '' }}</span>
            <span class="dp-meta">{{ animal.speciesId === 1 ? 'Vaca' : 'Chiva' }} · {{ animal.breedName }}</span>
          </label>
        </li>
        <li v-if="visible.length === 0" class="dp-none panel-muted">Ninguna hembra coincide.</li>
      </ul>
    </template>
  </div>
</template>

<style scoped>
.dp { display: grid; gap: 12px; grid-column: 1 / -1; }
.dp-chosen { display: flex; flex-wrap: wrap; align-items: center; gap: 4px 8px; margin: 0; }
.dp-link { min-height: 32px; margin-left: 8px; padding: 0; border: 0; background: none; color: var(--color-text-primary); font: inherit; text-decoration: underline; text-underline-offset: 3px; cursor: pointer; }
.dp-tools { display: flex; flex-wrap: wrap; align-items: end; gap: 12px 16px; }
.dp-tools :deep(.field) { margin-bottom: 0; }
.dp-tools > :first-child { flex: 1 1 220px; }
.dp-count { margin: 0; }
.dp-list { max-height: 300px; overflow-y: auto; margin: 0; padding: 0; list-style: none; border: 1px solid var(--color-border); border-radius: 8px; }
.dp-row {
  display: grid;
  grid-template-columns: auto minmax(96px, auto) minmax(0, 1fr) auto;
  align-items: center;
  gap: 12px;
  min-height: 44px;
  padding: 6px 14px;
  border-bottom: 1px solid var(--color-border-light);
  cursor: pointer;
}
.dp-list li:last-child .dp-row { border-bottom: 0; }
.dp-row:hover { background: var(--color-bg-light); }
.dp-row input { width: 18px; height: 18px; accent-color: var(--color-primary); }
.dp-tag { font-weight: 600; font-variant-numeric: tabular-nums; }
.dp-name { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.dp-meta { font-size: 0.85rem; color: var(--color-text-muted); text-align: right; }
.dp-none { padding: 12px 14px; }
@media (max-width: 600px) {
  .dp-row { grid-template-columns: auto minmax(0, 1fr); row-gap: 2px; }
  .dp-name, .dp-meta { grid-column: 2; text-align: left; }
}
</style>
