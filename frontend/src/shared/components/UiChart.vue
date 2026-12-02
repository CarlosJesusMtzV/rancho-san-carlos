<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, useId } from 'vue'

/**
 * Gráfica SVG de barras agrupadas o líneas, una sola escala. Colores por posición fija (--chart-1…4),
 * leyenda con 2+ series, tooltip al pasar el cursor o tocar, y tabla con los mismos datos.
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
    height?: number
    decimals?: number
  }>(),
  { kind: 'bar', unit: '', height: 220, decimals: 1 },
)

const id = useId()
const box = ref<HTMLDivElement | null>(null)
const width = ref(600)
const hover = ref<number | null>(null)
let observer: ResizeObserver | null = null
onMounted(() => {
  if (!box.value) return
  width.value = box.value.clientWidth || 600
  observer = new ResizeObserver(([entry]) => {
    if (entry) width.value = Math.max(240, Math.round(entry.contentRect.width))
  })
  observer.observe(box.value)
})
onBeforeUnmount(() => observer?.disconnect())

const pad = { top: 12, right: 12, bottom: 28, left: 48 }
const plotW = computed(() => width.value - pad.left - pad.right)
const plotH = computed(() => props.height - pad.top - pad.bottom)
const n = computed(() => props.labels.length)
const step = computed(() => plotW.value / Math.max(1, n.value))

const format = (value: number) => value.toLocaleString('es-MX', { maximumFractionDigits: props.decimals })
const withUnit = (value: number) => (props.unit ? `${format(value)} ${props.unit}` : format(value))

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
const y = (value: number) => pad.top + plotH.value - (value / top.value) * plotH.value

const groupW = computed(() => Math.min(step.value * 0.78, 18 * props.series.length + 8))
const barW = computed(() => Math.max(2, (groupW.value - 2 * (props.series.length - 1)) / props.series.length))
const barX = (index: number, serie: number) => pad.left + step.value * index + (step.value - groupW.value) / 2 + serie * (barW.value + 2)
const centerX = (index: number) => pad.left + step.value * index + step.value / 2

function barPath(x: number, value: number): string {
  const y0 = pad.top + plotH.value
  const h = Math.max(0, y0 - y(value))
  if (h === 0) return ''
  const r = Math.min(4, barW.value / 2, h)
  return `M${x},${y0} V${y0 - h + r} Q${x},${y0 - h} ${x + r},${y0 - h} H${x + barW.value - r} Q${x + barW.value},${y0 - h} ${x + barW.value},${y0 - h + r} V${y0} Z`
}

const linePath = (values: number[]) => values.map((value, index) => `${index ? 'L' : 'M'}${centerX(index)},${y(value)}`).join(' ')

// Etiquetas del eje x sin encimarse.
const labelEvery = computed(() => Math.max(1, Math.ceil(46 / step.value)))

function onMove(event: PointerEvent): void {
  const rect = (event.currentTarget as SVGRectElement).getBoundingClientRect()
  const index = Math.floor((event.clientX - rect.left) / (rect.width / Math.max(1, n.value)))
  hover.value = Math.min(n.value - 1, Math.max(0, index))
}

const tooltipLeft = computed(() => {
  if (hover.value === null) return 0
  const x = centerX(hover.value)
  return Math.min(Math.max(x, 80), width.value - 80)
})
const totals = computed(() => props.series.map((serie) => serie.values.reduce((sum, value) => sum + value, 0)))
const empty = computed(() => totals.value.every((total) => total === 0))
</script>

<template>
  <figure class="ui-chart" :aria-labelledby="`${id}-t`">
    <figcaption :id="`${id}-t`" class="ui-chart-title">{{ title }}</figcaption>
    <ul v-if="series.length > 1" class="ui-chart-legend">
      <li v-for="(serie, s) in series" :key="serie.key">
        <span class="ui-chart-swatch" :class="kind === 'line' ? 'is-line' : ''" :style="{ '--swatch': `var(--chart-${s + 1})` }" />
        {{ serie.label }} <span class="ui-chart-total">· {{ withUnit(totals[s] ?? 0) }}</span>
      </li>
    </ul>
    <div ref="box" class="ui-chart-plot">
      <p v-if="empty" class="ui-chart-empty">Sin datos en este periodo.</p>
      <svg v-else :width="width" :height="height" :viewBox="`0 0 ${width} ${height}`" role="img" :aria-label="`${title}. Los datos están en la tabla.`">
        <g class="ui-chart-grid">
          <g v-for="tick in ticks" :key="tick">
            <line :x1="pad.left" :x2="width - pad.right" :y1="y(tick)" :y2="y(tick)" />
            <text :x="pad.left - 8" :y="y(tick) + 4" text-anchor="end">{{ format(tick) }}</text>
          </g>
        </g>
        <rect v-if="hover !== null" class="ui-chart-hoverband" :x="pad.left + step * hover" :y="pad.top" :width="step" :height="plotH" />
        <template v-if="kind === 'bar'">
          <g v-for="(serie, s) in series" :key="serie.key" :style="{ fill: `var(--chart-${s + 1})` }">
            <path v-for="(value, index) in serie.values" :key="index" :d="barPath(barX(index, s), value)" />
          </g>
        </template>
        <template v-else>
          <g v-for="(serie, s) in series" :key="serie.key" :style="{ stroke: `var(--chart-${s + 1})`, fill: `var(--chart-${s + 1})` }">
            <path class="ui-chart-line" :d="linePath(serie.values)" />
            <circle v-if="hover !== null" class="ui-chart-dot" :cx="centerX(hover)" :cy="y(serie.values[hover] ?? 0)" r="4.5" />
          </g>
        </template>
        <g class="ui-chart-axis">
          <line :x1="pad.left" :x2="width - pad.right" :y1="pad.top + plotH" :y2="pad.top + plotH" />
          <template v-for="(label, index) in labels" :key="index">
            <text v-if="index % labelEvery === 0" :x="centerX(index)" :y="height - 8" text-anchor="middle">{{ label }}</text>
          </template>
        </g>
        <rect class="ui-chart-hit" :x="pad.left" :y="pad.top" :width="plotW" :height="plotH" @pointermove="onMove" @pointerdown="onMove" @pointerleave="hover = null" />
      </svg>
      <div v-if="hover !== null" class="ui-chart-tip" :style="{ left: `${tooltipLeft}px` }" role="status">
        <strong>{{ labels[hover] }}</strong>
        <span v-for="(serie, s) in series" :key="serie.key">
          <i class="ui-chart-swatch" :style="{ '--swatch': `var(--chart-${s + 1})` }" />{{ serie.label }}: {{ withUnit(serie.values[hover] ?? 0) }}
        </span>
      </div>
    </div>
    <details class="ui-chart-table">
      <summary>Ver tabla</summary>
      <div class="table-scroll">
        <table>
          <thead>
            <tr><th scope="col">Periodo</th><th v-for="serie in series" :key="serie.key" scope="col">{{ serie.label }}</th></tr>
          </thead>
          <tbody>
            <tr v-for="(label, index) in labels" :key="index">
              <th scope="row">{{ label }}</th>
              <td v-for="serie in series" :key="serie.key">{{ withUnit(serie.values[index] ?? 0) }}</td>
            </tr>
          </tbody>
        </table>
      </div>
    </details>
  </figure>
</template>

<style scoped>
.ui-chart { margin: 0; min-width: 0; }
.ui-chart-title { font-weight: 700; margin-bottom: 6px; }
.ui-chart-legend { display: flex; flex-wrap: wrap; gap: 4px 16px; list-style: none; margin: 0 0 8px; padding: 0; font-size: 13px; color: var(--color-text-primary); }
.ui-chart-legend li { display: inline-flex; align-items: center; gap: 6px; }
.ui-chart-total { color: var(--color-text-secondary); }
.ui-chart-swatch { display: inline-block; width: 10px; height: 10px; border-radius: 3px; background: var(--swatch); flex: none; }
.ui-chart-swatch.is-line { height: 3px; width: 14px; border-radius: 2px; }
.ui-chart-plot { position: relative; width: 100%; }
.ui-chart-plot svg { display: block; touch-action: pan-y; }
.ui-chart-empty { padding: 48px 0; text-align: center; color: var(--color-text-secondary); }
.ui-chart-grid line { stroke: var(--color-border-light); stroke-width: 1; }
.ui-chart-grid text, .ui-chart-axis text { fill: var(--color-text-secondary); font-size: 11px; font-variant-numeric: tabular-nums; }
.ui-chart-axis line { stroke: var(--color-border); }
.ui-chart-line { fill: none !important; stroke-width: 2; stroke-linejoin: round; stroke-linecap: round; }
.ui-chart-dot { stroke: var(--color-surface-white) !important; stroke-width: 2; }
.ui-chart-hoverband { fill: var(--color-text-primary); opacity: .06; }
.ui-chart-hit { fill: transparent; cursor: crosshair; }
.ui-chart-tip {
  position: absolute; top: 0; transform: translateX(-50%); pointer-events: none; z-index: 2;
  display: grid; gap: 2px; padding: 8px 10px; border-radius: 8px; font-size: 12px; white-space: nowrap;
  background: var(--color-surface-white); color: var(--color-text-primary); border: 1px solid var(--color-border); box-shadow: 0 4px 14px rgb(0 0 0 / .12);
}
.ui-chart-tip span { display: inline-flex; align-items: center; gap: 6px; }
.ui-chart-table { margin-top: 6px; font-size: 13px; }
.ui-chart-table summary { cursor: pointer; color: var(--color-text-secondary); min-height: 32px; display: flex; align-items: center; }
.ui-chart-table table { width: 100%; border-collapse: collapse; }
.ui-chart-table th, .ui-chart-table td { padding: 4px 8px; text-align: right; border-bottom: 1px solid var(--color-border-light); font-variant-numeric: tabular-nums; }
.ui-chart-table th:first-child { text-align: left; }
.table-scroll { overflow-x: auto; max-height: 260px; }
</style>
