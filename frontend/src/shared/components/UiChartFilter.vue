<script setup lang="ts">
import { computed } from 'vue'

import { periodResets, todayIsoLocal, type PeriodGroup } from '../utils/periods'
import UiButton from './UiButton.vue'
import UiChip from './UiChip.vue'
import UiField from './UiField.vue'

/**
 * Filtro de una gráfica: agrupar por día, semana, mes o año y elegir de qué fecha a qué fecha.
 * Sin fechas elegidas se usa el rango de siempre (shown: las fechas que de verdad cubre la gráfica).
 * Al cambiar la agrupación se vuelve al rango de siempre.
 */
const props = defineProps<{ title: string; shownFrom?: string; shownTo?: string; groups?: PeriodGroup[] }>()
const group = defineModel<PeriodGroup>('group', { required: true })
const from = defineModel<string>('from', { default: '' })
const to = defineModel<string>('to', { default: '' })
const emit = defineEmits<{ change: [] }>()

const labels: Record<PeriodGroup, string> = { day: 'Día', week: 'Semana', month: 'Mes', year: 'Año' }
const options = computed(() => props.groups ?? (['day', 'week', 'month', 'year'] as PeriodGroup[]))
const today = todayIsoLocal()
const custom = computed(() => Boolean(from.value || to.value))

function setGroup(value: PeriodGroup): void {
  if (value === group.value) return
  group.value = value
  from.value = ''
  to.value = ''
  emit('change')
}

function reset(): void {
  from.value = ''
  to.value = ''
  emit('change')
}

const fromInput = computed({
  get: () => from.value || props.shownFrom || '',
  set: (value: string) => {
    from.value = value
    if (value) emit('change')
  },
})
const toInput = computed({
  get: () => to.value || props.shownTo || '',
  set: (value: string) => {
    to.value = value
    if (value) emit('change')
  },
})
</script>

<template>
  <div class="ui-chart-filter">
    <div class="ui-chart-filter-groups" role="group" :aria-label="`Agrupar «${title}» por`">
      <UiChip v-for="key in options" :key="key" :pressed="group === key" @click="setGroup(key)">{{ labels[key] }}</UiChip>
    </div>
    <div class="ui-chart-filter-range">
      <UiField v-model="fromInput" label="Desde" type="date" :max="toInput || today" />
      <UiField v-model="toInput" label="Hasta" type="date" :min="fromInput || undefined" :max="today" />
      <UiButton v-if="custom" variant="secondary" @click="reset">{{ periodResets[group] }}</UiButton>
    </div>
  </div>
</template>

<style scoped>
.ui-chart-filter { display: flex; flex-wrap: wrap; align-items: end; justify-content: space-between; gap: 12px 20px; margin-bottom: 12px; }
.ui-chart-filter-groups { display: flex; flex-wrap: wrap; gap: 6px; }
.ui-chart-filter-range { display: flex; flex-wrap: wrap; align-items: end; gap: 8px 12px; }
.ui-chart-filter-range :deep(.field) { margin: 0; min-width: 150px; }
</style>
