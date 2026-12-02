<script setup lang="ts">
import { computed, onMounted, reactive, ref, watch } from 'vue'
import { RouterLink, useRoute, useRouter } from 'vue-router'

import { getApiErrorMessage } from '../../../shared/api/errors'
import { can } from '../../../shared/auth/session'
import { UiAlert, UiBasePage, UiButton, UiCard, UiDialog, UiField, UiLoadError, UiToast } from '../../../shared/components'
import { addDays, formatDate, todayIso } from '../../../shared/utils/format'
import { createBatch, deleteBatch, getBatch, getCatalog, listAvailableMilk, updateBatch } from '../api/cheeseApi'
import { formatQuantity, unitLabel } from '../data/labels'
import type { AvailableMilk, CheeseBatch, CheeseProduct } from '../types/cheese'

const route = useRoute()
const router = useRouter()
const toast = ref<InstanceType<typeof UiToast> | null>(null)
const today = todayIso()

const editId = computed(() => (route.params.id ? Number(route.params.id) : null))
const batch = ref<CheeseBatch | null>(null)
const products = ref<CheeseProduct[]>([])
const milk = ref<AvailableMilk[]>([])
const loadingMilk = ref(false)
const loadError = ref('')
const ready = ref(false)

// Por cada leche disponible: si va en la tanda y cuántos litros (clave «own-3» o «purchase-5»).
const form = reactive({
  madeOn: today,
  notes: '',
  use: {} as Record<string, boolean>,
  liters: {} as Record<string, string>,
  quantities: {} as Record<number, string>,
  pieces: {} as Record<number, string>,
})
const saveError = ref('')
const saving = ref(false)
const deleteOpen = ref(false)
const deleting = ref(false)
const deleteError = ref('')

const keyOf = (item: { source: string; id: number }) => `${item.source}-${item.id}`
const chosen = computed(() => milk.value.filter((item) => form.use[keyOf(item)]))
const totalLiters = computed(() => chosen.value.reduce((sum, item) => sum + (Number(form.liters[keyOf(item)]) || 0), 0))
const ownLiters = computed(() => chosen.value.filter((item) => item.source === 'own').reduce((sum, item) => sum + (Number(form.liters[keyOf(item)]) || 0), 0))
const milkLabel = (item: AvailableMilk) =>
  item.source === 'own'
    ? `Ordeña del ${formatDate(item.date)} · ${item.goatCount} ${item.goatCount === 1 ? 'cabra' : 'cabras'}`
    : `Leche comprada a ${item.supplierName} · ${formatDate(item.date)}`
const litersFormat = new Intl.NumberFormat('es-MX', { maximumFractionDigits: 2 })
const liters = (value: number) => `${litersFormat.format(value)} L`
const consumed = (productId: number) => batch.value?.outputs.find((output) => output.productId === productId)?.consumed ?? 0

// Al cambiar la fecha se buscan la leche de ese día y de hasta 2 días antes; se marca toda la que queda.
async function loadMilk(): Promise<void> {
  if (!form.madeOn) return
  loadingMilk.value = true
  try {
    milk.value = await listAvailableMilk(form.madeOn, batch.value?.id)
    const current = new Map((batch.value?.milk ?? []).map((item) => [`${item.source}-${item.sourceId}`, item.liters]))
    // Desde una ordeña (?ordena=) solo viene marcada esa; si no, toda la leche disponible.
    const fromLot = Number(route.query.ordena) || null
    const preselect = (item: AvailableMilk) => (batch.value ? current.has(keyOf(item)) : fromLot ? item.source === 'own' && item.id === fromLot : true)
    form.use = Object.fromEntries(milk.value.map((item) => [keyOf(item), preselect(item)]))
    form.liters = Object.fromEntries(milk.value.map((item) => [keyOf(item), String(current.get(keyOf(item)) ?? item.availableLiters)]))
  } catch (cause) {
    saveError.value = getApiErrorMessage(cause)
  } finally {
    loadingMilk.value = false
  }
}

watch(() => form.madeOn, () => {
  if (ready.value && !batch.value) void loadMilk()
})

function fill(detail: CheeseBatch): void {
  batch.value = detail
  Object.assign(form, { madeOn: detail.madeOn, notes: detail.notes ?? '' })
  form.quantities = Object.fromEntries(products.value.map((product) => {
    const output = detail.outputs.find((item) => item.productId === product.id)
    return [product.id, output ? String(output.quantity) : '']
  }))
  form.pieces = Object.fromEntries(products.value.map((product) => {
    const output = detail.outputs.find((item) => item.productId === product.id)
    return [product.id, output?.pieces ? String(output.pieces) : '']
  }))
}

async function load(): Promise<void> {
  loadError.value = ''
  try {
    const catalog = await getCatalog()
    products.value = catalog.ownCheeses
    form.quantities = Object.fromEntries(catalog.ownCheeses.map((product) => [product.id, '']))
    form.pieces = Object.fromEntries(catalog.ownCheeses.map((product) => [product.id, '']))
    if (editId.value) {
      fill(await getBatch(editId.value))
    } else if (typeof route.query.fecha === 'string') {
      form.madeOn = route.query.fecha
    }
    await loadMilk()
    ready.value = true
  } catch (cause) {
    loadError.value = getApiErrorMessage(cause)
  }
}

function validate(): string {
  if (!form.madeOn) return 'Indica la fecha de elaboración.'
  if (chosen.value.length === 0) return 'Marca la leche de la tanda: una ordeña o una compra de leche.'
  for (const item of chosen.value) {
    const value = Number(form.liters[keyOf(item)])
    if (!(value > 0)) return `Indica los litros de ${milkLabel(item).toLowerCase()}.`
    if (value > item.availableLiters) return `De ${milkLabel(item).toLowerCase()} quedan ${liters(item.availableLiters)}.`
  }
  const outputs = products.value.filter((product) => form.quantities[product.id])
  if (outputs.length === 0) return 'Indica lo que salió: kg de canasta o piezas de panela.'
  for (const product of outputs) {
    const value = Number(form.quantities[product.id])
    if (!(value > 0)) return `La cantidad de ${product.name} debe ser mayor que 0.`
    if (product.saleUnit === 'piece' && !Number.isInteger(value)) return `${product.name} se cuenta en piezas enteras.`
    const pieces = form.pieces[product.id]
    if (product.saleUnit === 'kg' && pieces && !(Number.isInteger(Number(pieces)) && Number(pieces) > 0)) return `Las piezas de ${product.name} deben ser un número entero mayor que 0.`
  }
  return ''
}

async function save(): Promise<void> {
  if (saving.value) return
  saveError.value = validate()
  if (saveError.value) return
  saving.value = true
  const input = {
    madeOn: form.madeOn,
    milk: chosen.value.map((item) => ({
      ...(item.source === 'own' ? { milkLotId: item.id } : { milkPurchaseId: item.id }),
      liters: Number(form.liters[keyOf(item)]),
    })),
    outputs: products.value
      .filter((product) => form.quantities[product.id])
      .map((product) => ({
        productId: product.id,
        quantity: Number(form.quantities[product.id]),
        pieces: product.saleUnit === 'kg' && form.pieces[product.id] ? Number(form.pieces[product.id]) : null,
      })),
    notes: form.notes.trim() || null,
  }
  try {
    if (batch.value) {
      fill(await updateBatch(batch.value.id, input))
      toast.value?.show('Tanda actualizada.')
    } else {
      const saved = await createBatch(input)
      const made = saved.outputs.map((output) => formatQuantity(output.quantity, output.saleUnit)).join(' y ')
      await router.push({ name: 'cheese', query: { guardado: `Tanda ${saved.code} registrada: ${made}.` } })
    }
  } catch (cause) {
    saveError.value = getApiErrorMessage(cause)
  } finally {
    saving.value = false
  }
}

async function confirmDelete(): Promise<void> {
  if (!batch.value || deleting.value) return
  deleting.value = true
  deleteError.value = ''
  try {
    await deleteBatch(batch.value.id)
    await router.push({ name: 'cheese', query: { guardado: `Tanda ${batch.value.code} eliminada; su leche queda libre.` } })
  } catch (cause) {
    deleteError.value = getApiErrorMessage(cause)
  } finally {
    deleting.value = false
  }
}

onMounted(load)
</script>

<template>
  <UiBasePage
    fluid
    :title="batch ? `Tanda ${batch.code}` : 'Registrar tanda'"
    description="Canasta y panela salen del mismo queso; solo cambia el molde. La tanda usa la ordeña propia y la leche de cabra comprada, del día o de hasta 2 días antes."
  >
    <template #actions>
      <div class="panel-toolbar">
        <RouterLink class="btn secondary" :to="{ name: 'cheese' }">Volver a quesería</RouterLink>
        <UiButton v-if="batch && can('cheese.delete')" variant="danger" @click="deleteOpen = true">Eliminar</UiButton>
      </div>
    </template>


    <UiLoadError v-if="loadError" :message="loadError" @retry="load" />
    <p v-else-if="!ready" aria-busy="true">Cargando…</p>

    <form v-else class="stack" novalidate @submit.prevent="save">
      <UiAlert v-if="saveError" tone="danger" title="No se guardó">{{ saveError }}</UiAlert>

      <UiCard title="Fecha">
        <div class="panel-form">
          <UiField v-model="form.madeOn" label="Fecha de elaboración *" type="date" :max="today" :disabled="!!batch" required
            :hint="batch ? 'La fecha no se cambia; para otra fecha elimina la tanda y regístrala de nuevo.' : undefined" />
        </div>
      </UiCard>

      <UiCard title="Leche" :description="`Ordeñas y compras de leche del ${formatDate(addDays(form.madeOn, -2))} al ${formatDate(form.madeOn)} con litros sin usar.`">
        <p v-if="loadingMilk" aria-busy="true">Buscando leche…</p>
        <UiAlert v-else-if="milk.length === 0" tone="info" title="No hay leche disponible para esa fecha">
          Registra la ordeña del día o la leche comprada.
          <RouterLink class="panel-link" to="/panel/ordena">Registrar ordeña</RouterLink>
          <RouterLink v-if="can('cheese.purchases')" class="panel-link" :to="{ name: 'cheese-milk-purchase-new' }">Registrar compra de leche</RouterLink>
        </UiAlert>
        <ul v-else class="bm-list" role="group" aria-label="Leche de la tanda">
          <li v-for="item in milk" :key="keyOf(item)" class="bm-row" :class="{ 'bm-row--on': form.use[keyOf(item)] }">
            <label class="bm-check">
              <input v-model="form.use[keyOf(item)]" type="checkbox" />
              <span>
                <strong>{{ milkLabel(item) }}</strong>
                <span class="panel-muted"> · {{ item.code }} · quedan {{ liters(item.availableLiters) }} de {{ liters(item.totalLiters) }}</span>
              </span>
            </label>
            <UiField
              v-if="form.use[keyOf(item)]"
              v-model="form.liters[keyOf(item)]"
              :label="`Litros de ${item.code}`"
              type="number"
              min="0.01"
              :max="String(item.availableLiters)"
              step="0.01"
              inputmode="decimal"
            />
          </li>
        </ul>
        <p v-if="chosen.length" class="panel-muted">
          Total: <strong>{{ liters(totalLiters) }}</strong> ({{ liters(ownLiters) }} de ordeña propia y {{ liters(totalLiters - ownLiters) }} comprados).
        </p>
      </UiCard>

      <UiCard title="Lo que salió" description="Canasta: cuántas piezas y cuánto pesaron en total. Panela: piezas de 1 kg. Llena solo lo que se hizo.">
        <div class="panel-form">
          <template v-for="product in products" :key="product.id">
            <UiField
              v-if="product.saleUnit === 'kg'"
              v-model="form.pieces[product.id]"
              :label="`${product.name} (piezas)`"
              type="number"
              min="1"
              step="1"
              inputmode="numeric"
            />
            <UiField
              v-model="form.quantities[product.id]"
              :label="product.saleUnit === 'kg' ? `${product.name} (kg en total)` : `${product.name} (piezas de 1 kg)`"
              type="number"
              min="0"
              :step="product.saleUnit === 'kg' ? '0.001' : '1'"
              inputmode="decimal"
              :hint="consumed(product.id) > 0 ? `Ya salieron ${formatQuantity(consumed(product.id), product.saleUnit)}: no puede ser menos.` : product.saleUnit === 'kg' && Number(form.pieces[product.id]) > 0 && Number(form.quantities[product.id]) > 0 ? `Promedio: ${(Number(form.quantities[product.id]) / Number(form.pieces[product.id])).toFixed(2)} kg por pieza.` : undefined"
            />
          </template>
          <UiField v-model="form.notes" label="Notas" maxlength="255" />
        </div>
      </UiCard>

      <div class="panel-actions">
        <UiButton v-if="can('cheese.produce')" type="submit" :loading="saving">{{ batch ? 'Guardar cambios' : 'Registrar tanda' }}</UiButton>
        <RouterLink class="btn secondary" :to="{ name: 'cheese' }">Cancelar</RouterLink>
      </div>
    </form>

    <UiDialog v-model="deleteOpen" title="Eliminar tanda">
      <p v-if="batch">Se eliminará la tanda {{ batch.code }}. Su leche quedará libre para otra tanda.</p>
      <UiAlert v-if="deleteError" tone="danger" title="No se eliminó">{{ deleteError }}</UiAlert>
      <template #actions>
        <UiButton variant="danger" :loading="deleting" @click="confirmDelete">Eliminar tanda</UiButton>
        <UiButton variant="secondary" @click="deleteOpen = false">Cancelar</UiButton>
      </template>
    </UiDialog>

    <UiToast ref="toast" />
  </UiBasePage>
</template>

<style scoped>
.bm-list { display: grid; gap: 8px; margin: 0; padding: 0; list-style: none; }
.bm-row {
  display: grid;
  grid-template-columns: minmax(0, 1fr) minmax(140px, 200px);
  align-items: center;
  gap: 8px 16px;
  padding: 10px 14px;
  border: 1px solid var(--color-border);
  border-radius: 8px;
}
.bm-row--on { border-color: var(--color-border-focus); background: color-mix(in srgb, var(--color-border-focus) 6%, transparent); }
.bm-row :deep(.field) { margin-bottom: 0; }
.bm-check { display: flex; align-items: center; gap: 10px; min-height: 44px; cursor: pointer; }
.bm-check input { width: 18px; height: 18px; accent-color: var(--color-primary); }
@media (max-width: 600px) { .bm-row { grid-template-columns: 1fr; } }
</style>
