<script setup lang="ts">
import { reactive, ref, watch } from 'vue'

import { getApiErrorMessage } from '../../../shared/api/errors'
import { UiAlert, UiButton, UiDialog, UiField } from '../../../shared/components'
import { todayIso } from '../../../shared/utils/format'
import { exportOrders } from '../api/salesApi'
import type { OrderStatus } from '../types/sales'

// Ventas de un periodo en Excel: una hoja con cada venta y otra con cada producto vendido.
const open = defineModel<boolean>({ default: false })

const firstOfMonth = () => `${todayIso().slice(0, 8)}01`
const form = reactive({ from: firstOfMonth(), to: todayIso(), status: 'all' })
const error = ref('')
const busy = ref(false)
const statusOptions = [
  { value: 'all', label: 'Todas' },
  { value: 'delivered', label: 'Solo entregadas' },
  { value: 'confirmed', label: 'Solo encargos' },
  { value: 'cancelled', label: 'Solo canceladas' },
]

watch(open, (value) => {
  if (value) error.value = ''
})

function preset(kind: 'month' | 'last-month' | 'year'): void {
  const today = todayIso()
  const [year, month] = today.split('-').map(Number) as [number, number]
  if (kind === 'month') Object.assign(form, { from: firstOfMonth(), to: today })
  if (kind === 'year') Object.assign(form, { from: `${year}-01-01`, to: today })
  if (kind === 'last-month') {
    const start = new Date(Date.UTC(year, month - 2, 1))
    const end = new Date(Date.UTC(year, month - 1, 0))
    Object.assign(form, { from: start.toISOString().slice(0, 10), to: end.toISOString().slice(0, 10) })
  }
}

async function download(): Promise<void> {
  error.value = ''
  if (!form.from || !form.to) {
    error.value = 'Elige las dos fechas.'
    return
  }

  busy.value = true
  try {
    await exportOrders({ from: form.from, to: form.to, status: form.status === 'all' ? undefined : (form.status as OrderStatus) })
    open.value = false
  } catch (cause) {
    error.value = getApiErrorMessage(cause)
  } finally {
    busy.value = false
  }
}
</script>

<template>
  <UiDialog v-model="open" title="Exportar ventas a Excel">
    <form id="sl-export-form" class="ui-form" novalidate @submit.prevent="download">
      <p class="panel-muted">Un archivo con dos hojas: cada venta con su total y cada producto vendido con cantidad, precio e importe.</p>
      <div class="sl-export-presets" role="group" aria-label="Periodos rápidos">
        <UiButton variant="secondary" @click="preset('month')">Este mes</UiButton>
        <UiButton variant="secondary" @click="preset('last-month')">Mes pasado</UiButton>
        <UiButton variant="secondary" @click="preset('year')">Este año</UiButton>
      </div>
      <div class="sl-export-dates">
        <UiField v-model="form.from" label="Desde" type="date" />
        <UiField v-model="form.to" label="Hasta" type="date" />
      </div>
      <UiField v-model="form.status" as="select" label="Ventas" :options="statusOptions" />
      <UiAlert v-if="error" tone="danger" title="No se pudo exportar">{{ error }}</UiAlert>
    </form>
    <template #actions>
      <UiButton type="submit" form="sl-export-form" :loading="busy">Descargar Excel</UiButton>
      <UiButton variant="secondary" @click="open = false">Cancelar</UiButton>
    </template>
  </UiDialog>
</template>

<style scoped>
.sl-export-presets { display: flex; flex-wrap: wrap; gap: 8px; }
.sl-export-dates { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(100%, 160px), 1fr)); gap: 12px; }
.sl-export-dates :deep(.field) { margin: 0; }
</style>
