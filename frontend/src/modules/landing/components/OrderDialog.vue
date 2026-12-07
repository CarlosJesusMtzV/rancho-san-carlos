<script setup lang="ts">
import { computed, reactive, ref, watch } from 'vue'

import { getApiErrorMessage } from '../../../shared/api/errors'
import { UiAlert, UiButton, UiDialog, UiField, UiRadio } from '../../../shared/components'
import { chooseOrder, getOrderRules, lookupOrder, sendOrder } from '../api/publicOrders'
import { formatPrice, lineKg, lineTotal, weighLater } from '../composables/useOrder'
import { forgetOrder, loadSavedOrders, saveOrder } from '../composables/savedOrders'
import { liveOrderStatus, watchOrderLive } from '../composables/orderLive'
import type { OrderChoice, OrderLine, PublicOrderStatus } from '../types/catalog'
import OrderStatusCard from './OrderStatusCard.vue'

// Las mismas reglas que valida la API (WebOrdersService).
const MAX_DAYS_AHEAD = 30
const DELIVERY_MIN_KG = 6
const CITIES = ['Monclova', 'Frontera']

const open = defineModel<boolean>({ default: false })
const props = defineProps<{ lines: OrderLine[]; total: number; totalKg: number; hasQuotes: boolean; summary: () => string; describe: (line: OrderLine) => string }>()
const emit = defineEmits<{
  add: [key: string]
  decrease: [key: string]
  remove: [key: string]
  clear: []
  setMode: [key: string, mode: 'piece' | 'kg']
  setKg: [key: string, value: number]
  prices: [map: Record<string, number | null>]
}>()

type Step = 'cart' | 'form' | 'sent' | 'lookup'
const step = ref<Step>('cart')
const sending = ref(false)
const error = ref('')
const sent = ref<PublicOrderStatus | null>(null)
const copyState = ref<'idle' | 'copied' | 'failed'>('idle')
const pricesLoaded = ref(false)
const openOn = ref<Step | null>(null)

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
const mine = ref<PublicOrderStatus[]>([])
const choosing = reactive({ folio: '', errorFolio: '', error: '' })

const cheeseLines = computed(() => props.lines.filter((line) => line.kg !== null))
const livestockLines = computed(() => props.lines.filter((line) => line.kg === null))
const kgText = (value: number) => `${value.toLocaleString('es-MX', { maximumFractionDigits: 3 })} kg`
// Kilos con precio; la canasta por pieza se cuenta en piezas porque su peso aún no se sabe.
const canastaPieces = computed(() => cheeseLines.value.filter(weighLater).reduce((sum, line) => sum + line.quantity, 0))
const kgLabel = computed(() => {
  const kg = cheeseLines.value.filter((line) => !weighLater(line)).reduce((sum, line) => sum + lineKg(line), 0)
  const parts = [kg > 0 ? kgText(Math.round(kg * 1000) / 1000) : '', canastaPieces.value ? `${canastaPieces.value} ${canastaPieces.value === 1 ? 'pieza' : 'piezas'} de canasta` : '']
  return parts.filter(Boolean).join(' + ')
})
const canShip = computed(() => props.totalKg > DELIVERY_MIN_KG)
const hasCanastaPieces = computed(() => cheeseLines.value.some((line) => line.byKg && line.mode === 'piece'))
const cityOptions = CITIES.map((city) => ({ value: city, label: city }))

function isoDate(offset: number): string {
  const day = new Date()
  day.setDate(day.getDate() + offset)
  return `${day.getFullYear()}-${String(day.getMonth() + 1).padStart(2, '0')}-${String(day.getDate()).padStart(2, '0')}`
}
const minDate = computed(() => isoDate(0))
const maxDate = computed(() => isoDate(MAX_DAYS_AHEAD))

// Precios vigentes del sistema (los mismos del panel de ventas).
async function loadPrices(): Promise<void> {
  if (pricesLoaded.value) return
  try {
    const rules = await getOrderRules()
    emit('prices', Object.fromEntries(rules.products.map((product) => [product.sku, product.unitPrice])))
    pricesLoaded.value = true
  } catch {
    // Sin conexión se quedan los precios de la página; la API valida al enviar.
  }
}

async function loadMine(): Promise<void> {
  const saved = loadSavedOrders()
  const found = await Promise.all(saved.map((item) => lookupOrder(item.folio, item.phone).catch(() => null)))
  mine.value = found.filter((item): item is PublicOrderStatus => item !== null)
}

watch(open, (value) => {
  if (!value) return
  step.value = openOn.value ?? (props.lines.length === 0 && sent.value ? 'sent' : 'cart')
  openOn.value = null
  copyState.value = 'idle'
  error.value = ''
  void loadPrices()
})
watch(canShip, (value) => {
  if (!value) form.deliveryType = 'pickup'
})
watch(step, (value) => {
  if (value === 'lookup') void loadMine()
})

function buildItems(): { sku: string; quantity?: number; pieces?: number }[] {
  return cheeseLines.value.map((line) =>
    line.byKg && line.mode === 'piece' ? { sku: line.sku, pieces: line.quantity } : { sku: line.sku, quantity: line.quantity },
  )
}

function buildNotes(): string | null {
  const parts = [form.notes.trim()]
  if (livestockLines.value.length) parts.push(`También me interesa: ${livestockLines.value.map((line) => line.presentationLabel).join(', ')}`)
  const text = parts.filter(Boolean).join('. ')
  return text ? text.slice(0, 255) : null
}

function validate(): string {
  if (!form.name.trim()) return 'Escribe tu nombre.'
  if (form.phone.replace(/\D/g, '').length < 10) return 'Escribe un teléfono de 10 dígitos para confirmarte.'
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
      requestedDate: form.date || null,
      notes: buildNotes(),
      items: buildItems(),
      website: form.website,
    })
    saveOrder({ folio: sent.value.folio, phone: form.phone.trim() })
    void watchOrderLive(sent.value.folio, form.phone.trim())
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
    saveOrder({ folio: lookup.result.folio, phone: lookup.phone.trim() })
    void watchOrderLive(lookup.result.folio, lookup.phone.trim())
  } catch (cause) {
    lookup.error = getApiErrorMessage(cause)
  } finally {
    lookup.loading = false
  }
}

// El cliente elige qué hacer cuando no alcanzaba; el complemento (folio con -R) también se recuerda.
async function choose(order: PublicOrderStatus, choice: OrderChoice): Promise<void> {
  const phone = order.folio === lookup.result?.folio ? lookup.phone : loadSavedOrders().find((item) => item.folio === order.folio)?.phone
  if (!phone || choosing.folio) return
  choosing.folio = order.folio
  choosing.errorFolio = ''
  try {
    const updated = await chooseOrder(order.folio, phone, choice)
    if (lookup.result?.folio === updated.folio) lookup.result = updated
    if (sent.value?.folio === updated.folio) sent.value = updated
    if (updated.followUpFolio) {
      saveOrder({ folio: updated.followUpFolio, phone: phone.trim() })
      void watchOrderLive(updated.followUpFolio, phone.trim())
    }
    saveOrder({ folio: updated.folio, phone: phone.trim() })
    await loadMine()
  } catch (cause) {
    choosing.error = getApiErrorMessage(cause)
    choosing.errorFolio = order.folio
  } finally {
    choosing.folio = ''
  }
}

// Respuesta del rancho en vivo: se reemplaza donde se esté mostrando ese pedido.
watch(liveOrderStatus, (status) => {
  if (!status) return
  mine.value = mine.value.map((item) => (item.folio === status.folio ? status : item))
  if (lookup.result?.folio === status.folio) lookup.result = status
  if (sent.value?.folio === status.folio) sent.value = status
})

function forget(folio: string): void {
  forgetOrder(folio)
  mine.value = mine.value.filter((item) => item.folio !== folio)
}

async function copySummary(): Promise<void> {
  try {
    await navigator.clipboard.writeText(props.summary())
    copyState.value = 'copied'
  } catch {
    copyState.value = 'failed'
  }
}


const titles: Record<Step, string> = {
  cart: 'Tu pedido directo del rancho',
  form: 'Tus datos para apartar',
  sent: 'Pedido recibido',
  lookup: 'Mis pedidos',
}

defineExpose({
  showMine: () => {
    openOn.value = 'lookup'
    open.value = true
  },
})
</script>

<template>
  <UiDialog v-model="open" :title="titles[step]" class="lp-order">
    <!-- 1. Carrito -->
    <template v-if="step === 'cart'">
      <p v-if="lines.length === 0">Aún no has agregado quesos ni solicitudes de ganado.</p>
      <template v-else>
        <ul class="lp-order-lines">
          <li v-for="line in lines" :key="line.key">
            <div class="lp-order-line-text">
              <strong>{{ line.productName }}</strong>
              <span v-if="line.price === null">{{ line.presentationLabel }} · Por cotizar</span>
              <span v-else-if="weighLater(line)">
                {{ formatPrice(line.price) }} el kilo · <strong>Precio a decidir por el peso</strong>
              </span>
              <span v-else-if="line.byKg">
                {{ formatPrice(line.price) }} el kilo · {{ kgText(lineKg(line)) }} ≈ <strong>{{ formatPrice(lineTotal(line)) }}</strong>
              </span>
              <span v-else>{{ formatPrice(line.price) }} la pieza de {{ line.kg === 1 ? '1 kg' : '500 g' }} · <strong>{{ formatPrice(lineTotal(line)) }}</strong></span>
            </div>
            <div class="lp-order-qty">
              <div v-if="line.byKg" class="lp-order-mode" role="group" :aria-label="`Pedir ${line.productName} por`">
                <button type="button" :aria-pressed="line.mode === 'piece'" @click="emit('setMode', line.key, 'piece')">Piezas</button>
                <button type="button" :aria-pressed="line.mode === 'kg'" @click="emit('setMode', line.key, 'kg')">Kilos</button>
              </div>
              <template v-if="line.price !== null">
                <button type="button" :aria-label="`Quitar de ${line.productName}`" @click="emit('decrease', line.key)">−</button>
                <input
                  v-if="line.byKg && line.mode === 'kg'"
                  class="lp-order-kg"
                  type="number"
                  min="0.5"
                  max="300"
                  step="0.5"
                  inputmode="decimal"
                  :value="line.quantity"
                  :aria-label="`Kilos de ${line.productName}`"
                  @change="emit('setKg', line.key, Number(($event.target as HTMLInputElement).value))"
                />
                <span v-else aria-live="polite">{{ line.quantity }}</span>
                <button type="button" :aria-label="`Agregar a ${line.productName}`" @click="emit('add', line.key)">+</button>
              </template>
              <button type="button" class="lp-order-remove" @click="emit('remove', line.key)">Quitar</button>
            </div>
          </li>
        </ul>
        <p class="lp-order-total">
          <span>Total estimado<template v-if="cheeseLines.length"> · {{ kgLabel }}</template></span>
          <strong>{{ hasCanastaPieces && total === 0 ? 'Según el peso' : formatPrice(total) }}<template v-if="hasCanastaPieces && total > 0"> + canasta</template></strong>
        </p>
        <p class="lp-order-hint">
          <template v-if="hasCanastaPieces">La canasta por pieza no tiene peso fijo: la pesamos y te avisamos cuánto pesó y cuánto cuesta.</template>
          <template v-if="hasQuotes"> El ganado se cotiza por separado y no se suma.</template>
        </p>
        <UiAlert v-if="!cheeseLines.length" tone="info" title="El ganado se cotiza por teléfono">Copia el resumen y mándalo al rancho; te llamamos con el precio.</UiAlert>
        <UiAlert v-if="copyState === 'copied'" tone="success" title="Resumen copiado">Pégalo en un mensaje para enviarlo al rancho.</UiAlert>
        <UiAlert v-else-if="copyState === 'failed'" tone="warning" title="No se pudo copiar">Tu navegador bloqueó el portapapeles.</UiAlert>
      </template>
      <p class="lp-order-link"><button type="button" @click="step = 'lookup'">¿Ya hiciste un pedido? Mira si ya te contestamos</button></p>
    </template>

    <!-- 2. Datos del cliente -->
    <form v-else-if="step === 'form'" id="lp-order-form" class="lp-order-form" novalidate @submit.prevent="submit">
      <p class="lp-order-hint">{{ kgLabel }} de queso · {{ hasCanastaPieces ? (total > 0 ? `${formatPrice(total)} estimado + la canasta según su peso` : 'precio según el peso') : `${formatPrice(total)} estimado` }}</p>
      <UiField v-model="form.name" label="Nombre" autocomplete="name" maxlength="120" required />
      <UiField v-model="form.phone" label="Teléfono" type="tel" autocomplete="tel" inputmode="tel" maxlength="20" hint="Te llamamos o escribimos a este número para confirmar." required />
      <UiField v-model="form.email" label="Correo (opcional)" type="email" autocomplete="email" maxlength="254" />
      <UiField v-model="form.date" label="¿Para qué día? (opcional)" type="date" :min="minDate" :max="maxDate" hint="Si no eliges, te decimos para cuándo queda." />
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
      <UiAlert v-if="sent.status === 'pending'" tone="success" title="Lo recibimos">{{ sent.message }}</UiAlert>
      <OrderStatusCard
        v-else
        :order="sent"
        :busy="choosing.folio === sent.folio"
        :error="choosing.errorFolio === sent.folio ? choosing.error : ''"
        @choose="choose(sent, $event)"
      />
      <p class="lp-order-hint">
        Te contestamos por teléfono o WhatsApp. Este navegador recuerda tu pedido: al volver a la página verás si ya lo confirmamos.
        Desde otro teléfono, consúltalo con el folio y tu número.
      </p>
    </template>

    <!-- 4. Mis pedidos y consulta -->
    <div v-else class="lp-order-form">
      <ul v-if="mine.length" class="lp-order-mine" aria-live="polite">
        <li v-for="item in mine" :key="item.folio">
          <OrderStatusCard :order="item" :busy="choosing.folio === item.folio" :error="choosing.errorFolio === item.folio ? choosing.error : ''" @choose="choose(item, $event)" />
          <button type="button" class="lp-order-forget" @click="forget(item.folio)">Quitar de esta lista</button>
        </li>
      </ul>
      <form class="lp-order-form" novalidate @submit.prevent="findOrder">
        <p class="lp-order-hint">{{ mine.length ? '¿Otro pedido? Consúltalo' : 'Consulta tu pedido' }} con el folio y el teléfono con que lo hiciste.</p>
        <UiField v-model="lookup.folio" label="Folio" placeholder="SC-261201-001" autocapitalize="characters" />
        <UiField v-model="lookup.phone" label="Teléfono" type="tel" inputmode="tel" />
        <UiButton type="submit" :loading="lookup.loading">Consultar</UiButton>
        <UiAlert v-if="lookup.error" tone="warning" title="No lo encontramos">{{ lookup.error }}</UiAlert>
        <OrderStatusCard
          v-if="lookup.result && !mine.some((item) => item.folio === lookup.result?.folio)"
          :order="lookup.result"
          :busy="choosing.folio === lookup.result.folio"
          :error="choosing.errorFolio === lookup.result.folio ? choosing.error : ''"
          @choose="choose(lookup.result, $event)"
        />
      </form>
    </div>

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
