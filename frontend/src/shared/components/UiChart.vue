<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, useId, watch } from 'vue'

import UiPager from './UiPager.vue'

/**
 * Gráfica SVG de barras agrupadas o líneas (con área), una sola escala. Colores por posición fija (--chart-1…4),
 * leyenda con total por serie, cifras clave (total, promedio y máximo), línea de promedio en series solas,
 * valores sobre las barras cuando caben, tooltip al pasar el cursor o tocar, y tabla con los mismos datos.
 */
export interface ChartSeriesInput {
  key: string
  label: string
  values: number[]
}

const props = withDefaults(
  defineProps<{
    title: string
    labels: string[]
    series: ChartSeriesInput[]
    kind?: 'bar' | 'line'
    unit?: string
    /** Unidad en singular para el valor 1 (visita, cría). */
    unitSingular?: string
    height?: number
    decimals?: number
    /** Oculta el título (cuando ya lo muestra la tarjeta); sigue disponible para lectores de pantalla. */
    hideTitle?: boolean
    /** Palabra para «promedio por …» (día, semana, mes). */
    periodWord?: string
    /** El último periodo va en curso: se dibuja más tenue y no cuenta para el promedio. */
    partialLast?: boolean
    /** Texto de la nota del último periodo incompleto (por omisión: «va en curso»). */
    partialText?: string
  }>(),
  { kind: 'bar', unit: '', height: 240, decimals: 1, hideTitle: false, periodWord: 'periodo', partialLast: false },
)

const id = useId()

// «Ver tabla»: de 20 en 20 periodos; vuelve a la primera página si cambian los periodos.
const tablePage = ref(1)
const tableIndexes = computed(() => {
  const start = (tablePage.value - 1) * 20
  return Array.from({ length: Math.max(0, Math.min(20, props.labels.length - start)) }, (_, i) => start + i)
})
watch(
  () => props.labels.length,
  () => (tablePage.value = 1),
)
const box = ref<HTMLDivElement | null>(null)
const width = ref(600)
const hover = ref<number | null>(null)
let observer: ResizeObserver | null = null
onMounted(() => {
  if (!box.value) return
  width.value = box.value.clientWidth || 600
  observer = new ResizeObserver(([entry]) => {
    if (entry && entry.contentRect.width > 0) width.value = Math.max(240, Math.round(entry.contentRect.width))
  })
  observer.observe(box.value)
})
onBeforeUnmount(() => observer?.disconnect())

const pad = { top: 22, right: 16, bottom: 28, left: 48 }
const plotW = computed(() => width.value - pad.left - pad.right)
const plotH = computed(() => props.height - pad.top - pad.bottom)
const n = computed(() => props.labels.length)
const step = computed(() => plotW.value / Math.max(1, n.value))

const format = (value: number, digits = props.decimals) => value.toLocaleString('es-MX', { maximumFractionDigits: digits })
const withUnit = (value: number) => {
  if (!props.unit) return format(value)
  return `${format(value)} ${value === 1 && props.unitSingular ? props.unitSingular : props.unit}`
}
const short = (value: number) => (value >= 10000 ? `${format(value / 1000, 1)} mil` : format(value, value >= 100 ? 0 : props.decimals))

// Escala con 4 marcas redondas.
const ticks = computed(() => {
  const max = Math.max(0, ...props.series.flatMap((serie) => serie.values))
  if (max === 0) return [0, 1]
  const raw = max / 4
  const magnitude = 10 ** Math.floor(Math.log10(raw))
  const steps = props.decimals === 0 || magnitude < 1 ? [1, 2, 5, 10] : [1, 2, 2.5, 5, 10]
  const nice = Math.max(props.decimals === 0 ? 1 : 0, steps.map((m) => m * magnitude).find((m) => m >= raw) ?? raw)
  return Array.from({ length: Math.ceil(max / nice) + 1 }, (_, i) => i * nice)
})
const top = computed(() => ticks.value[ticks.value.length - 1] || 1)
const baseY = computed(() => pad.top + plotH.value)
const y = (value: number) => pad.top + plotH.value - (value / top.value) * plotH.value

const groupW = computed(() => Math.min(step.value * 0.78, 22 * props.series.length + 8))
const barW = computed(() => Math.max(2, (groupW.value - 2 * (props.series.length - 1)) / props.series.length))
const barX = (index: number, serie: number) => pad.left + step.value * index + (step.value - groupW.value) / 2 + serie * (barW.value + 2)
const centerX = (index: number) => pad.left + step.value * index + step.value / 2

function barPath(x: number, value: number): string {
  const h = Math.max(0, baseY.value - y(value))
  if (h === 0) return ''
  const y0 = baseY.value
  const r = Math.min(4, barW.value / 2, h)
  return `M${x},${y0} V${y0 - h + r} Q${x},${y0 - h} ${x + r},${y0 - h} H${x + barW.value - r} Q${x + barW.value},${y0 - h} ${x + barW.value},${y0 - h + r} V${y0} Z`
}

const linePath = (values: number[]) => values.map((value, index) => `${index ? 'L' : 'M'}${centerX(index)},${y(value)}`).join(' ')
const areaPath = (values: number[]) =>
  values.length ? `${linePath(values)} L${centerX(values.length - 1)},${baseY.value} L${centerX(0)},${baseY.value} Z` : ''

// Etiquetas del eje x sin encimarse.
const labelEvery = computed(() => Math.max(1, Math.ceil(46 / step.value)))
// Valores sobre las barras: solo con una serie y si hay espacio.
const showBarValues = computed(() => props.kind === 'bar' && props.series.length === 1 && step.value >= 30)
const showDots = computed(() => props.kind === 'line' && n.value <= 16)

// Cifras clave de la suma de las series.
const combined = computed(() => props.labels.map((_, i) => props.series.reduce((sum, serie) => sum + (serie.values[i] ?? 0), 0)))
const totals = computed(() => props.series.map((serie) => serie.values.reduce((sum, value) => sum + value, 0)))
const grandTotal = computed(() => combined.value.reduce((sum, value) => sum + value, 0))
const complete = computed(() => (props.partialLast && n.value > 1 ? combined.value.slice(0, -1) : combined.value))
const average = computed(() => (complete.value.length ? complete.value.reduce((a, b) => a + b, 0) / complete.value.length : 0))
const peak = computed(() => {
  let index = 0
  combined.value.forEach((value, i) => {
    if (value > (combined.value[index] ?? 0)) index = i
  })
  return { index, value: combined.value[index] ?? 0 }
})
const empty = computed(() => grandTotal.value === 0)

function onMove(event: PointerEvent): void {
  const rect = (event.currentTarget as SVGRectElement).getBoundingClientRect()
  const index = Math.floor((event.clientX - rect.left) / (rect.width / Math.max(1, n.value)))
  hover.value = Math.min(n.value - 1, Math.max(0, index))
}

const tooltipLeft = computed(() => {
  if (hover.value === null) return 0
  return Math.min(Math.max(centerX(hover.value), 90), width.value - 90)
})
</script>

<template>
  <figure class="ui-chart" :aria-labelledby="`${id}-t`">
    <figcaption :id="`${id}-t`" class="ui-chart-title" :class="{ 'visually-hidden': hideTitle }">{{ title }}</figcaption>

    <dl v-if="!empty" class="ui-chart-stats">
      <div><dt>Total</dt><dd>{{ withUnit(grandTotal) }}</dd></div>
      <div><dt>Promedio por {{ periodWord }}</dt><dd>{{ withUnit(average) }}</dd></div>
      <div><dt>Máximo</dt><dd>{{ withUnit(peak.value) }} <span>· {{ labels[peak.index] }}</span></dd></div>
    </dl>

    <ul v-if="series.length > 1" class="ui-chart-legend">
      <li v-for="(serie, s) in series" :key="serie.key">
        <span class="ui-chart-swatch" :class="kind === 'line' ? 'is-line' : ''" :style="{ '--swatch': `var(--chart-${s + 1})` }" />
        {{ serie.label }} <span class="ui-chart-total">· {{ withUnit(totals[s] ?? 0) }}</span>
      </li>
    </ul>

    <div ref="box" class="ui-chart-plot">
      <p v-if="empty" class="ui-chart-empty">Sin datos en este periodo.</p>
      <svg v-else :width="width" :height="height" :viewBox="`0 0 ${width} ${height}`" role="img" :aria-label="`${title}. Los datos están en la tabla.`">
        <defs>
          <linearGradient v-for="(serie, s) in series" :id="`${id}-g${s}`" :key="serie.key" x1="0" x2="0" y1="0" y2="1">
            <stop offset="0%" :style="{ stopColor: `var(--chart-${s + 1})`, stopOpacity: series.length > 1 ? 0.12 : 0.28 }" />
            <stop offset="100%" :style="{ stopColor: `var(--chart-${s + 1})`, stopOpacity: 0 }" />
          </linearGradient>
        </defs>
        <g class="ui-chart-grid">
          <g v-for="tick in ticks" :key="tick">
            <line :x1="pad.left" :x2="width - pad.right" :y1="y(tick)" :y2="y(tick)" />
            <text :x="pad.left - 8" :y="y(tick) + 4" text-anchor="end">{{ short(tick) }}</text>
          </g>
        </g>
        <rect v-if="hover !== null" class="ui-chart-hoverband" :x="pad.left + step * hover" :y="pad.top" :width="step" :height="plotH" rx="6" />

        <template v-if="kind === 'bar'">
          <g v-for="(serie, s) in series" :key="serie.key" :style="{ fill: `var(--chart-${s + 1})` }" :class="{ 'is-dim': hover !== null }">
            <path
              v-for="(value, index) in serie.values"
              :key="index"
              :d="barPath(barX(index, s), value)"
              :class="{ 'is-on': hover === index, 'is-partial': partialLast && index === n - 1 }"
            />
          </g>
          <g v-if="showBarValues" class="ui-chart-values">
            <template v-for="(value, index) in series[0]?.values ?? []" :key="index">
              <text v-if="value > 0" :x="centerX(index)" :y="y(value) - 6" text-anchor="middle">{{ short(value) }}</text>
            </template>
          </g>
        </template>
        <template v-else>
          <path v-for="(serie, s) in series.length === 1 ? series : []" :key="`a${serie.key}`" class="ui-chart-area" :d="areaPath(serie.values)" :fill="`url(#${id}-g${s})`" />
          <g v-for="(serie, s) in series" :key="serie.key" :style="{ stroke: `var(--chart-${s + 1})`, fill: `var(--chart-${s + 1})` }">
            <path class="ui-chart-line" :d="linePath(partialLast && n > 1 ? serie.values.slice(0, -1) : serie.values)" />
            <path
              v-if="partialLast && n > 1"
              class="ui-chart-line is-partial-line"
              :d="`M${centerX(n - 2)},${y(serie.values[n - 2] ?? 0)} L${centerX(n - 1)},${y(serie.values[n - 1] ?? 0)}`"
            />
            <template v-if="showDots">
              <circle v-for="(value, index) in serie.values" :key="index" class="ui-chart-point" :cx="centerX(index)" :cy="y(value)" r="3" />
            </template>
            <circle v-if="hover !== null" class="ui-chart-dot" :cx="centerX(hover)" :cy="y(serie.values[hover] ?? 0)" r="5" />
          </g>
        </template>

        <g v-if="series.length === 1 && average > 0" class="ui-chart-avg">
          <line :x1="pad.left" :x2="width - pad.right" :y1="y(average)" :y2="y(average)" />
          <text :x="width - pad.right" :y="y(average) - 5" text-anchor="end">prom. {{ short(average) }}</text>
        </g>

        <g class="ui-chart-axis">
          <line :x1="pad.left" :x2="width - pad.right" :y1="baseY" :y2="baseY" />
          <template v-for="(label, index) in labels" :key="index">
            <text v-if="index % labelEvery === 0" :x="centerX(index)" :y="height - 8" text-anchor="middle">{{ label }}</text>
          </template>
        </g>
        <rect class="ui-chart-hit" :x="pad.left" :y="pad.top" :width="plotW" :height="plotH" @pointermove="onMove" @pointerdown="onMove" @pointerleave="hover = null" />
      </svg>
      <div v-if="hover !== null" class="ui-chart-tip" :style="{ left: `${tooltipLeft}px` }" role="status">
        <strong>{{ labels[hover] }}</strong>
        <span v-for="(serie, s) in series" :key="serie.key">
          <i class="ui-chart-swatch" :style="{ '--swatch': `var(--chart-${s + 1})` }" />{{ serie.label }}: <b>{{ withUnit(serie.values[hover] ?? 0) }}</b>
        </span>
        <span v-if="series.length > 1" class="ui-chart-tip-total">Total: <b>{{ withUnit(combined[hover] ?? 0) }}</b></span>
      </div>
    </div>
    <p v-if="partialLast && !empty" class="ui-chart-note">
      <template v-if="partialText">{{ partialText }}</template>
      <template v-else>{{ periodWord === 'semana' ? 'La última semana' : `El último ${periodWord}` }} ({{ labels[n - 1] }}) va en curso: se ve más tenue y no cuenta en el promedio.</template>
    </p>
    <details class="ui-chart-table">
      <summary>Ver tabla</summary>
      <div class="table-scroll">
        <table>
          <thead>
            <tr>
              <th scope="col">Periodo</th>
              <th v-for="serie in series" :key="serie.key" scope="col">{{ serie.label }}</th>
              <th v-if="series.length > 1" scope="col">Total</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="index in tableIndexes" :key="index">
              <!-- La tabla va de 20 en 20 periodos. -->
              <th scope="row">{{ labels[index] }}</th>
              <td v-for="serie in series" :key="serie.key">{{ withUnit(serie.values[index] ?? 0) }}</td>
              <td v-if="series.length > 1">{{ withUnit(combined[index] ?? 0) }}</td>
            </tr>
          </tbody>
        </table>
      </div>
      <UiPager v-model="tablePage" :total="labels.length" :page-size="20" :label="`Páginas de la tabla de ${title}`" />
    </details>
  </figure>
</template>

<style scoped>
.ui-chart { margin: 0; min-width: 0; }
.ui-chart-title { font-weight: 700; margin-bottom: 8px; }
.ui-chart-stats { display: flex; flex-wrap: wrap; gap: 8px; margin: 0 0 12px; }
.ui-chart-stats div { flex: 1 1 120px; padding: 8px 12px; border-radius: 10px; background: var(--color-background-secondary, var(--color-bg-light)); }
.ui-chart-stats dt { font-size: 0.75rem; color: var(--color-text-secondary); text-transform: uppercase; letter-spacing: 0.04em; }
.ui-chart-stats dd { margin: 2px 0 0; font-weight: 700; font-size: 1.05rem; font-variant-numeric: tabular-nums; color: var(--color-text-primary); }
.ui-chart-stats dd span { font-weight: 400; font-size: 0.82rem; color: var(--color-text-secondary); }
.ui-chart-legend { display: flex; flex-wrap: wrap; gap: 6px; list-style: none; margin: 0 0 8px; padding: 0; font-size: 13px; color: var(--color-text-primary); }
.ui-chart-legend li { display: inline-flex; align-items: center; gap: 6px; padding: 4px 10px; border: 1px solid var(--color-border-light); border-radius: 999px; }
.ui-chart-total { color: var(--color-text-secondary); }
.ui-chart-swatch { display: inline-block; width: 10px; height: 10px; border-radius: 3px; background: var(--swatch); flex: none; }
.ui-chart-swatch.is-line { height: 3px; width: 14px; border-radius: 2px; }
.ui-chart-plot { position: relative; width: 100%; }
.ui-chart-plot svg { display: block; touch-action: pan-y; }
.ui-chart-empty { padding: 48px 0; text-align: center; color: var(--color-text-secondary); }
.ui-chart-grid line { stroke: var(--color-border-light); stroke-width: 1; stroke-dasharray: 2 4; }
.ui-chart-grid text, .ui-chart-axis text { fill: var(--color-text-secondary); font-size: 11px; font-variant-numeric: tabular-nums; }
.ui-chart-axis line { stroke: var(--color-border); }
.ui-chart-values text { fill: var(--color-text-secondary); font-size: 10.5px; font-weight: 600; font-variant-numeric: tabular-nums; pointer-events: none; }
.ui-chart-avg line { stroke: var(--color-text-secondary); stroke-width: 1; stroke-dasharray: 5 4; opacity: 0.7; }
.ui-chart-avg text { fill: var(--color-text-secondary); font-size: 10.5px; }
.is-dim path { opacity: 0.55; transition: opacity 0.15s; }
.is-dim path.is-on { opacity: 1; }
.ui-chart-area { stroke: none; }
path.is-partial { opacity: 0.4; }
.is-partial-line { stroke-dasharray: 4 4; opacity: 0.7; }
.ui-chart-note { margin: 4px 0 0; font-size: 0.78rem; color: var(--color-text-secondary); }
.ui-chart-line { fill: none !important; stroke-width: 2.25; stroke-linejoin: round; stroke-linecap: round; }
.ui-chart-point { stroke: var(--color-surface-white) !important; stroke-width: 1.5; }
.ui-chart-dot { stroke: var(--color-surface-white) !important; stroke-width: 2; }
.ui-chart-hoverband { fill: var(--color-text-primary); opacity: 0.05; }
.ui-chart-hit { fill: transparent; cursor: crosshair; }
.ui-chart-tip {
  position: absolute; top: 0; transform: translateX(-50%); pointer-events: none; z-index: 2;
  display: grid; gap: 3px; padding: 10px 12px; border-radius: 10px; font-size: 12px; white-space: nowrap;
  background: var(--color-surface-white); color: var(--color-text-primary); border: 1px solid var(--color-border); box-shadow: 0 6px 18px rgb(0 0 0 / 0.14);
}
.ui-chart-tip span { display: inline-flex; align-items: center; gap: 6px; }
.ui-chart-tip-total { border-top: 1px solid var(--color-border-light); padding-top: 3px; }
.ui-chart-table { margin-top: 6px; font-size: 13px; }
.ui-chart-table summary { cursor: pointer; color: var(--color-text-secondary); min-height: 32px; display: flex; align-items: center; }
.ui-chart-table table { width: 100%; border-collapse: collapse; }
.ui-chart-table th, .ui-chart-table td { padding: 4px 8px; text-align: right; border-bottom: 1px solid var(--color-border-light); font-variant-numeric: tabular-nums; }
.ui-chart-table th:first-child { text-align: left; }
.table-scroll { overflow-x: auto; max-height: 260px; }
</style>
