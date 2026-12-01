<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { RouterLink, useRoute, useRouter } from 'vue-router'

import { getApiErrorMessage } from '../../../shared/api/errors'
import { can } from '../../../shared/auth/session'
import { UiBasePage, UiCard, UiField, UiLoadError, UiTable, UiToast } from '../../../shared/components'
import { formatDate } from '../../../shared/utils/format'
import { listAnimals, type AnimalSummary } from '../../herd'
import { listBirths } from '../api/reproductionApi'
import type { BirthItem } from '../types/reproduction'

const route = useRoute()
const router = useRouter()
const toast = ref<InstanceType<typeof UiToast> | null>(null)

const births = ref<BirthItem[] | null>(null)
const females = ref<AnimalSummary[]>([])
const error = ref('')

const femaleId = computed(() => {
  const value = Number(route.query.hembra)
  return value > 0 ? value : undefined
})
const femaleTag = computed(() => females.value.find((animal) => animal.id === femaleId.value)?.visualTag)
const femaleOptions = computed(() => [
  { value: '', label: 'Todas' },
  ...females.value.map((animal) => ({ value: String(animal.id), label: animal.name ? `${animal.visualTag} · ${animal.name}` : animal.visualTag })),
])

const birthColumns = [
  { key: 'birthDate' as const, label: 'Parto' },
  { key: 'damTag' as const, label: 'Madre' },
  { key: 'sireTag' as const, label: 'Padre' },
  { key: 'offspring' as const, label: 'Crías vivas' },
  { key: 'stillbornCount' as const, label: 'Muertas' },
  { key: 'complications' as const, label: 'Complicaciones' },
]

async function load(): Promise<void> {
  error.value = ''
  try {
    births.value = await listBirths({ damId: femaleId.value })
  } catch (cause) {
    error.value = getApiErrorMessage(cause)
  }
}

function setFemale(value: string): void {
  void router.replace({ query: value ? { hembra: value } : {} })
}

watch(femaleId, load)

onMounted(async () => {
  await load()
  if (typeof route.query.guardado === 'string' && route.query.guardado) {
    toast.value?.show(route.query.guardado)
    void router.replace({ query: femaleId.value ? { hembra: String(femaleId.value) } : {} })
  }
  try {
    females.value = (await listAnimals({ sex: 'F', status: 'all', pageSize: 200 })).items
  } catch {
    // Sin la lista, el filtro solo muestra «Todas».
  }
})
</script>

<template>
  <UiBasePage fluid title="Partos" :description="femaleTag ? `Partos de ${femaleTag}.` : 'Partos registrados, del más reciente al más antiguo. Cada cría viva queda dada de alta en el hato.'">
    <template #actions>
      <div class="panel-toolbar">
        <RouterLink v-if="femaleId" class="btn secondary" :to="`/panel/hato/${femaleId}`">Ficha de la hembra</RouterLink>
        <RouterLink v-if="can('repro.write')" class="btn" :to="{ name: 'birth-new', query: femaleId ? { madre: femaleId } : {} }">Registrar parto</RouterLink>
      </div>
    </template>

    <div class="stack">
      <div class="panel-filters">
        <UiField as="select" label="Madre" :options="femaleOptions" :model-value="femaleId ? String(femaleId) : ''" @update:model-value="setFemale" />
      </div>

      <UiLoadError v-if="error" :message="error" @retry="load" />
      <p v-else-if="!births" aria-busy="true">Cargando…</p>
      <UiCard v-else title="Partos" :description="`${births.length} registrado${births.length === 1 ? '' : 's'}`">
        <p v-if="births.length === 0" class="panel-muted">Sin partos registrados.</p>
        <UiTable v-else label="Partos" :columns="birthColumns" :rows="births">
          <template #cell-birthDate="{ row }">{{ formatDate(row.birthDate) }}</template>
          <template #cell-damTag="{ row }"><RouterLink class="panel-link" :to="`/panel/hato/${row.damId}`">{{ row.damTag }}</RouterLink></template>
          <template #cell-sireTag="{ row }">
            <RouterLink v-if="row.sireId" class="panel-link" :to="`/panel/hato/${row.sireId}`">{{ row.sireName ?? row.sireTag }}</RouterLink>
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
      </UiCard>
    </div>

    <UiToast ref="toast" />
  </UiBasePage>
</template>
