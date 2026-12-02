<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'

import { getApiErrorMessage } from '../../../shared/api/errors'
import { UiChart, UiChip, UiCollapse, UiLoadError } from '../../../shared/components'
import { getCharts, type ChartGroup, type DashboardCharts } from '../../home'

// Producción de las tandas por día, semana, mes o año: kilos y piezas (canasta anotada; panela 1 kg por pieza).
const group = ref<ChartGroup>('week')
const charts = ref<DashboardCharts | null>(null)
const error = ref('')
const loading = ref(false)
const labels: Record<ChartGroup, string> = { day: 'Por día', week: 'Por semana', month: 'Por mes', year: 'Por año' }
const periodWord = computed(() => ({ day: 'día', week: 'semana', month: 'mes', year: 'año' })[group.value])

async function load(): Promise<void> {
  error.value = ''
  loading.value = true
  try {
    charts.value = await getCharts(group.value, 'cheese')
  } catch (cause) {
    error.value = getApiErrorMessage(cause)
  } finally {
    loading.value = false
  }
}
onMounted(load)
watch(group, load)

const total = (key: string, list: { key: string; values: number[] }[] | null | undefined) =>
  (list ?? []).find((serie) => serie.key === key)?.values.reduce((a, b) => a + b, 0) ?? 0
const number = (value: number, digits = 1) => value.toLocaleString('es-MX', { maximumFractionDigits: digits })
const summary = computed(() => {
  if (!charts.value) return 'Kilos y piezas de canasta y panela'
  const canKg = total('QSO-CAN', charts.value.batches)
  const canPz = total('QSO-CAN', charts.value.batchPieces)
  const panPz = total('QSO-PAN', charts.value.batchPieces)
  const perPiece = canPz ? ` (${number(canKg / canPz, 2)} kg por pieza)` : ''
  return `Canasta ${number(canKg, 0)} kg en ${number(canPz, 0)} piezas${perPiece} · panela ${number(panPz, 0)} piezas`
})
</script>

<template>
  <UiCollapse title="Producción" :summary="summary" storage-key="queseria-produccion" tone="cheese">
    <div class="pc-head">
      <p class="panel-muted">Lo que salió de las tandas. Panela: cada pieza es 1 kg. El asadero no se produce: se compra en piezas de medio kilo.</p>
      <div class="panel-chips" role="group" aria-label="Agrupar">
        <UiChip v-for="(label, key) in labels" :key="key" :pressed="group === key" @click="group = key">{{ label }}</UiChip>
      </div>
    </div>
    <UiLoadError v-if="error" :message="error" @retry="load" />
    <p v-else-if="!charts" aria-busy="true">Cargando…</p>
    <div v-else class="pc-grid" :class="{ 'is-loading': loading }">
      <article v-if="charts.batches" class="pc-chart">
        <h3>Kilos producidos</h3>
        <UiChart title="Kilos producidos" hide-title :labels="charts.labels" :series="charts.batches" unit="kg" :period-word="periodWord" :partial-last="group !== 'day'" />
      </article>
      <article v-if="charts.batchPieces" class="pc-chart">
        <h3>Piezas producidas</h3>
        <UiChart
          title="Piezas producidas"
          hide-title
          :labels="charts.labels"
          :series="charts.batchPieces"
          unit="piezas"
          unit-singular="pieza"
          :decimals="0"
          :period-word="periodWord"
          :partial-last="group !== 'day'"
        />
      </article>
    </div>
  </UiCollapse>
</template>

<style scoped>
.pc-head { display: flex; flex-wrap: wrap; justify-content: space-between; align-items: center; gap: 8px 16px; margin-bottom: 12px; }
.pc-head p { margin: 0; flex: 1 1 280px; }
.pc-grid { display: grid; gap: 16px; grid-template-columns: repeat(auto-fill, minmax(min(100%, 460px), 1fr)); }
.pc-chart { min-width: 0; padding: 16px; border: 1px solid var(--color-border-light); border-radius: 12px; }
.pc-chart h3 { margin: 0 0 10px; font-size: 0.98rem; }
.is-loading { opacity: 0.6; }
</style>
