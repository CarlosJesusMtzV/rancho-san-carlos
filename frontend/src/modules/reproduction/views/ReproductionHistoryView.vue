<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { RouterLink, useRoute, useRouter } from 'vue-router'

import { getApiErrorMessage } from '../../../shared/api/errors'
import { can } from '../../../shared/auth/session'
import { UiBasePage, UiButton, UiCard, UiChart, UiChartFilter, UiChip, UiCollapse, UiField, UiLoadError, UiTable, UiToast } from '../../../shared/components'
import { useChartFilter } from '../../../shared/utils/chartFilter'
import { makePeriods, periodIndex, periodResets, periodWords, todayIsoLocal } from '../../../shared/utils/periods'
import { formatDate } from '../../../shared/utils/format'
import { getHerdCatalog, type BreedItem } from '../../herd'
import { listBirths } from '../api/reproductionApi'
import type { BirthItem } from '../types/reproduction'

const route = useRoute()
const router = useRouter()
const toast = ref<InstanceType<typeof UiToast> | null>(null)

const births = ref<BirthItem[] | null>(null)
const breeds = ref<BreedItem[]>([])
const error = ref('')

// Filtros en la URL para poder compartir o volver: ?hembra= (madre exacta), ?q=, ?especie=, ?raza=, ?desde=, ?hasta=.
const queryText = (key: string) => (typeof route.query[key] === 'string' ? (route.query[key] as string) : '')
const femaleId = computed(() => {
  const value = Number(route.query.hembra)
  return value > 0 ? value : undefined
})
const species = computed<0 | 1 | 2>(() => (queryText('especie') === '1' ? 1 : queryText('especie') === '2' ? 2 : 0))
const breedId = computed(() => Number(queryText('raza')) || undefined)
const search = ref(queryText('q'))
const from = computed(() => queryText('desde'))
const to = computed(() => queryText('hasta'))

const breedOptions = computed(() => [
  { value: '', label: 'Todas las razas' },
  ...breeds.value
    .filter((breed) => species.value === 0 || breed.speciesId === species.value)
    .map((breed) => ({ value: String(breed.id), label: species.value === 0 ? `${breed.name} (${breed.speciesId === 1 ? 'vaca' : 'chiva'})` : breed.name })),
])
const femaleLabel = computed(() => {
  const first = births.value?.[0]
  return femaleId.value && first ? (first.damName ? `${first.damTag} - ${first.damName}` : first.damTag) : ''
})
const filtered = computed(() => !!(femaleId.value || search.value.trim() || species.value || breedId.value || from.value || to.value))

const birthColumns = [
  { key: 'birthDate' as const, label: 'Parto' },
  { key: 'damTag' as const, label: 'Madre (arete - nombre)' },
  { key: 'speciesId' as const, label: 'Especie' },
  { key: 'damBreedName' as const, label: 'Raza' },
  { key: 'sireTag' as const, label: 'Padre' },
  { key: 'offspring' as const, label: 'Crías vivas' },
  { key: 'stillbornCount' as const, label: 'Muertas' },
  { key: 'complications' as const, label: 'Complicaciones' },
]

async function load(): Promise<void> {
  error.value = ''
  try {
    births.value = await listBirths({
      damId: femaleId.value,
      q: queryText('q') || undefined,
      speciesId: species.value || undefined,
      breedId: breedId.value,
      from: from.value || undefined,
      to: to.value || undefined,
    })
  } catch (cause) {
    error.value = getApiErrorMessage(cause)
  }
}

function setQuery(changes: Record<string, string | undefined>): void {
  const next: Record<string, string> = {}
  for (const [key, value] of Object.entries({ ...route.query, ...changes })) {
    if (typeof value === 'string' && value && key !== 'guardado') next[key] = value
  }
  void router.replace({ query: next })
}

function setSpecies(value: 0 | 1 | 2): void {
  const breed = breeds.value.find((item) => item.id === breedId.value)
  setQuery({ especie: value ? String(value) : undefined, raza: breed && value && breed.speciesId !== value ? undefined : queryText('raza') || undefined })
}

function clearFilters(): void {
  search.value = ''
  void router.replace({ query: {} })
}

// La búsqueda espera a que se deje de escribir.
let timer: ReturnType<typeof setTimeout> | undefined
watch(search, (value) => {
  clearTimeout(timer)
  timer = setTimeout(() => setQuery({ q: value.trim() || undefined, hembra: undefined }), 300)
})

watch(() => route.query, () => {
  birthsPage.value = 1
  void load()
})

// Partos de 15 en 15.
const PAGE = 15
const birthsPage = ref(1)
const birthPages = computed(() => Math.max(1, Math.ceil((births.value?.length ?? 0) / PAGE)))
const pagedBirths = computed(() => (births.value ?? []).slice((birthsPage.value - 1) * PAGE, birthsPage.value * PAGE))

// Gráfica: crías nacidas por periodo y por especie, con su propio filtro (día, semana, mes o año y rango);
// también sigue los filtros de la lista (madre, especie, raza y fechas).
const monthNames = ['enero', 'febrero', 'marzo', 'abril', 'mayo', 'junio', 'julio', 'agosto', 'septiembre', 'octubre', 'noviembre', 'diciembre']
const chartFilter = useChartFilter('partos-historial', 'month')
const today = todayIsoLocal()
const chartRange = computed(() => {
  try {
    return makePeriods(chartFilter.value.group, chartFilter.value.from, chartFilter.value.to)
  } catch {
    return null
  }
})
const birthSeries = computed(() => {
  const range = chartRange.value
  if (!range) return []
  const count = (speciesId: 1 | 2) => {
    const values = range.periods.map(() => 0)
    for (const birth of births.value ?? []) {
      const index = birth.speciesId === speciesId ? periodIndex(range, birth.birthDate) : -1
      if (index >= 0) values[index]! += birth.offspringCount
    }
    return values
  }
  return [
    ...(species.value !== 1 ? [{ key: 'goats', label: 'Cabritos', values: count(2) }] : []),
    ...(species.value !== 2 ? [{ key: 'cattle', label: 'Becerros', values: count(1) }] : []),
  ]
})
// Temporada: los meses del rango con más partos (aunque la gráfica se agrupe por semana o por año).
const seasonSummary = computed(() => {
  const range = chartRange.value
  if (!range) return 'Revisa las fechas de la gráfica'
  const byMonth = new Map<number, number>()
  let all = 0
  for (const birth of births.value ?? []) {
    if (periodIndex(range, birth.birthDate) < 0 || (species.value && birth.speciesId !== species.value)) continue
    const month = Number(birth.birthDate.slice(5, 7)) - 1
    byMonth.set(month, (byMonth.get(month) ?? 0) + birth.offspringCount)
    all += birth.offspringCount
  }
  const when = chartFilter.value.from || chartFilter.value.to ? 'en el rango elegido' : periodResets[chartFilter.value.group].toLowerCase()
  if (!all) return `Sin partos · ${when}`
  const best = [...byMonth.entries()].sort((a, b) => b[1] - a[1]).slice(0, 3).map(([month]) => monthNames[month])
  return `${all} crías · ${when} · más partos en ${best.join(', ')}`
})

onMounted(async () => {
  await load()
  if (queryText('guardado')) {
    toast.value?.show(queryText('guardado'))
    setQuery({})
  }
  try {
    breeds.value = (await getHerdCatalog()).breeds
  } catch {
    // Sin el catálogo, el filtro de raza solo muestra «Todas».
  }
})
</script>

<template>
  <UiBasePage fluid title="Partos" :description="femaleLabel ? `Partos de ${femaleLabel}.` : 'Partos registrados, del más reciente al más antiguo. Cada cría viva queda dada de alta en el hato.'">
    <template #actions>
      <div class="panel-toolbar">
        <RouterLink v-if="femaleId" class="btn secondary" :to="`/panel/hato/${femaleId}`">Ficha de la hembra</RouterLink>
        <RouterLink v-if="can('repro.write')" class="btn" :to="{ name: 'birth-new', query: femaleId ? { madre: femaleId } : {} }">Registrar parto</RouterLink>
      </div>
    </template>

    <div class="stack">
      <div class="rp-filters">
        <UiField v-model="search" label="Buscar madre" type="search" autocomplete="off" placeholder="Arete o nombre, ej. 5057 o Canela" />
        <div class="panel-chips" role="group" aria-label="Especie de la madre">
          <UiChip :pressed="species === 0" @click="setSpecies(0)">Todas</UiChip>
          <UiChip :pressed="species === 1" @click="setSpecies(1)">Vacas</UiChip>
          <UiChip :pressed="species === 2" @click="setSpecies(2)">Chivas</UiChip>
        </div>
        <UiField as="select" label="Raza de la madre" :options="breedOptions" :model-value="breedId ? String(breedId) : ''" @update:model-value="setQuery({ raza: $event || undefined })" />
        <UiField label="Desde" type="date" :model-value="from" @update:model-value="setQuery({ desde: $event || undefined })" />
        <UiField label="Hasta" type="date" :model-value="to" @update:model-value="setQuery({ hasta: $event || undefined })" />
        <button v-if="filtered" type="button" class="rp-clear" @click="clearFilters">Quitar filtros</button>
      </div>

      <UiLoadError v-if="error" :message="error" @retry="load" />
      <p v-else-if="!births" aria-busy="true">Cargando…</p>
      <UiCollapse v-if="births && births.length" title="Partos por temporada" :summary="seasonSummary" :default-open="false" storage-key="partos-grafica" tone="goat">
        <UiChartFilter
          v-model:group="chartFilter.group"
          v-model:from="chartFilter.from"
          v-model:to="chartFilter.to"
          title="Crías nacidas"
          :shown-from="chartRange?.from"
          :shown-to="chartRange?.to"
        />
        <p v-if="!chartRange" class="panel-muted">Revisa las fechas: «desde» va antes de «hasta» y el rango no puede ser tan largo.</p>
        <UiChart
          v-else
          title="Crías nacidas"
          hide-title
          :labels="chartRange.periods.map((period) => period.label)"
          :series="birthSeries"
          unit="crías"
          unit-singular="cría"
          :decimals="0"
          :period-word="periodWords[chartFilter.group]"
          :partial-last="chartRange.partialLast"
          :partial-text="chartRange.to < today ? `El último periodo solo cuenta hasta el ${formatDate(chartRange.to)}.` : undefined"
        />
      </UiCollapse>
      <UiCard v-if="births && !error" title="Partos" :description="`${births.length} registrado${births.length === 1 ? '' : 's'}`">
        <p v-if="births.length === 0" class="panel-muted">{{ filtered ? 'Ningún parto coincide con los filtros.' : 'Sin partos registrados.' }}</p>
        <UiTable v-else label="Partos" :columns="birthColumns" :rows="pagedBirths">
          <template #cell-birthDate="{ row }">{{ formatDate(row.birthDate) }}</template>
          <template #cell-damTag="{ row }">
            <RouterLink class="panel-link" :to="`/panel/hato/${row.damId}`">{{ row.damTag }}</RouterLink><template v-if="row.damName"> - {{ row.damName }}</template>
          </template>
          <template #cell-speciesId="{ row }">{{ row.speciesId === 1 ? 'Vaca' : 'Chiva' }}</template>
          <template #cell-damBreedName="{ row }">{{ row.damBreedName ?? '—' }}</template>
          <template #cell-sireTag="{ row }">
            <RouterLink v-if="row.sireId" class="panel-link" :to="`/panel/hato/${row.sireId}`">{{ row.sireTag }}{{ row.sireName ? ` - ${row.sireName}` : '' }}</RouterLink>
            <span v-else class="panel-muted">Desconocido</span>
          </template>
          <template #cell-offspring="{ row }">
            <template v-if="row.offspring.length">
              <span v-for="(young, index) in row.offspring" :key="young.animalId">
                {{ index ? ', ' : '' }}<RouterLink class="panel-link" :to="`/panel/hato/${young.animalId}`">{{ young.visualTag }}</RouterLink>
                ({{ young.sex === 'M' ? 'macho' : 'hembra' }}{{ young.birthWeightKg === null ? ', peso por registrar' : `, ${young.birthWeightKg} kg` }})
              </span>
            </template>
            <span v-else class="panel-muted">Ninguna</span>
          </template>
          <template #cell-complications="{ row }"><span :class="{ 'panel-muted': !row.complications }">{{ row.complications ?? 'N/A' }}</span></template>
        </UiTable>
        <nav v-if="birthPages > 1" class="panel-pager" aria-label="Páginas de partos">
          <UiButton variant="secondary" :disabled="birthsPage <= 1" @click="birthsPage--">Anterior</UiButton>
          <span>Página {{ birthsPage }} de {{ birthPages }}</span>
          <UiButton variant="secondary" :disabled="birthsPage >= birthPages" @click="birthsPage++">Siguiente</UiButton>
        </nav>
      </UiCard>
    </div>

    <UiToast ref="toast" />
  </UiBasePage>
</template>

<style scoped>
.rp-filters { display: flex; flex-wrap: wrap; align-items: end; gap: 12px 16px; }
.rp-filters :deep(.field) { margin-bottom: 0; }
.rp-filters > :first-child { flex: 1 1 240px; }
.rp-filters :deep(select) { min-width: 180px; }
.rp-clear { min-height: 44px; padding: 0; border: 0; background: none; color: var(--color-text-primary); font: inherit; text-decoration: underline; text-underline-offset: 3px; cursor: pointer; }
</style>
