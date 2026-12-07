<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'

import { getApiErrorMessage } from '../../../shared/api/errors'
import { UiChart, UiChartFilter, UiCollapse, UiLoadError } from '../../../shared/components'
import { useChartFilter } from '../../../shared/utils/chartFilter'
import { periodResets, periodWords, todayIsoLocal } from '../../../shared/utils/periods'
import { getCharts } from '../api/dashboardApi'
import type { ChartGroup, ChartSeries, ChartSource, DashboardCharts } from '../types/dashboard'

/**
 * Una gráfica del tablero en su propia tarjeta, con su propio filtro: por día, semana, mes o año y el rango
 * «desde – hasta». El filtro se recuerda en este navegador para cada gráfica.
 */
const props = withDefaults(
  defineProps<{
    title: string
    description?: string
    source: ChartSource
    pick: (charts: DashboardCharts) => ChartSeries[] | null
    unit: string
    unitSingular?: string
    decimals?: number
    kind?: 'bar' | 'line'
    tone?: 'default' | 'cheese' | 'goat' | 'cattle'
    storageKey: string
    defaultOpen?: boolean
    defaultGroup?: ChartGroup
    /** Resumen que se ve con la tarjeta cerrada; por omisión, el total del rango. */
    summarize?: (series: ChartSeries[], charts: DashboardCharts) => string
  }>(),
  { decimals: 1, kind: 'bar', tone: 'default', defaultOpen: true, defaultGroup: 'week' },
)

defineSlots<{ extra?: (props: { charts: DashboardCharts }) => unknown }>()

const filter = useChartFilter(props.storageKey, props.defaultGroup)
const charts = ref<DashboardCharts | null>(null)
const error = ref('')
const loading = ref(false)
let request = 0

async function load(): Promise<void> {
  const { group, from, to } = filter.value
  if (from && to && from > to) {
    error.value = 'La fecha «desde» debe ir antes de «hasta».'
    return
  }
  const mine = ++request
  error.value = ''
  loading.value = true
  try {
    const result = await getCharts(group, props.source, from || null, to || null)
    if (mine === request) charts.value = result
  } catch (cause) {
    if (mine === request) error.value = getApiErrorMessage(cause)
  } finally {
    if (mine === request) loading.value = false
  }
}
onMounted(load)

const custom = computed(() => Boolean(filter.value.from || filter.value.to))
const today = todayIsoLocal()
const day = (iso: string) => new Date(`${iso}T12:00:00`).toLocaleDateString('es-MX', { day: 'numeric', month: 'short', year: 'numeric' })
const rangeText = computed(() => (charts.value ? `Del ${day(charts.value.from)} al ${day(charts.value.to)}` : ''))
const series = computed(() => (charts.value ? props.pick(charts.value) : null))
const number = (value: number) => value.toLocaleString('es-MX', { maximumFractionDigits: props.decimals })
const summary = computed(() => {
  if (!charts.value || !series.value) return ''
  if (props.summarize) return props.summarize(series.value, charts.value)
  const total = series.value.reduce((sum, serie) => sum + serie.values.reduce((a, b) => a + b, 0), 0)
  return `${number(total)} ${total === 1 && props.unitSingular ? props.unitSingular : props.unit} · ${custom.value ? rangeText.value.toLowerCase() : periodResets[filter.value.group].toLowerCase()}`
})
const partialText = computed(() => {
  const data = charts.value
  if (!data?.partialLast || data.to >= today) return undefined
  return `El último periodo (${data.labels[data.labels.length - 1]}) solo cuenta hasta el ${day(data.to)}: se ve más tenue y no cuenta en el promedio.`
})
</script>

<template>
  <UiCollapse :title="title" :summary="summary" :default-open="defaultOpen" :storage-key="`grafica-${storageKey}`" :tone="tone">
    <p v-if="description" class="dc-description">{{ description }}</p>

    <UiChartFilter
      v-model:group="filter.group"
      v-model:from="filter.from"
      v-model:to="filter.to"
      :title="title"
      :shown-from="charts?.from"
      :shown-to="charts?.to"
      @change="load"
    />

    <UiLoadError v-if="error" :message="error" @retry="load" />
    <p v-else-if="!charts" aria-busy="true">Cargando…</p>
    <div v-else :class="{ 'dc-loading': loading }" :aria-busy="loading">
      <p class="dc-range-text">
        {{ rangeText }}
        <template v-if="charts.partialFirst"> · el primer periodo empieza a la mitad</template>
      </p>
      <p v-if="!series" class="dc-range-text">Tu rol no incluye estos datos.</p>
      <UiChart
        v-else
        :title="title"
        hide-title
        :kind="kind"
        :labels="charts.labels"
        :series="series"
        :unit="unit"
        :unit-singular="unitSingular"
        :decimals="decimals"
        :period-word="periodWords[filter.group]"
        :partial-last="charts.partialLast"
        :partial-text="partialText"
      />
      <slot name="extra" :charts="charts" />
    </div>
  </UiCollapse>
</template>

<style scoped>
.dc-description { margin: 0 0 12px; color: var(--color-text-secondary); font-size: 0.9rem; }
.dc-range-text { margin: 0 0 8px; font-size: 0.86rem; color: var(--color-text-secondary); }
.dc-loading { opacity: 0.6; }
</style>
