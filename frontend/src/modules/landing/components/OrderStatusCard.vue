<script setup lang="ts">
import { computed } from 'vue'

import { UiAlert, UiButton } from '../../../shared/components'
import type { OrderChoice, PublicOrderLineStatus, PublicOrderStatus } from '../types/catalog'

/**
 * Estado de un pedido como lo ve el cliente. Si el rancho propuso opciones porque no alcanzaba,
 * muestra cuánto hay de cada queso y los botones para elegir.
 */
const props = defineProps<{ order: PublicOrderStatus; busy?: boolean; error?: string }>()
const emit = defineEmits<{ choose: [choice: OrderChoice] }>()

const kg = (value: number) => `${value.toLocaleString('es-MX', { maximumFractionDigits: 3 })} kg`
const tone = computed(() => {
  const status = props.order.status
  if (status === 'pending') return 'info'
  if (status === 'offered' || status === 'rejected' || status === 'cancelled') return 'warning'
  return 'success'
})

function formatDay(value: string | null): string {
  return value ? new Date(`${value}T12:00:00`).toLocaleDateString('es-MX', { weekday: 'long', day: 'numeric', month: 'long' }) : ''
}

const money = (value: number) => value.toLocaleString('es-MX', { style: 'currency', currency: 'MXN' })

function amount(line: PublicOrderLineStatus, quantity: number, pieces: number | null): string {
  if (pieces) return `${pieces} ${pieces === 1 ? 'pieza' : 'piezas'}${line.pendingWeight ? '' : ` (pesaron ${kg(quantity)})`}`
  if (line.saleUnit === 'kg') return kg(quantity)
  return `${quantity} ${quantity === 1 ? 'pieza' : 'piezas'}`
}

function availableText(line: PublicOrderLineStatus): string {
  const available = line.available ?? 0
  if (available <= 0) return 'no hay por ahora'
  if (line.pieces) {
    const pieces = Math.floor(available / (line.quantity / line.pieces))
    return pieces > 0 ? `hay ${pieces} ${pieces === 1 ? 'pieza' : 'piezas'}` : 'no hay por ahora'
  }
  return `hay ${amount(line, available, null)}`
}

const offerDay = computed(() => formatDay(props.order.offerDate))
const hasSome = computed(() => (props.order.availableKg ?? 0) > 0)
</script>

<template>
  <div class="order-status">
    <UiAlert :tone="tone" :title="`${order.folio} · ${order.statusLabel}`">
      {{ order.message }}
      <template v-if="order.scheduledDate && order.status !== 'offered'"><br />Fecha: {{ formatDay(order.scheduledDate) }}</template>
      <template v-if="order.responseNotes"><br />Mensaje del rancho: «{{ order.responseNotes }}»</template>
    </UiAlert>

    <ul v-if="order.lines.length" class="order-status-lines">
      <li v-for="line in order.lines" :key="line.productName">
        <span>{{ line.productName }}</span>
        <span>
          {{ amount(line, line.quantity, line.pieces) }}
          <template v-if="order.status === 'offered'"> · <strong>{{ availableText(line) }}</strong></template>
          <template v-else-if="line.pendingWeight"> · <strong>precio según el peso</strong></template>
          <template v-else-if="line.total !== null"> · {{ money(line.total) }}</template>
        </span>
      </li>
      <li v-if="order.status !== 'offered' && (order.total !== null || order.pendingWeight)" class="order-status-total">
        <span>Total<template v-if="order.shippingCost"> (con envío de {{ money(order.shippingCost) }})</template></span>
        <strong>{{ order.total !== null ? money(order.total) : 'Te avisamos al pesar la canasta' }}</strong>
      </li>
    </ul>

    <div v-if="order.status === 'offered'" class="order-status-choices" role="group" :aria-label="`Opciones para ${order.folio}`">
      <p class="order-status-ask">¿Cómo lo quieres?</p>
      <UiButton v-if="hasSome" :loading="busy" @click="emit('choose', 'split')">
        Lo que hay ({{ kg(order.availableKg ?? 0) }}) y el resto el {{ offerDay }}
      </UiButton>
      <UiButton variant="secondary" :disabled="busy" @click="emit('choose', 'later')">Todo junto el {{ offerDay }}</UiButton>
      <UiButton v-if="hasSome" variant="secondary" :disabled="busy" @click="emit('choose', 'partial')">
        Solo lo que hay ({{ kg(order.availableKg ?? 0) }})
      </UiButton>
      <p class="order-status-note">También puedes contestarnos por WhatsApp y nosotros lo anotamos.</p>
    </div>

    <UiAlert v-if="error" tone="danger" title="No se guardó tu elección">{{ error }}</UiAlert>
  </div>
</template>

<style scoped>
.order-status { display: grid; gap: 10px; }
.order-status-lines { list-style: none; margin: 0; padding: 0; display: grid; gap: 4px; font-size: 0.92rem; }
.order-status-lines li { display: flex; justify-content: space-between; gap: 12px; flex-wrap: wrap; border-bottom: 1px dashed color-mix(in srgb, currentColor 20%, transparent); padding-bottom: 4px; }
.order-status-total { border-bottom: 0 !important; padding-top: 4px; font-size: 1rem; }
.order-status-choices { display: grid; gap: 8px; }
.order-status-ask { margin: 0; font-weight: 700; }
.order-status-note { margin: 0; font-size: 0.85rem; opacity: 0.8; }
</style>
