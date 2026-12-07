<script setup lang="ts">
import { computed, onMounted, reactive, ref, watch } from 'vue'
import { RouterLink } from 'vue-router'

import { getApiErrorMessage } from '../../../shared/api/errors'
import { UiAlert, UiBadge, UiBasePage, UiButton, UiCard, UiChip, UiDialog, UiField, UiLoadError, UiMetric, UiRadio, UiToast } from '../../../shared/components'
import { lastWebOrderEvent } from '../../../shared/realtime/panelWebOrders'
import { formatDate, formatMoney, todayIso } from '../../../shared/utils/format'
import { cancelWebOrder, chooseWebOrder, completeWebOrder, confirmWebOrder, listWebOrders, offerWebOrder, rejectWebOrder, weighWebOrder } from '../api/webOrdersApi'
import { formatQuantity, paymentOptions } from '../data/labels'
import type { PaymentMethod } from '../types/sales'
import type { WebOrder, WebOrderChoice, WebOrderLine, WebOrderStatus, WebOrderWeight } from '../types/webOrders'

const toast = ref<InstanceType<typeof UiToast> | null>(null)
const today = todayIso()
const orders = ref<WebOrder[] | null>(null)
const error = ref('')
type Filter = 'open' | WebOrderStatus | 'closed'
const filter = ref<Filter>('open')

const statusLabel: Record<WebOrderStatus, string> = {
  pending: 'Por confirmar',
  offered: 'Esperando al cliente',
  confirmed: 'Confirmado',
  completed: 'Concluido',
  rejected: 'Rechazado',
  cancelled: 'Cancelado',
}
const statusTone = (status: WebOrderStatus) =>
  status === 'pending' || status === 'offered' ? 'warning' : status === 'confirmed' ? 'info' : status === 'completed' ? 'success' : 'danger'

const counts = computed(() => {
  const list = orders.value ?? []
  return {
    pending: list.filter((order) => order.status === 'pending').length,
    offered: list.filter((order) => order.status === 'offered').length,
    confirmed: list.filter((order) => order.status === 'confirmed').length,
    dueToday: list.filter((order) => order.status === 'confirmed' && (order.scheduledDate ?? '') <= today).length,
  }
})
const rows = computed(() =>
  (orders.value ?? []).filter((order) => {
    if (filter.value === 'open') return order.status === 'pending' || order.status === 'offered' || order.status === 'confirmed'
    if (filter.value === 'closed') return order.status === 'rejected' || order.status === 'cancelled'
    return order.status === filter.value
  }),
)

async function load(): Promise<void> {
  error.value = ''
  try {
    orders.value = await listWebOrders()
  } catch (cause) {
    error.value = getApiErrorMessage(cause)
  }
}
onMounted(load)

// En vivo: un pedido nuevo o un cambio (también cuando el cliente elige en la página) recarga la bandeja.
const live = ref('')
watch(lastWebOrderEvent, async (event) => {
  if (!event) return
  await load()
  live.value = event.kind === 'created' ? `Llegó el pedido ${event.folio} de ${event.customerName}.` : `El pedido ${event.folio} cambió.`
})

// ------------------------------------------------------------- Ventana de acción
type Action = 'confirm' | 'offer' | 'choose' | 'weigh' | 'complete' | 'reject' | 'cancel'
const dialog = reactive({
  open: false,
  action: 'confirm' as Action,
  order: null as WebOrder | null,
  date: '',
  shipping: '',
  notes: '',
  handoff: 'pickup' as 'pickup' | 'shipped',
  payment: 'cash' as PaymentMethod,
  choice: 'split' as WebOrderChoice,
  /** Peso real por producto de la canasta por pieza (texto del campo). */
  weights: {} as Record<number, string>,
  saving: false,
  error: '',
})
const dialogTitle = computed(() => {
  const folio = dialog.order?.folio ?? ''
  return {
    confirm: `Confirmar ${folio}`,
    offer: `No alcanza: proponer opciones · ${folio}`,
    choose: `¿Qué eligió el cliente? · ${folio}`,
    weigh: `Anotar peso · ${folio}`,
    complete: `Concluir ${folio}`,
    reject: `Rechazar ${folio}`,
    cancel: `Cancelar ${folio}`,
  }[dialog.action]
})

function openAction(order: WebOrder, action: Action): void {
  Object.assign(dialog, {
    open: true,
    action,
    order,
    error: '',
    notes: '',
    shipping: order.shippingCost?.toString() ?? '',
    date: action === 'complete' ? today : action === 'offer' ? order.offerDate ?? addDays(today, 1) : order.requestedDate ?? today,
    choice: 'split',
    weights: Object.fromEntries(order.lines.filter((line) => line.pieces).map((line) => [line.productId, line.pendingWeight ? '' : String(line.quantity)])),
    handoff: order.deliveryType === 'delivery' ? 'shipped' : 'pickup',
    payment: 'cash',
  })
}

// Canasta por pieza: renglones que se pesan en esta ventana (al confirmar, el peso es opcional).
const weighOptional = computed(() => dialog.action === 'confirm')
const weighLines = computed(() => (dialog.order?.lines ?? []).filter((line) => line.pieces && (line.pendingWeight || dialog.action === 'weigh')))

/** Pesos escritos; con required, cada renglón sin pesar debe llevar el suyo. */
function readWeights(required: boolean): WebOrderWeight[] {
  const result: WebOrderWeight[] = []
  for (const line of weighLines.value) {
    const text = (dialog.weights[line.productId] ?? '').trim()
    if (!text) {
      if (required) throw new Error(`Anota cuánto ${line.pieces === 1 ? 'pesó la pieza' : `pesaron las ${line.pieces} piezas`} de ${line.productName.toLowerCase()}.`)
      continue
    }
    const kg = Number(text)
    if (!Number.isFinite(kg) || kg <= 0) throw new Error(`El peso de ${line.productName.toLowerCase()} debe ser mayor que cero.`)
    result.push({ productId: line.productId, kg })
  }
  return result
}

async function save(): Promise<void> {
  const order = dialog.order
  if (!order || dialog.saving) return
  dialog.error = ''
  dialog.saving = true
  try {
    let result: WebOrder
    if (dialog.action === 'confirm') {
      if (!dialog.date) throw new Error('Pon la fecha en que quedará el pedido.')
      if (order.deliveryType === 'delivery' && dialog.shipping.trim() === '') throw new Error(`Pon el costo del envío a ${order.deliveryCity}.`)
      result = await confirmWebOrder(order.id, {
        scheduledDate: dialog.date,
        shippingCost: order.deliveryType === 'delivery' ? Number(dialog.shipping) : null,
        responseNotes: dialog.notes.trim() || null,
        weights: readWeights(false),
      })
    } else if (dialog.action === 'weigh') {
      result = await weighWebOrder(order.id, readWeights(true))
    } else if (dialog.action === 'offer') {
      if (!dialog.date) throw new Error('Pon el día en que tendrás lo que falta.')
      if (order.deliveryType === 'delivery' && dialog.shipping.trim() === '') throw new Error(`Pon el costo del envío a ${order.deliveryCity}.`)
      result = await offerWebOrder(order.id, {
        offerDate: dialog.date,
        shippingCost: order.deliveryType === 'delivery' ? Number(dialog.shipping) : null,
        responseNotes: dialog.notes.trim() || null,
      })
    } else if (dialog.action === 'choose') {
      result = await chooseWebOrder(order.id, dialog.choice)
    } else if (dialog.action === 'complete') {
      result = await completeWebOrder(order.id, { handoff: dialog.handoff, paymentMethod: dialog.payment, deliveredOn: dialog.date || null, weights: readWeights(true) })
    } else if (dialog.action === 'reject') {
      if (!dialog.notes.trim()) throw new Error('Escribe el motivo; el cliente lo verá al consultar su folio.')
      result = await rejectWebOrder(order.id, dialog.notes.trim())
    } else {
      result = await cancelWebOrder(order.id, dialog.notes.trim() || null)
    }
    orders.value = (orders.value ?? []).map((item) => (item.id === result.id ? result : item))
    // Al elegir «lo que hay y el resto después» nace el complemento (folio con -R): se recarga la bandeja.
    if (result.followUpFolio && !(orders.value ?? []).some((item) => item.folio === result.followUpFolio)) await load()
    dialog.open = false
    const message = {
      confirm: result.orderId ? `${result.folio} confirmado y apartado en el pedido ${result.orderId}.` : `${result.folio} confirmado; el queso se aparta al entregar.`,
      offer: `${result.folio}: propuesta guardada; el cliente la ve con su folio.`,
      choose: result.followUpFolio
        ? `${result.folio} confirmado con lo que hay; lo que falta quedó en ${result.followUpFolio}.`
        : `${result.folio} confirmado según lo que eligió el cliente.`,
      weigh: `${result.folio}: peso anotado; el cliente ya ve el precio (${formatMoney(result.total)}).`,
      complete: `${result.folio} concluido: la venta quedó registrada.`,
      reject: `${result.folio} rechazado.`,
      cancel: `${result.folio} cancelado.`,
    }[dialog.action]
    toast.value?.show(`${message} Avísale con «Avisar por WhatsApp».`)
  } catch (cause) {
    dialog.error = cause instanceof Error && !('isAxiosError' in cause) ? cause.message : getApiErrorMessage(cause)
  } finally {
    dialog.saving = false
  }
}

// Mensaje para el cliente por WhatsApp (se abre con el texto listo; se envía desde el teléfono del rancho).
function whatsappText(order: WebOrder): string {
  const name = order.customerName.split(' ')[0]
  const date = order.scheduledDate ? formatDate(order.scheduledDate) : ''
  const notes = order.responseNotes ? ` ${order.responseNotes}` : ''
  switch (order.status) {
    case 'pending':
      return `Hola ${name}, recibimos tu pedido ${order.folio} de La Cremería San Carlos. En un momento te confirmamos.`
    case 'offered': {
      const have = order.lines.map((line) => `${line.productName}: pediste ${lineAmount(line, line.quantity)}, hay ${lineAmount(line, line.offeredQuantity ?? 0)}`).join('; ')
      const day = order.offerDate ? formatDate(order.offerDate) : ''
      return `Hola ${name}, de tu pedido ${order.folio} no nos alcanza para todo (${have}). ¿Cómo lo quieres? 1) Lo que hay ahora y el resto el ${day}. 2) Todo junto el ${day}. 3) Solo lo que hay. Contéstanos aquí o elige en la página con tu folio.${notes}`
    }
    case 'confirmed': {
      // Con la canasta pesada se manda cuánto pesó y cuánto cuesta; si no, que el precio va según el peso.
      const weighed = order.lines.filter((line) => line.pieces && !line.pendingWeight).map((line) => `${line.productName}: ${line.pieces} ${line.pieces === 1 ? 'pieza' : 'piezas'}, pesaron ${kg(line.kg)} (${formatMoney(line.total)})`)
      const price = order.pendingWeight
        ? ' La canasta por pieza se cobra según lo que pese; te avisamos al pesarla.'
        : `${weighed.length ? ` ${weighed.join('; ')}.` : ''} Total: ${formatMoney(order.total)}.`
      return order.deliveryType === 'delivery'
        ? `Hola ${name}, tu pedido ${order.folio} quedó confirmado para el ${date}, con envío a ${order.deliveryCity} (${formatMoney(order.shippingCost ?? 0)}).${price}${notes}`
        : `Hola ${name}, tu pedido ${order.folio} quedó confirmado y apartado. Pásalo a recoger a Castaños el ${date}.${price}${notes}`
    }
    case 'completed':
      return `¡Gracias ${name}! Tu pedido ${order.folio} ${order.handoff === 'shipped' ? 'ya va en camino' : 'quedó entregado'}. La Cremería San Carlos.`
    case 'rejected':
      return `Hola ${name}, lo sentimos: no pudimos surtir tu pedido ${order.folio}.${notes}`
    default:
      return `Hola ${name}, tu pedido ${order.folio} se canceló.${notes}`
  }
}
const whatsappLink = (order: WebOrder) => {
  const digits = order.phone.replace(/\D/g, '').slice(-10)
  return `https://wa.me/52${digits}?text=${encodeURIComponent(whatsappText(order))}`
}

function addDays(iso: string, days: number): string {
  const day = new Date(`${iso}T12:00:00`)
  day.setDate(day.getDate() + days)
  return day.toISOString().slice(0, 10)
}

function lineAmount(line: WebOrderLine, quantity: number): string {
  if (line.pieces) {
    const pieces = Math.floor(quantity / (line.quantity / line.pieces))
    return `${pieces} ${pieces === 1 ? 'pieza' : 'piezas'}`
  }
  return formatQuantity(quantity, line.saleUnit)
}

const lineShort = (line: WebOrderLine) => line.available !== null && line.available < line.quantity
const choiceLabel: Record<WebOrderChoice, string> = {
  split: 'Lo que había y el resto después',
  later: 'Todo junto después',
  partial: 'Solo lo que había',
}
const offeredKg = (order: WebOrder) => order.lines.reduce((sum, line) => sum + (line.offeredQuantity ?? 0) * (line.quantity ? line.kg / line.quantity : 0), 0)

const handoffLabel = (order: WebOrder) => (order.handoff === 'shipped' ? `Se envió a ${order.deliveryCity}` : 'Se dejó aquí')
const kg = (value: number) => `${value.toLocaleString('es-MX', { maximumFractionDigits: 3 })} kg`
const receivedAt = (value: string) => new Date(value).toLocaleString('es-MX', { day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' })
const maxDate = computed(() => {
  const day = new Date(`${today}T12:00:00`)
  day.setDate(day.getDate() + 60)
  return day.toISOString().slice(0, 10)
})
</script>

<template>
  <UiBasePage fluid title="Pedidos de la página" description="Lo que piden los clientes desde el sitio: confirma y aparta, y al entregar márcalo como dejado aquí o enviado.">
    <template #actions>
      <div class="panel-toolbar">
        <UiButton variant="secondary" @click="load">Actualizar</UiButton>
        <RouterLink class="btn secondary" :to="{ name: 'sales' }">Ventas</RouterLink>
      </div>
    </template>

    <UiLoadError v-if="error" :message="error" @retry="load" />
    <p v-else-if="!orders" aria-busy="true">Cargando…</p>

    <div v-else class="stack">
      <div class="panel-metrics">
        <UiCard metric><UiMetric label="Por confirmar" :value="counts.pending" description="Llegaron de la página" /></UiCard>
        <UiCard metric><UiMetric label="Esperando al cliente" :value="counts.offered" description="Les propusiste opciones" /></UiCard>
        <UiCard metric><UiMetric label="Confirmados" :value="counts.confirmed" description="Apartados, por entregar" /></UiCard>
        <UiCard metric><UiMetric label="Para hoy" :value="counts.dueToday" description="Confirmados con fecha de hoy o antes" /></UiCard>
      </div>

      <p v-if="live" class="panel-muted" role="status" aria-live="polite">{{ live }} La lista se actualizó sola.</p>
      <div class="panel-chips" role="group" aria-label="Estado">
        <UiChip :pressed="filter === 'open'" @click="filter = 'open'">Por atender</UiChip>
        <UiChip :pressed="filter === 'pending'" @click="filter = 'pending'">Por confirmar</UiChip>
        <UiChip :pressed="filter === 'offered'" @click="filter = 'offered'">Esperando al cliente</UiChip>
        <UiChip :pressed="filter === 'confirmed'" @click="filter = 'confirmed'">Confirmados</UiChip>
        <UiChip :pressed="filter === 'completed'" @click="filter = 'completed'">Concluidos</UiChip>
        <UiChip :pressed="filter === 'closed'" @click="filter = 'closed'">Rechazados y cancelados</UiChip>
      </div>

      <p v-if="rows.length === 0" class="panel-muted">No hay pedidos con este filtro.</p>

      <div class="web-orders">
        <UiCard v-for="order in rows" :key="order.id" class="web-order">
          <header class="web-order-head">
            <div>
              <strong class="web-order-folio">{{ order.folio }}</strong>
              <span class="panel-muted"> · {{ receivedAt(order.receivedAt) }}</span>
            </div>
            <UiBadge :tone="statusTone(order.status)">{{ statusLabel[order.status] }}</UiBadge>
          </header>

          <p class="web-order-customer">
            <strong>{{ order.customerName }}</strong> · <a class="panel-link" :href="`tel:${order.phone.replace(/[^0-9+]/g, '')}`">{{ order.phone }}</a>
            <template v-if="order.email"> · {{ order.email }}</template>
          </p>

          <ul class="web-order-lines">
            <li v-for="line in order.lines" :key="line.productId">
              <span>{{ line.productName }}</span>
              <span v-if="line.pieces">
                {{ line.pieces }} {{ line.pieces === 1 ? 'pieza' : 'piezas' }}
                <template v-if="line.pendingWeight"> · <UiBadge tone="warning">Falta pesar</UiBadge></template>
                <template v-else> · pesaron {{ kg(line.kg) }}</template>
              </span>
              <span v-else>{{ formatQuantity(line.quantity, line.saleUnit) }}<template v-if="line.saleUnit === 'piece'"> ({{ kg(line.kg) }})</template></span>
              <span>{{ line.pendingWeight ? `≈ ${formatMoney(line.total)}` : formatMoney(line.total) }}</span>
              <span v-if="order.status === 'offered' && line.offeredQuantity !== null && line.offeredQuantity < line.quantity" class="web-order-stock">
                Al proponer había {{ lineAmount(line, line.offeredQuantity) }}
              </span>
              <span v-else-if="order.status === 'pending' && lineShort(line)" class="web-order-stock web-order-stock--short">
                Solo hay {{ lineAmount(line, line.available ?? 0) }}
              </span>
            </li>
          </ul>
          <p class="web-order-total">
            <span>{{ kg(order.totalKg) }}<template v-if="order.shippingCost !== null"> · envío {{ formatMoney(order.shippingCost) }}</template></span>
            <strong>{{ order.pendingWeight ? `≈ ${formatMoney(order.total)}` : formatMoney(order.total) }}</strong>
          </p>
          <p v-if="order.pendingWeight && order.status !== 'cancelled' && order.status !== 'rejected'" class="panel-muted web-order-note">
            La canasta por pieza va con 5 kg por pieza como estimado. El cliente ve «precio según el peso» hasta que anotes cuánto pesó.
          </p>

          <dl class="web-order-facts">
            <div>
              <dt>Entrega</dt>
              <dd>{{ order.deliveryType === 'delivery' ? `Envío a ${order.deliveryCity}: ${order.deliveryAddress}` : 'Recoge en el rancho' }}</dd>
            </div>
            <div v-if="order.requestedDate"><dt>Pidió para</dt><dd>{{ formatDate(order.requestedDate) }}</dd></div>
            <div v-if="order.scheduledDate">
              <dt>Fecha acordada</dt>
              <dd>
                {{ formatDate(order.scheduledDate) }}
                <UiBadge v-if="order.status === 'confirmed' && order.scheduledDate < today" tone="danger">vencido</UiBadge>
                <UiBadge v-else-if="order.status === 'confirmed' && order.scheduledDate === today" tone="warning">hoy</UiBadge>
              </dd>
            </div>
            <div v-if="order.status === 'offered' && order.offerDate">
              <dt>Propuesta</dt>
              <dd>Hay {{ kg(offeredKg(order)) }} de {{ kg(order.totalKg) }}; lo que falta para el {{ formatDate(order.offerDate) }}</dd>
            </div>
            <div v-if="order.offerChoice && order.status !== 'offered'"><dt>Eligió</dt><dd>{{ choiceLabel[order.offerChoice] }}</dd></div>
            <div v-if="order.originalKg"><dt>Pidió al inicio</dt><dd>{{ kg(order.originalKg) }}</dd></div>
            <div v-if="order.followUpFolio"><dt>Lo que falta</dt><dd>Folio {{ order.followUpFolio }}</dd></div>
            <div v-if="order.parentFolio"><dt>Complemento de</dt><dd>Folio {{ order.parentFolio }}</dd></div>
            <div v-if="order.customerNotes"><dt>Notas del cliente</dt><dd>{{ order.customerNotes }}</dd></div>
            <div v-if="order.responseNotes"><dt>Respuesta</dt><dd>{{ order.responseNotes }}</dd></div>
            <div v-if="order.status === 'completed'"><dt>Cierre</dt><dd>{{ handoffLabel(order) }}</dd></div>
            <div v-if="order.orderId">
              <dt>Venta</dt>
              <dd><RouterLink class="panel-link" :to="{ name: 'sale', params: { id: order.orderId } }">Pedido {{ order.orderId }}</RouterLink></dd>
            </div>
            <div v-else-if="order.status === 'confirmed'"><dt>Queso</dt><dd>No alcanzaba al confirmar: se aparta al entregar.</dd></div>
          </dl>

          <div class="panel-toolbar">
            <a class="btn secondary" :href="whatsappLink(order)" target="_blank" rel="noopener">Avisar por WhatsApp</a>
          </div>
          <UiAlert v-if="order.status === 'pending' && order.short" tone="warning" title="No alcanza la existencia">
            Propón opciones al cliente: lo que hay ahora y el resto otro día, todo junto otro día o solo lo que hay.
          </UiAlert>
          <div v-if="order.status === 'pending' || order.status === 'offered' || order.status === 'confirmed'" class="panel-toolbar">
            <template v-if="order.status === 'pending'">
              <UiButton v-if="order.short" @click="openAction(order, 'offer')">No alcanza: proponer</UiButton>
              <UiButton :variant="order.short ? 'secondary' : 'primary'" @click="openAction(order, 'confirm')">Confirmar y apartar</UiButton>
              <UiButton v-if="!order.short" variant="secondary" @click="openAction(order, 'offer')">No alcanza: proponer</UiButton>
              <UiButton variant="secondary" @click="openAction(order, 'reject')">Rechazar</UiButton>
            </template>
            <template v-else-if="order.status === 'offered'">
              <UiButton @click="openAction(order, 'choose')">Anotar lo que eligió</UiButton>
              <UiButton variant="secondary" @click="openAction(order, 'offer')">Cambiar propuesta</UiButton>
              <UiButton variant="secondary" @click="openAction(order, 'cancel')">Cancelar</UiButton>
            </template>
            <template v-else>
              <UiButton v-if="order.pendingWeight" @click="openAction(order, 'weigh')">Anotar peso</UiButton>
              <UiButton v-else-if="order.lines.some((line) => line.pieces)" variant="secondary" @click="openAction(order, 'weigh')">Corregir peso</UiButton>
              <UiButton :variant="order.pendingWeight ? 'secondary' : 'primary'" @click="openAction(order, 'complete')">{{ order.deliveryType === 'delivery' ? 'Se envió / se entregó' : 'Se dejó aquí' }}</UiButton>
              <UiButton variant="secondary" @click="openAction(order, 'cancel')">Cancelar</UiButton>
            </template>
          </div>
        </UiCard>
      </div>
    </div>

    <UiDialog v-model="dialog.open" :title="dialogTitle">
      <form v-if="dialog.order" id="web-order-action" class="stack" novalidate @submit.prevent="save">
        <p class="panel-muted">{{ dialog.order.customerName }} · {{ dialog.order.pendingWeight ? '≈ ' : '' }}{{ kg(dialog.order.totalKg) }} · {{ dialog.order.pendingWeight ? '≈ ' : '' }}{{ formatMoney(dialog.order.total) }}</p>

        <template v-if="dialog.action === 'confirm'">
          <UiField
            v-model="dialog.date"
            label="Fecha en que queda"
            type="date"
            :min="today"
            :max="maxDate"
            :hint="dialog.order.requestedDate ? `El cliente lo pidió para el ${formatDate(dialog.order.requestedDate)}.` : 'El cliente no pidió día.'"
            required
          />
          <UiField
            v-if="dialog.order.deliveryType === 'delivery'"
            v-model="dialog.shipping"
            label="Costo del envío"
            type="number"
            min="0"
            step="0.01"
            inputmode="decimal"
            :hint="`A ${dialog.order.deliveryCity}: ${dialog.order.deliveryAddress}`"
            required
          />
          <UiField v-model="dialog.notes" as="textarea" label="Mensaje para el cliente (opcional)" maxlength="255" rows="2" hint="Lo ve al consultar su folio." />
          <fieldset v-if="weighLines.length" class="web-order-radios">
            <legend>{{ weighOptional ? 'Peso de la canasta (si ya la pesaste)' : 'Peso de la canasta' }}</legend>
            <UiField
              v-for="line in weighLines"
              :key="line.productId"
              v-model="dialog.weights[line.productId]"
              :label="`${line.productName}: ${line.pieces} ${line.pieces === 1 ? 'pieza' : 'piezas'} (kg en total)`"
              type="number"
              min="0.001"
              step="0.001"
              inputmode="decimal"
              :required="!weighOptional"
              :hint="weighOptional ? 'Si aún no la pesas, déjalo vacío y anótalo después con «Anotar peso».' : `Precio: ${formatMoney(line.unitPrice ?? 0)} el kilo. El cliente ve el total en la página.`"
            />
          </fieldset>

          <p class="panel-muted">Si hay queso, se aparta ya en un encargo de ventas; si no alcanza, se aparta al entregar.</p>
        </template>

        <template v-else-if="dialog.action === 'offer'">
          <ul class="web-order-lines">
            <li v-for="line in dialog.order.lines" :key="line.productId">
              <span>{{ line.productName }}</span>
              <span>Pidió {{ lineAmount(line, line.quantity) }}</span>
              <span :class="{ 'web-order-stock--short': lineShort(line) }">Hay {{ lineAmount(line, Math.min(line.available ?? 0, line.quantity)) }}</span>
            </li>
          </ul>
          <UiField v-model="dialog.date" label="¿Para qué día tendrás lo que falta?" type="date" :min="today" :max="maxDate" required />
          <UiField
            v-if="dialog.order.deliveryType === 'delivery'"
            v-model="dialog.shipping"
            label="Costo del envío"
            type="number"
            min="0"
            step="0.01"
            inputmode="decimal"
            :hint="`A ${dialog.order.deliveryCity}: ${dialog.order.deliveryAddress}. Si elige dividirlo, cada envío lleva este costo.`"
            required
          />
          <UiField v-model="dialog.notes" as="textarea" label="Mensaje para el cliente (opcional)" maxlength="255" rows="2" hint="Lo ve con su folio junto con las opciones." />
          <p class="panel-muted">
            El cliente elige en la página con su folio (o te contesta por WhatsApp y tú lo anotas): lo que hay ahora y el resto ese día, todo junto ese día o solo lo que hay.
          </p>
        </template>

        <template v-else-if="dialog.action === 'choose'">
          <fieldset class="web-order-radios">
            <legend>Lo que eligió el cliente</legend>
            <UiRadio v-model="dialog.choice" name="choice" value="split" :label="`Lo que hay ahora y el resto el ${dialog.order.offerDate ? formatDate(dialog.order.offerDate) : ''}`" />
            <UiRadio v-model="dialog.choice" name="choice" value="later" :label="`Todo junto el ${dialog.order.offerDate ? formatDate(dialog.order.offerDate) : ''}`" />
            <UiRadio v-model="dialog.choice" name="choice" value="partial" label="Solo lo que hay (no se completa)" />
          </fieldset>
          <p class="panel-muted">Lo que hay se vuelve a contar al guardar. Si elige dividirlo, lo que falta queda como otro pedido con el mismo folio y «-R».</p>
        </template>

        <template v-else-if="dialog.action === 'weigh'">
          <fieldset v-if="weighLines.length" class="web-order-radios">
            <legend>{{ weighOptional ? 'Peso de la canasta (si ya la pesaste)' : 'Peso de la canasta' }}</legend>
            <UiField
              v-for="line in weighLines"
              :key="line.productId"
              v-model="dialog.weights[line.productId]"
              :label="`${line.productName}: ${line.pieces} ${line.pieces === 1 ? 'pieza' : 'piezas'} (kg en total)`"
              type="number"
              min="0.001"
              step="0.001"
              inputmode="decimal"
              :required="!weighOptional"
              :hint="weighOptional ? 'Si aún no la pesas, déjalo vacío y anótalo después con «Anotar peso».' : `Precio: ${formatMoney(line.unitPrice ?? 0)} el kilo. El cliente ve el total en la página.`"
            />
          </fieldset>
        </template>

        <template v-else-if="dialog.action === 'complete'">
          <fieldset v-if="weighLines.length" class="web-order-radios">
            <legend>{{ weighOptional ? 'Peso de la canasta (si ya la pesaste)' : 'Peso de la canasta' }}</legend>
            <UiField
              v-for="line in weighLines"
              :key="line.productId"
              v-model="dialog.weights[line.productId]"
              :label="`${line.productName}: ${line.pieces} ${line.pieces === 1 ? 'pieza' : 'piezas'} (kg en total)`"
              type="number"
              min="0.001"
              step="0.001"
              inputmode="decimal"
              :required="!weighOptional"
              :hint="weighOptional ? 'Si aún no la pesas, déjalo vacío y anótalo después con «Anotar peso».' : `Precio: ${formatMoney(line.unitPrice ?? 0)} el kilo. El cliente ve el total en la página.`"
            />
          </fieldset>

          <fieldset class="web-order-radios">
            <legend>¿Cómo se entregó?</legend>
            <UiRadio v-model="dialog.handoff" name="handoff" value="pickup" label="Se dejó aquí (lo recogió)" />
            <UiRadio v-if="dialog.order.deliveryType === 'delivery'" v-model="dialog.handoff" name="handoff" value="shipped" :label="`Se envió a ${dialog.order.deliveryCity}`" />
          </fieldset>
          <UiField v-model="dialog.payment" as="select" label="Forma de pago" :options="paymentOptions" />
          <UiField v-model="dialog.date" label="Fecha de entrega" type="date" :max="today" />
        </template>

        <UiField
          v-else
          v-model="dialog.notes"
          as="textarea"
          :label="dialog.action === 'reject' ? 'Motivo para el cliente' : 'Motivo (opcional)'"
          maxlength="255"
          rows="3"
          :hint="dialog.action === 'cancel' && dialog.order.orderId ? `También se cancela el pedido ${dialog.order.orderId} y se libera el queso.` : 'Lo ve al consultar su folio.'"
        />

        <UiAlert v-if="dialog.error" tone="danger" title="No se guardó">{{ dialog.error }}</UiAlert>
      </form>
      <template #actions>
        <UiButton type="submit" form="web-order-action" :loading="dialog.saving" :variant="dialog.action === 'reject' || dialog.action === 'cancel' ? 'danger' : 'primary'">
          {{ { confirm: 'Confirmar', offer: 'Guardar propuesta', choose: 'Guardar y confirmar', weigh: 'Guardar peso', complete: 'Concluir', reject: 'Rechazar', cancel: 'Cancelar pedido' }[dialog.action] }}
        </UiButton>
        <UiButton variant="secondary" @click="dialog.open = false">Cerrar</UiButton>
      </template>
    </UiDialog>

    <UiToast ref="toast" />
  </UiBasePage>
</template>

<style scoped>
.web-orders { display: grid; gap: 16px; grid-template-columns: repeat(auto-fill, minmax(min(100%, 380px), 1fr)); }
.web-order-head { display: flex; justify-content: space-between; align-items: center; gap: 8px; flex-wrap: wrap; }
.web-order-folio { font-family: var(--font-display); letter-spacing: .03em; }
.web-order-customer { margin: 8px 0; }
.web-order-lines { list-style: none; margin: 0; padding: 0; }
.web-order-lines li { display: grid; grid-template-columns: 1fr auto auto; gap: 12px; padding: 6px 0; border-bottom: 1px solid var(--color-border); font-size: 14px; }
.web-order-total { display: flex; justify-content: space-between; margin: 8px 0; }
.web-order-facts { display: grid; gap: 6px; margin: 0 0 12px; font-size: 14px; }
.web-order-facts div { display: grid; grid-template-columns: 120px 1fr; gap: 8px; }
.web-order-facts dt { color: var(--color-text-secondary); }
.web-order-facts dd { margin: 0; }
.web-order-radios { border: 0; margin: 0; padding: 0; display: grid; gap: 6px; }
.web-order-radios legend { font-weight: 600; margin-bottom: 4px; }
.web-order-note { margin: 0; font-size: 0.86rem; }
.web-order-stock { grid-column: 1 / -1; font-size: 13px; color: var(--color-text-secondary); }
.web-order-stock--short { color: var(--color-danger-text); font-weight: 600; }
</style>
