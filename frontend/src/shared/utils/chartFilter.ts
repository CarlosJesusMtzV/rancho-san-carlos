import { ref, watch, type Ref } from 'vue'

import type { PeriodGroup } from './periods'

export interface ChartFilterState {
  group: PeriodGroup
  from: string
  to: string
}

/** Filtro de una gráfica que se recuerda en este navegador (si no se puede guardar, dura mientras la página está abierta). */
export function useChartFilter(key: string, defaultGroup: PeriodGroup = 'week'): Ref<ChartFilterState> {
  const storeKey = `rsc-grafica:${key}`
  let initial: ChartFilterState = { group: defaultGroup, from: '', to: '' }
  try {
    const saved = JSON.parse(localStorage.getItem(storeKey) ?? 'null') as Partial<ChartFilterState> | null
    if (saved && ['day', 'week', 'month', 'year'].includes(saved.group ?? '')) {
      initial = { group: saved.group as PeriodGroup, from: saved.from ?? '', to: saved.to ?? '' }
    }
  } catch {
    // Sin almacenamiento: el filtro de siempre.
  }
  const state = ref<ChartFilterState>(initial)
  watch(
    state,
    (value) => {
      try {
        localStorage.setItem(storeKey, JSON.stringify(value))
      } catch {
        // Sin almacenamiento disponible.
      }
    },
    { deep: true },
  )
  return state
}
