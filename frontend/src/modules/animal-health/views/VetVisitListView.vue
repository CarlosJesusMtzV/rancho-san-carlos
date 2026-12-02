<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { RouterLink } from 'vue-router'

import { getApiErrorMessage } from '../../../shared/api/errors'
import { can } from '../../../shared/auth/session'
import { UiBasePage, UiCard, UiChart, UiCollapse, UiLoadError, UiMetric, UiTable } from '../../../shared/components'
import { formatDate, formatMoney } from '../../../shared/utils/format'
import { listVisits } from '../api/healthApi'
import type { VetVisitSummary } from '../types/health'

const visits = ref<VetVisitSummary[] | null>(null)
const error = ref('')

const totalPaid = computed(() => (visits.value ?? []).reduce((sum, visit) => sum + (visit.total ?? 0), 0))
const totalMedication = computed(() => (visits.value ?? []).reduce((sum, visit) => sum + (visit.medicationCost ?? 0), 0))

// Gráfica: visitas por mes de los últimos 12 meses, por veterinario (los 3 que más vienen y «Otros»).
const monthNames = ['Ene', 'Feb', 'Mar', 'Abr', 'May', 'Jun', 'Jul', 'Ago', 'Sep', 'Oct', 'Nov', 'Dic']
const months = computed(() => {
  const now = new Date()
  return Array.from({ length: 12 }, (_, i) => {
    const day = new Date(now.getFullYear(), now.getMonth() - 11 + i, 1)
    return { key: `${day.getFullYear()}-${String(day.getMonth() + 1).padStart(2, '0')}`, label: `${monthNames[day.getMonth()]} ${String(day.getFullYear()).slice(2)}` }
  })
})
const chartSeries = computed(() => {
  const list = (visits.value ?? []).filter((visit) => months.value.some((month) => visit.visitDate.startsWith(month.key)))
  const counts = new Map<string, number>()
  for (const visit of list) counts.set(visit.vetName, (counts.get(visit.vetName) ?? 0) + 1)
  const top = [...counts.entries()].sort((a, b) => b[1] - a[1]).map(([name]) => name)
  const named = top.slice(0, 3)
  const series = named.map((name) => ({
    key: name,
    label: name,
    values: months.value.map((month) => list.filter((visit) => visit.vetName === name && visit.visitDate.startsWith(month.key)).length),
  }))
  if (top.length > 3)
    series.push({
      key: 'otros',
      label: 'Otros',
      values: months.value.map((month) => list.filter((visit) => !named.includes(visit.vetName) && visit.visitDate.startsWith(month.key)).length),
    })
  return series
})
const chartSummary = computed(() => {
  const total = chartSeries.value.reduce((sum, serie) => sum + serie.values.reduce((a, b) => a + b, 0), 0)
  const first = chartSeries.value[0]
  return total ? `${total} visitas en 12 meses${first ? ` · la mayoría de ${first.label}` : ''}` : 'Sin visitas en 12 meses'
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
          <UiChart
            title="Visitas del veterinario por mes"
            hide-title
            :labels="months.map((month) => month.label)"
            :series="chartSeries"
            unit="visitas" unit-singular="visita"
            :decimals="0"
            period-word="mes"
            partial-last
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
