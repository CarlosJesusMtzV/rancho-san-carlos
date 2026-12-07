<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { RouterLink } from 'vue-router'

import { getApiErrorMessage } from '../../../shared/api/errors'
import { can } from '../../../shared/auth/session'
import { UiBasePage, UiCard, UiChart, UiChartFilter, UiCollapse, UiLoadError, UiMetric, UiTable } from '../../../shared/components'
import { useChartFilter } from '../../../shared/utils/chartFilter'
import { makePeriods, periodIndex, periodResets, periodWords, todayIsoLocal } from '../../../shared/utils/periods'
import { formatDate, formatMoney } from '../../../shared/utils/format'
import { listVisits } from '../api/healthApi'
import type { VetVisitSummary } from '../types/health'

const visits = ref<VetVisitSummary[] | null>(null)
const error = ref('')

const totalPaid = computed(() => (visits.value ?? []).reduce((sum, visit) => sum + (visit.total ?? 0), 0))
const totalMedication = computed(() => (visits.value ?? []).reduce((sum, visit) => sum + (visit.medicationCost ?? 0), 0))

// Gráfica: visitas por periodo, por veterinario (los 3 que más vienen y «Otros»), con su propio filtro.
const filter = useChartFilter('visitas', 'month')
const range = computed(() => {
  try {
    return makePeriods(filter.value.group, filter.value.from, filter.value.to)
  } catch {
    return null
  }
})
const rangeError = computed(() => (range.value ? '' : 'Revisa las fechas: «desde» va antes de «hasta» y el rango no puede ser tan largo.'))
const chartSeries = computed(() => {
  const current = range.value
  if (!current) return []
  const list = (visits.value ?? []).filter((visit) => periodIndex(current, visit.visitDate) >= 0)
  const counts = new Map<string, number>()
  for (const visit of list) counts.set(visit.vetName, (counts.get(visit.vetName) ?? 0) + 1)
  const top = [...counts.entries()].sort((a, b) => b[1] - a[1]).map(([name]) => name)
  const named = top.slice(0, 3)
  const values = (match: (name: string) => boolean) => {
    const result = current.periods.map(() => 0)
    for (const visit of list) if (match(visit.vetName)) result[periodIndex(current, visit.visitDate)]! += 1
    return result
  }
  const series = named.map((name) => ({ key: name, label: name, values: values((vet) => vet === name) }))
  if (top.length > 3) series.push({ key: 'otros', label: 'Otros', values: values((vet) => !named.includes(vet)) })
  return series
})
const today = todayIsoLocal()
const chartSummary = computed(() => {
  const total = chartSeries.value.reduce((sum, serie) => sum + serie.values.reduce((a, b) => a + b, 0), 0)
  const first = chartSeries.value[0]
  const when = filter.value.from || filter.value.to ? 'en el rango elegido' : periodResets[filter.value.group].toLowerCase()
  return total ? `${total} visita${total === 1 ? '' : 's'} · ${when}${first ? ` · la mayoría de ${first.label}` : ''}` : `Sin visitas · ${when}`
})

const columns = [
  { key: 'visitDate' as const, label: 'Fecha' },
  { key: 'vetName' as const, label: 'Veterinario' },
  { key: 'animalCount' as const, label: 'Animales' },
  // Los pagos al veterinario solo los ven los administradores.
  ...(can('payments.view')
    ? [
        { key: 'serviceFee' as const, label: 'Honorarios' },
        { key: 'medicationCost' as const, label: 'Medicamentos' },
        { key: 'total' as const, label: 'Total' },
      ]
    : []),
]

async function load(): Promise<void> {
  error.value = ''
  try {
    visits.value = await listVisits()
  } catch (cause) {
    error.value = getApiErrorMessage(cause)
  }
}

onMounted(load)
</script>

<template>
  <UiBasePage fluid title="Visitas del veterinario" description="Cada visita registra lo que se le pagó: honorarios y medicamentos que surtió.">
    <template #actions>
      <div class="panel-toolbar">
        <RouterLink class="btn secondary" :to="{ name: 'health' }">Volver a sanidad</RouterLink>
        <RouterLink v-if="can('health.write')" class="btn" :to="{ name: 'health-visit-new' }">Registrar visita</RouterLink>
      </div>
    </template>

    <div class="stack">
      <UiLoadError v-if="error" :message="error" @retry="load" />
      <p v-else-if="!visits" aria-busy="true">Cargando…</p>
      <template v-else>
        <div v-if="can('payments.view')" class="panel-metrics">
          <UiCard metric><UiMetric label="Pagado al veterinario" :value="formatMoney(totalPaid)" :description="`${visits.length} visita${visits.length === 1 ? '' : 's'}`" /></UiCard>
          <UiCard metric><UiMetric label="De eso, medicamentos" :value="formatMoney(totalMedication)" /></UiCard>
        </div>
        <UiCollapse title="Cuántas veces vino" :summary="chartSummary" :default-open="false" storage-key="visitas-grafica">
          <UiChartFilter
            v-model:group="filter.group"
            v-model:from="filter.from"
            v-model:to="filter.to"
            title="Visitas del veterinario"
            :shown-from="range?.from"
            :shown-to="range?.to"
          />
          <p v-if="rangeError" class="panel-muted">{{ rangeError }}</p>
          <UiChart
            v-else-if="range"
            title="Visitas del veterinario"
            hide-title
            :labels="range.periods.map((period) => period.label)"
            :series="chartSeries"
            unit="visitas"
            unit-singular="visita"
            :decimals="0"
            :period-word="periodWords[filter.group]"
            :partial-last="range.partialLast"
            :partial-text="range.to < today ? `El último periodo solo cuenta hasta el ${formatDate(range.to)}.` : undefined"
          />
        </UiCollapse>
        <UiCard title="Visitas">
          <p v-if="visits.length === 0" class="panel-muted">Aún no hay visitas registradas.</p>
          <UiTable v-else label="Visitas del veterinario" :columns="columns" :rows="visits">
            <template #cell-visitDate="{ row }">
              <RouterLink class="panel-link" :to="{ name: 'health-visit', params: { id: row.id } }">{{ formatDate(row.visitDate) }}</RouterLink>
            </template>
            <template #cell-serviceFee="{ row }">{{ formatMoney(row.serviceFee) }}</template>
            <template #cell-medicationCost="{ row }">{{ formatMoney(row.medicationCost) }}</template>
            <template #cell-total="{ row }"><strong>{{ formatMoney(row.total) }}</strong></template>
          </UiTable>
        </UiCard>
      </template>
    </div>
  </UiBasePage>
</template>
