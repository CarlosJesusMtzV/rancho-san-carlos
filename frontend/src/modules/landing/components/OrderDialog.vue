<script setup lang="ts">
import { computed, reactive, ref, watch } from 'vue'

import { getApiErrorMessage } from '../../../shared/api/errors'
import { UiAlert, UiButton, UiDialog, UiField, UiRadio } from '../../../shared/components'
import { lookupOrder, sendOrder } from '../api/publicOrders'
import { formatPrice } from '../composables/useOrder'
import type { OrderLine, PublicOrderStatus } from '../types/catalog'

// Las mismas reglas que valida la API (WebOrdersService).
const IMMEDIATE_MAX_KG = 4
const DATE_MAX_KG = 10
const MAX_DAYS_AHEAD = 2
const DELIVERY_MIN_KG = 6
const CITIES = ['Monclova', 'Frontera']

const open = defineModel<boolean>({ default: false })
const props = defineProps<{ lines: OrderLine[]; total: number; totalKg: number; hasQuotes: boolean; summary: () => string }>()
const emit = defineEmits<{ add: [key: string]; decrease: [key: string]; remove: [key: string]; clear: [] }>()

type Step = 'cart' | 'form' | 'sent' | 'lookup'
const step = ref<Step>('cart')
const sending = ref(false)
const error = ref('')
const sent = ref<PublicOrderStatus | null>(null)
const copyState = ref<'idle' | 'copied' | 'failed'>('idle')

const form = reactive({
  name: '',
  phone: '',
  email: '',
  deliveryType: 'pickup' as 'pickup' | 'delivery',
  city: 'Monclova',
  address: '',
  date: '',
  notes: '',
  website: '',
})
const lookup = reactive({ folio: '', phone: '', loading: false, error: '', result: null as PublicOrderStatus | null })

const cheeseLines = computed(() => props.lines.filter((line) => line.kg !== null))
const livestockLines = computed(() => props.lines.filter((line) => line.kg === null))
const kgLabel = computed(() => `${props.totalKg.toLocaleString('es-MX', { maximumFractionDigits: 3 })} kg`)
const needsDate = computed(() => props.totalKg > IMMEDIATE_MAX_KG && props.totalKg <= DATE_MAX_KG)
const canShip = computed(() => props.totalKg > DELIVERY_MIN_KG)
const ruleText = computed(() => {
  if (props.totalKg <= IMMEDIATE_MAX_KG) return 'Hasta 4 kg: te confirmamos si hay queso y te lo apartamos para hoy.'
  if (props.totalKg <= DATE_MAX_KG) return `De 4 a 10 kg: elige el día (de hoy a ${MAX_DAYS_AHEAD} días) y espera nuestra confirmación.`
  return 'Más de 10 kg: nosotros te decimos para qué día puede quedar.'
})
const cityOptions = CITIES.map((city) => ({ value: city, label: city }))

function isoDate(offset: number): string {
  const day = new Date()
  day.setDate(day.getDate() + offset)
  return `${day.getFullYear()}-${String(day.getMonth() + 1).padStart(2, '0')}-${String(day.getDate()).padStart(2, '0')}`
}
const minDate = computed(() => isoDate(0))
const maxDate = computed(() => isoDate(MAX_DAYS_AHEAD))

watch(open, (value) => {
  if (!value) return
  step.value = props.lines.length === 0 && sent.value ? 'sent' : 'cart'
  copyState.value = 'idle'
  error.value = ''
})
watch(canShip, (value) => {
  if (!value) form.deliveryType = 'pickup'
})

function buildItems(): { sku: string; quantity: number }[] {
  const bySku = new Map<string, number>()
  for (const line of cheeseLines.value) {
    // La canasta se pide en kilos; panela y asadero, en piezas.
    const amount = line.sku === 'QSO-CAN' ? (line.kg ?? 0) * line.quantity : line.quantity
    bySku.set(line.sku, (bySku.get(line.sku) ?? 0) + amount)
  }
  return [...bySku].map(([sku, quantity]) => ({ sku, quantity: Math.round(quantity * 1000) / 1000 }))
}

function buildNotes(): string | null {
  const parts = [form.notes.trim()]
  const wheels = cheeseLines.value.filter((line) => line.sku === 'QSO-CAN').map((line) => `${line.quantity} × ${line.presentationLabel.toLowerCase()}`)
  if (wheels.length) parts.push(`Canasta: ${wheels.join(', ')}`)
  if (livestockLines.value.length) parts.push(`También me interesa: ${livestockLines.value.map((line) => line.presentationLabel).join(', ')}`)
  const text = parts.filter(Boolean).join('. ')
  return text ? text.slice(0, 255) : null
}

function validate(): string {
  if (!form.name.trim()) return 'Escribe tu nombre.'
  if (form.phone.replace(/\D/g, '').length < 10) return 'Escribe un teléfono de 10 dígitos para confirmarte.'
  if (needsDate.value && !form.date) return 'Elige para qué día lo quieres.'
  if (form.deliveryType === 'delivery' && !form.address.trim()) return 'Escribe la dirección de entrega.'
  return ''
}

async function submit(): Promise<void> {
  if (sending.value) return
  error.value = validate()
  if (error.value) return
  sending.value = true
  try {
    sent.value = await sendOrder({
      customerName: form.name.trim(),
      phone: form.phone.trim(),
      email: form.email.trim() || null,
      deliveryType: form.deliveryType,
      deliveryCity: form.deliveryType === 'delivery' ? form.city : null,
      deliveryAddress: form.deliveryType === 'delivery' ? form.address.trim() : null,
      requestedDate: needsDate.value ? form.date : null,
      notes: buildNotes(),
      items: buildItems(),
      website: form.website,
    })
    lookup.folio = sent.value.folio
    lookup.phone = form.phone
    lookup.result = null
    emit('clear')
    step.value = 'sent'
  } catch (cause) {
    error.value = getApiErrorMessage(cause)
  } finally {
    sending.value = false
  }
}

async function findOrder(): Promise<void> {
  lookup.error = ''
  lookup.result = null
  if (!lookup.folio.trim() || lookup.phone.replace(/\D/g, '').length < 10) {
    lookup.error = 'Escribe el folio y el teléfono con que hiciste el pedido.'
    return
  }
  lookup.loading = true
  try {
    lookup.result = await lookupOrder(lookup.folio, lookup.phone)
  } catch (cause) {
    lookup.error = getApiErrorMessage(cause)
  } finally {
    lookup.loading = false
  }
}

async function copySummary(): Promise<void> {
  try {
    await navigator.clipboard.writeText(props.summary())
    copyState.value = 'copied'
  } catch {
    copyState.value = 'failed'
  }
}

function formatDay(value: string | null): string {
  return value ? new Date(`${value}T12:00:00`).toLocaleDateString('es-MX', { weekday: 'long', day: 'numeric', month: 'long' }) : ''
}

const titles: Record<Step, string> = {
  cart: 'Tu pedido directo del rancho',
  form: 'Tus datos para apartar',
  sent: 'Pedido recibido',
  lookup: 'Consulta tu pedido',
}
</script>

<template>
  <UiDialog v-model="open" :title="titles[step]" class="lp-order">
    <!-- 1. Carrito -->
    <template v-if="step === 'cart'">
      <p v-if="lines.length === 0">Aún no has agregado quesos ni solicitudes de ganado.</p>
      <template v-else>
        <ul class="lp-order-lines">
          <li v-for="line in lines" :key="line.key">
            <div>
              <strong>{{ line.productName }}</strong>
              <span>{{ line.price === null ? `${line.presentationLabel} · Por cotizar` : `${line.presentationLabel} · ${formatPrice(line.price)}` }}</span>
            </div>
            <div class="lp-order-qty">
              <template v-if="line.price !== null">
                <button type="button" :aria-label="`Quitar una unidad de ${line.productName}`" @click="emit('decrease', line.key)">−</button>
                <span aria-live="polite">{{ line.quantity }}</span>
                <button type="button" :aria-label="`Agregar una unidad de ${line.productName}`" @click="emit('add', line.key)">+</button>
              </template>
              <button type="button" class="lp-order-remove" @click="emit('remove', line.key)">Quitar</button>
            </div>
          </li>
        </ul>
        <p class="lp-order-total">
          <span>Total estimado<template v-if="cheeseLines.length"> · {{ kgLabel }}</template></span>
          <strong>{{ formatPrice(total) }}</strong>
        </p>
        <p class="lp-order-hint">
          <template v-if="cheeseLines.length">La canasta se pesa al entregar y el total puede variar unos pesos.</template>
          <template v-if="hasQuotes"> El ganado se cotiza por separado y no se suma.</template>
        </p>
        <UiAlert v-if="cheeseLines.length" tone="info" title="Cómo apartamos">{{ ruleText }}</UiAlert>
        <UiAlert v-else tone="info" title="El ganado se cotiza por teléfono">Copia el resumen y mándalo al rancho; te llamamos con el precio.</UiAlert>
        <UiAlert v-if="copyState === 'copied'" tone="success" title="Resumen copiado">Pégalo en un mensaje para enviarlo al rancho.</UiAlert>
        <UiAlert v-else-if="copyState === 'failed'" tone="warning" title="No se pudo copiar">Tu navegador bloqueó el portapapeles.</UiAlert>
      </template>
      <p class="lp-order-link"><button type="button" @click="step = 'lookup'">¿Ya hiciste un pedido? Consulta su estado</button></p>
    </template>

    <!-- 2. Datos del cliente -->
    <form v-else-if="step === 'form'" id="lp-order-form" class="lp-order-form" novalidate @submit.prevent="submit">
      <p class="lp-order-hint">{{ kgLabel }} de queso · {{ ruleText }}</p>
      <UiField v-model="form.name" label="Nombre" autocomplete="name" maxlength="120" required />
      <UiField v-model="form.phone" label="Teléfono" type="tel" autocomplete="tel" inputmode="tel" maxlength="20" hint="Te llamamos o escribimos a este número para confirmar." required />
      <UiField v-model="form.email" label="Correo (opcional)" type="email" autocomplete="email" maxlength="254" />
      <UiField v-if="needsDate" v-model="form.date" label="¿Para qué día?" type="date" :min="minDate" :max="maxDate" required />
      <fieldset class="lp-order-delivery">
        <legend>Entrega</legend>
        <UiRadio v-model="form.deliveryType" name="lp-delivery" value="pickup" label="Lo recojo en el rancho (Castaños)" />
        <UiRadio v-model="form.deliveryType" name="lp-delivery" value="delivery" :disabled="!canShip" label="Envío a Monclova o Frontera, con costo extra" />
        <p v-if="!canShip" class="lp-order-hint">El envío es para pedidos de más de {{ DELIVERY_MIN_KG }} kg.</p>
      </fieldset>
      <template v-if="form.deliveryType === 'delivery'">
        <UiField v-model="form.city" as="select" label="Ciudad" :options="cityOptions" />
        <UiField v-model="form.address" label="Dirección de entrega" autocomplete="street-address" maxlength="255" hint="Te cotizamos el envío al confirmar." required />
      </template>
      <UiField v-model="form.notes" as="textarea" label="Notas (opcional)" maxlength="180" rows="2" />
      <div class="lp-order-trap" aria-hidden="true">
        <label>No llenar <input v-model="form.website" tabindex="-1" autocomplete="off" /></label>
      </div>
      <UiAlert v-if="error" tone="danger" title="Revisa tu pedido">{{ error }}</UiAlert>
    </form>

    <!-- 3. Enviado -->
    <template v-else-if="step === 'sent' && sent">
      <p class="lp-order-folio"><span>Tu folio</span><strong>{{ sent.folio }}</strong></p>
      <UiAlert tone="success" title="Lo recibimos">{{ sent.message }}</UiAlert>
      <p class="lp-order-hint">Guarda el folio: con él y tu teléfono puedes ver si ya está confirmado.</p>
    </template>

    <!-- 4. Consulta -->
    <form v-else class="lp-order-form" novalidate @submit.prevent="findOrder">
      <UiField v-model="lookup.folio" label="Folio" placeholder="SC-261201-001" autocapitalize="characters" />
      <UiField v-model="lookup.phone" label="Teléfono" type="tel" inputmode="tel" />
      <UiButton type="submit" :loading="lookup.loading">Consultar</UiButton>
      <UiAlert v-if="lookup.error" tone="warning" title="No lo encontramos">{{ lookup.error }}</UiAlert>
      <div v-if="lookup.result" class="lp-order-status" aria-live="polite">
        <p><strong>{{ lookup.result.folio }}</strong> · {{ lookup.result.statusLabel }}</p>
        <p>{{ lookup.result.message }}</p>
        <p v-if="lookup.result.scheduledDate">Fecha: {{ formatDay(lookup.result.scheduledDate) }}</p>
        <p v-if="lookup.result.responseNotes">Mensaje del rancho: {{ lookup.result.responseNotes }}</p>
      </div>
    </form>

    <template #actions>
      <template v-if="step === 'cart' && lines.length">
        <UiButton v-if="cheeseLines.length" @click="step = 'form'">Apartar mi pedido</UiButton>
        <UiButton variant="secondary" @click="copySummary">Copiar resumen</UiButton>
        <UiButton variant="danger" @click="emit('clear')">Vaciar</UiButton>
      </template>
      <template v-else-if="step === 'form'">
        <UiButton type="submit" form="lp-order-form" :loading="sending">Enviar pedido</UiButton>
        <UiButton variant="secondary" @click="step = 'cart'">Volver</UiButton>
      </template>
      <UiButton v-else-if="step === 'sent'" variant="secondary" @click="step = 'lookup'">Ver estado</UiButton>
      <UiButton v-else-if="step === 'lookup'" variant="secondary" @click="step = 'cart'">Volver al pedido</UiButton>
      <UiButton variant="secondary" @click="open = false">Cerrar</UiButton>
    </template>
  </UiDialog>
</template>
