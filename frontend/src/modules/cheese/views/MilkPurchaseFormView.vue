<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'
import { RouterLink, useRoute, useRouter } from 'vue-router'

import { getApiErrorMessage } from '../../../shared/api/errors'
import { can } from '../../../shared/auth/session'
import { UiAlert, UiBasePage, UiButton, UiCard, UiDialog, UiField, UiLoadError, UiToast } from '../../../shared/components'
import { formatDate, formatMoney, todayIso } from '../../../shared/utils/format'
import { createMilkPurchase, createSupplier, deleteMilkPurchase, getCatalog, getMilkPurchase, updateMilkPurchase } from '../api/cheeseApi'
import type { CheeseSupplier, MilkPurchase } from '../types/cheese'

const route = useRoute()
const router = useRouter()
const toast = ref<InstanceType<typeof UiToast> | null>(null)
const today = todayIso()

const editId = computed(() => (route.params.id ? Number(route.params.id) : null))
const purchase = ref<MilkPurchase | null>(null)
const suppliers = ref<CheeseSupplier[]>([])
const loadError = ref('')
const ready = ref(false)

const form = reactive({ supplierId: '', purchaseDate: today, liters: '', pricePerLiter: '11', notes: '' })
const saveError = ref('')
const saving = ref(false)

const supplierOpen = ref(false)
const supplierForm = reactive({ name: '', phone: '' })
const supplierError = ref('')
const savingSupplier = ref(false)

const deleteOpen = ref(false)
const deleting = ref(false)
const deleteError = ref('')

const used = computed(() => purchase.value?.usedLiters ?? 0)
const supplierOptions = computed(() => [
  { value: '', label: suppliers.value.length ? 'Selecciona el productor' : 'Agrega un productor' },
  ...suppliers.value.map((supplier) => ({ value: String(supplier.id), label: supplier.phone ? `${supplier.name} · ${supplier.phone}` : supplier.name })),
])
const total = computed(() => {
  const liters = Number(form.liters)
  const price = Number(form.pricePerLiter)
  return liters > 0 && form.pricePerLiter !== '' && price >= 0 ? Math.round(liters * price * 100) / 100 : null
})

function fill(detail: MilkPurchase): void {
  purchase.value = detail
  Object.assign(form, {
    supplierId: String(detail.supplierId),
    purchaseDate: detail.purchaseDate,
    liters: String(detail.liters),
    pricePerLiter: String(detail.pricePerLiter),
    notes: detail.notes ?? '',
  })
}

async function load(): Promise<void> {
  loadError.value = ''
  try {
    suppliers.value = (await getCatalog()).suppliers
    if (editId.value) fill(await getMilkPurchase(editId.value))
    ready.value = true
  } catch (cause) {
    loadError.value = getApiErrorMessage(cause)
  }
}

function validate(): string {
  if (!form.supplierId) return 'Elige el productor que vendió la leche.'
  if (!form.purchaseDate) return 'Indica la fecha de compra.'
  const liters = Number(form.liters)
  if (!(liters > 0)) return 'Indica los litros comprados.'
  if (liters < used.value) return `Ya se usaron ${used.value} L en tandas: no pueden ser menos litros.`
  if (form.pricePerLiter === '' || !(Number(form.pricePerLiter) >= 0)) return 'Indica el precio por litro.'
  return ''
}

async function save(): Promise<void> {
  if (saving.value) return
  saveError.value = validate()
  if (saveError.value) return
  saving.value = true
  const input = {
    supplierId: Number(form.supplierId),
    purchaseDate: form.purchaseDate,
    liters: Number(form.liters),
    pricePerLiter: Number(form.pricePerLiter),
    notes: form.notes.trim() || null,
  }
  try {
    if (purchase.value) {
      fill(await updateMilkPurchase(purchase.value.id, input))
      toast.value?.show('Compra de leche actualizada.')
    } else {
      const saved = await createMilkPurchase(input)
      await router.push({
        name: 'cheese-milk-purchases',
        query: { guardado: `Compra ${saved.code} registrada: ${saved.liters} L de ${saved.supplierName} por ${formatMoney(saved.total)}.` },
      })
    }
  } catch (cause) {
    saveError.value = getApiErrorMessage(cause)
  } finally {
    saving.value = false
  }
}

function openSupplier(): void {
  Object.assign(supplierForm, { name: '', phone: '' })
  supplierError.value = ''
  supplierOpen.value = true
}

async function saveSupplier(): Promise<void> {
  if (savingSupplier.value) return
  supplierError.value = supplierForm.name.trim() ? '' : 'Escribe el nombre del productor.'
  if (supplierError.value) return
  savingSupplier.value = true
  try {
    const saved = await createSupplier({ name: supplierForm.name.trim(), phone: supplierForm.phone.trim() || null })
    suppliers.value = [...suppliers.value, saved].sort((a, b) => a.name.localeCompare(b.name))
    form.supplierId = String(saved.id)
    supplierOpen.value = false
    toast.value?.show(`Productor ${saved.name} agregado.`)
  } catch (cause) {
    supplierError.value = getApiErrorMessage(cause)
  } finally {
    savingSupplier.value = false
  }
}

async function confirmDelete(): Promise<void> {
  if (!purchase.value || deleting.value) return
  deleting.value = true
  deleteError.value = ''
  try {
    await deleteMilkPurchase(purchase.value.id)
    await router.push({ name: 'cheese-milk-purchases', query: { guardado: `Compra ${purchase.value.code} eliminada.` } })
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
    :title="purchase ? `Compra de leche ${purchase.code}` : 'Comprar leche'"
    description="Leche de cabra comprada a otros productores para completar las tandas de queso."
  >
    <template #actions>
      <div class="panel-toolbar">
        <RouterLink class="btn secondary" :to="{ name: 'cheese-milk-purchases' }">Volver a compras de leche</RouterLink>
        <UiButton v-if="purchase && can('cheese.delete')" variant="danger" @click="deleteOpen = true">Eliminar</UiButton>
      </div>
    </template>

    <UiLoadError v-if="loadError" :message="loadError" @retry="load" />
    <p v-else-if="!ready" aria-busy="true">Cargando…</p>

    <form v-else class="stack" novalidate @submit.prevent="save">
      <UiAlert v-if="saveError" tone="danger" title="No se guardó">{{ saveError }}</UiAlert>

      <UiCard title="Compra">
        <div class="panel-form">
          <div class="mp-supplier">
            <UiField v-model="form.supplierId" as="select" label="Productor *" :options="supplierOptions" />
            <UiButton variant="secondary" @click="openSupplier">Nuevo productor</UiButton>
          </div>
          <UiField v-model="form.purchaseDate" label="Fecha de compra *" type="date" :max="today" :disabled="used > 0" required
            :hint="used > 0 ? 'Ya se usó en una tanda: la fecha no se cambia.' : undefined" />
          <UiField v-model="form.liters" label="Litros *" type="number" min="0.01" step="0.01" inputmode="decimal" required
            :hint="used > 0 ? `Ya se usaron ${used} L en tandas.` : undefined" />
          <UiField v-model="form.pricePerLiter" label="Precio por litro (MXN) *" type="number" min="0" step="0.01" inputmode="decimal" required />
          <UiField v-model="form.notes" label="Notas" maxlength="255" />
        </div>
        <p class="panel-muted">
          La leche sirve para tandas de ese día o de hasta 2 días después.
          <template v-if="total !== null"> Total: <strong>{{ formatMoney(total) }}</strong>.</template>
        </p>
      </UiCard>

      <div class="panel-actions">
        <UiButton v-if="can('cheese.purchases')" type="submit" :loading="saving">{{ purchase ? 'Guardar cambios' : 'Registrar compra' }}</UiButton>
        <RouterLink class="btn secondary" :to="{ name: 'cheese-milk-purchases' }">Cancelar</RouterLink>
      </div>
    </form>

    <UiDialog v-model="supplierOpen" title="Nuevo productor">
      <form id="mp-supplier-form" class="ui-form" novalidate @submit.prevent="saveSupplier">
        <UiField v-model="supplierForm.name" label="Nombre *" maxlength="160" autocomplete="organization" />
        <UiField v-model="supplierForm.phone" label="Teléfono" type="tel" maxlength="20" autocomplete="tel" />
        <UiAlert v-if="supplierError" tone="danger" title="No se agregó">{{ supplierError }}</UiAlert>
      </form>
      <template #actions>
        <UiButton type="submit" form="mp-supplier-form" :loading="savingSupplier">Agregar productor</UiButton>
        <UiButton variant="secondary" @click="supplierOpen = false">Cancelar</UiButton>
      </template>
    </UiDialog>

    <UiDialog v-model="deleteOpen" title="Eliminar compra de leche">
      <p v-if="purchase">Se eliminará la compra {{ purchase.code }} del {{ formatDate(purchase.purchaseDate) }} ({{ purchase.liters }} L).</p>
      <UiAlert v-if="deleteError" tone="danger" title="No se eliminó">{{ deleteError }}</UiAlert>
      <template #actions>
        <UiButton variant="danger" :loading="deleting" @click="confirmDelete">Eliminar compra</UiButton>
        <UiButton variant="secondary" @click="deleteOpen = false">Cancelar</UiButton>
      </template>
    </UiDialog>

    <UiToast ref="toast" />
  </UiBasePage>
</template>

<style scoped>
.mp-supplier { display: flex; flex-wrap: wrap; align-items: end; gap: 12px; min-width: 0; }
.mp-supplier > :first-child { flex: 1 1 200px; min-width: 0; }
.mp-supplier :deep(.field) { margin-bottom: 0; }
.mp-supplier .btn { flex: none; }
</style>
