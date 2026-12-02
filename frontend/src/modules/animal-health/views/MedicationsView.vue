<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'
import { RouterLink } from 'vue-router'

import { getApiErrorMessage } from '../../../shared/api/errors'
import { can } from '../../../shared/auth/session'
import { UiAlert, UiBadge, UiBasePage, UiButton, UiCard, UiDialog, UiField, UiLoadError, UiMetric, UiTable, UiToast } from '../../../shared/components'
import { formatDate, formatMoney, todayIso } from '../../../shared/utils/format'
import { createMedication, createStorageMovement, deleteStorageMovement, getHealthCatalog, listStorageMovements, updateMedication } from '../api/healthApi'
import type { HealthCatalog, MedicationItem, SupplyMovement, SupplyMovementType } from '../types/health'

const catalog = ref<HealthCatalog | null>(null)
const movements = ref<SupplyMovement[]>([])
const error = ref('')
const toast = ref<InstanceType<typeof UiToast> | null>(null)
const today = todayIso()

const emptyForm = () => ({ supplyTypeId: '1', commercialName: '', activeIngredient: '', packageDescription: '', milkDays: '0', meatDays: '0' })
const form = reactive(emptyForm())
const editingId = ref<number | null>(null)
const saveError = ref('')
const saving = ref(false)

// Movimiento del almacén: compra, sacar al lugar de trabajo, se acabó, ajuste.
const movementLabels: Record<SupplyMovementType, string> = {
  purchase: 'Compra (entra al almacén)',
  take_out: 'Se sacó al lugar de trabajo',
  finished: 'Se acabó el que estaba en uso',
  adjust_in: 'Ajuste: sobraban en el conteo',
  adjust_out: 'Ajuste: faltaban en el conteo',
}
const movementShort: Record<SupplyMovementType, string> = {
  purchase: 'Compra',
  take_out: 'Sacado a uso',
  finished: 'Se acabó',
  adjust_in: 'Ajuste +',
  adjust_out: 'Ajuste −',
}
const movementOpen = ref(false)
const movementTarget = ref<MedicationItem | null>(null)
const movementForm = reactive({ type: 'purchase' as SupplyMovementType, quantity: '1', date: today, unitCost: '', notes: '' })
const movementError = ref('')
const savingMovement = ref(false)

const typeOptions = computed(() => (catalog.value?.supplyTypes ?? []).map((type) => ({ value: String(type.id), label: type.name })))
const movementOptions = computed(() =>
  (Object.keys(movementLabels) as SupplyMovementType[]).map((value) => ({ value, label: movementLabels[value] })),
)
const medications = computed(() => catalog.value?.medications ?? [])
const totals = computed(() => ({
  storage: medications.value.reduce((sum, item) => sum + item.inStorage, 0),
  inUse: medications.value.reduce((sum, item) => sum + item.inUse, 0),
  empty: medications.value.filter((item) => item.inStorage === 0 && item.inUse === 0).length,
}))
const columns = [
  { key: 'commercialName' as const, label: 'Medicamento' },
  { key: 'inStorage' as const, label: 'Guardados' },
  { key: 'inUse' as const, label: 'En uso' },
  { key: 'supplyTypeName' as const, label: 'Tipo' },
  { key: 'defaultMilkWithdrawalDays' as const, label: 'Retiro leche / carne' },
  { key: 'id' as const, label: 'Acciones' },
]
const movementColumns = [
  { key: 'movementDate' as const, label: 'Fecha' },
  { key: 'medicationName' as const, label: 'Medicamento' },
  { key: 'movementType' as const, label: 'Movimiento' },
  { key: 'quantity' as const, label: 'Envases' },
  { key: 'notes' as const, label: 'Notas' },
  { key: 'id' as const, label: '' },
]

async function load(): Promise<void> {
  error.value = ''
  try {
    ;[catalog.value, movements.value] = await Promise.all([getHealthCatalog(), listStorageMovements()])
  } catch (cause) {
    error.value = getApiErrorMessage(cause)
  }
}

function edit(medication: MedicationItem): void {
  editingId.value = medication.id
  saveError.value = ''
  Object.assign(form, {
    supplyTypeId: String(medication.supplyTypeId),
    commercialName: medication.commercialName,
    activeIngredient: medication.activeIngredient ?? '',
    packageDescription: medication.packageDescription ?? '',
    milkDays: String(medication.defaultMilkWithdrawalDays),
    meatDays: String(medication.defaultMeatWithdrawalDays),
  })
  document.getElementById('medication-form')?.scrollIntoView({ behavior: 'smooth', block: 'start' })
}

function cancelEdit(): void {
  editingId.value = null
  saveError.value = ''
  Object.assign(form, emptyForm())
}

async function save(): Promise<void> {
  if (saving.value) return
  saveError.value = ''
  const milk = Number(form.milkDays)
  const meat = Number(form.meatDays)
  if (!form.commercialName.trim()) {
    saveError.value = 'Escribe el nombre comercial.'
    return
  }
  if (![milk, meat].every((days) => Number.isInteger(days) && days >= 0 && days <= 365)) {
    saveError.value = 'Los días de retiro van de 0 a 365.'
    return
  }
  saving.value = true
  try {
    const input = {
      supplyTypeId: Number(form.supplyTypeId),
      commercialName: form.commercialName.trim(),
      activeIngredient: form.activeIngredient.trim() || null,
      packageDescription: form.packageDescription.trim() || null,
      defaultMilkWithdrawalDays: milk,
      defaultMeatWithdrawalDays: meat,
    }
    const saved = editingId.value ? await updateMedication(editingId.value, input) : await createMedication(input)
    toast.value?.show(`${saved.commercialName} ${editingId.value ? 'actualizado' : 'registrado'}.`)
    cancelEdit()
    await load()
  } catch (cause) {
    saveError.value = getApiErrorMessage(cause)
  } finally {
    saving.value = false
  }
}

function openMovement(medication: MedicationItem, type: SupplyMovementType): void {
  movementTarget.value = medication
  Object.assign(movementForm, { type, quantity: '1', date: today, unitCost: '', notes: '' })
  movementError.value = ''
  movementOpen.value = true
}

async function saveMovement(): Promise<void> {
  if (!movementTarget.value || savingMovement.value) return
  const quantity = Number(movementForm.quantity)
  if (!(Number.isInteger(quantity) && quantity > 0)) {
    movementError.value = 'Indica cuántos envases (número entero).'
    return
  }
  savingMovement.value = true
  movementError.value = ''
  try {
    const saved = await createStorageMovement(movementTarget.value.id, {
      movementType: movementForm.type,
      quantity,
      movementDate: movementForm.date,
      unitCost: movementForm.type === 'purchase' && movementForm.unitCost !== '' ? Number(movementForm.unitCost) : null,
      notes: movementForm.notes.trim() || null,
    })
    movementOpen.value = false
    toast.value?.show(`${saved.medicationName}: ${movementShort[saved.movementType].toLowerCase()}, ${saved.quantity} ${saved.quantity === 1 ? 'envase' : 'envases'}.`)
    await load()
  } catch (cause) {
    movementError.value = getApiErrorMessage(cause)
  } finally {
    savingMovement.value = false
  }
}

async function removeMovement(movement: SupplyMovement): Promise<void> {
  try {
    await deleteStorageMovement(movement.id)
    toast.value?.show('Movimiento eliminado.')
    await load()
  } catch (cause) {
    toast.value?.show(getApiErrorMessage(cause))
  }
}

onMounted(load)
</script>

<template>
  <UiBasePage
    fluid
    title="Medicamentos y almacén"
    description="Lo que usa el rancho, por envase: los que están guardados y el que está abierto en el lugar de trabajo. Cuando se acaba uno, se saca otro del almacén."
  >
    <template #actions>
      <div class="panel-toolbar">
        <RouterLink class="btn secondary" :to="{ name: 'health' }">Volver a sanidad</RouterLink>
      </div>
    </template>

    <UiLoadError v-if="error" :message="error" @retry="load" />
    <p v-else-if="!catalog" aria-busy="true">Cargando…</p>

    <div v-else class="stack">
      <div class="panel-metrics">
        <UiCard metric><UiMetric label="Envases guardados" :value="totals.storage" /></UiCard>
        <UiCard metric><UiMetric label="En uso en el rancho" :value="totals.inUse" /></UiCard>
        <UiCard metric><UiMetric label="Sin existencias" :value="totals.empty" description="Ni guardados ni en uso" /></UiCard>
      </div>

      <UiCard title="Almacén">
        <p v-if="medications.length === 0" class="panel-muted">Aún no hay medicamentos.</p>
        <UiTable v-else label="Medicamentos y existencias" :columns="columns" :rows="medications">
          <template #cell-commercialName="{ row }">
            <strong>{{ row.commercialName }}</strong>
            <span v-if="row.packageDescription" class="panel-muted"> · {{ row.packageDescription }}</span>
            <span v-if="row.activeIngredient" class="md-sub">{{ row.activeIngredient }}</span>
          </template>
          <template #cell-inStorage="{ row }">
            <UiBadge :tone="row.inStorage === 0 ? (row.inUse === 0 ? 'danger' : 'warning') : 'success'">{{ row.inStorage }}</UiBadge>
          </template>
          <template #cell-inUse="{ row }">{{ row.inUse }}</template>
          <template #cell-defaultMilkWithdrawalDays="{ row }">{{ row.defaultMilkWithdrawalDays }} / {{ row.defaultMeatWithdrawalDays }} días</template>
          <template #cell-id="{ row }">
            <div v-if="can('health.write')" class="md-actions">
              <button type="button" class="panel-icon-button panel-icon-button--neutral" :aria-label="`Compra de ${row.commercialName}`" @click="openMovement(row, 'purchase')">Compra</button>
              <button v-if="row.inStorage > 0" type="button" class="panel-icon-button panel-icon-button--neutral" :aria-label="`Sacar ${row.commercialName}`" @click="openMovement(row, 'take_out')">Sacar</button>
              <button v-if="row.inUse > 0" type="button" class="panel-icon-button panel-icon-button--neutral" :aria-label="`Se acabó ${row.commercialName}`" @click="openMovement(row, 'finished')">Se acabó</button>
              <button type="button" class="panel-icon-button panel-icon-button--neutral" :aria-label="`Editar ${row.commercialName}`" @click="edit(row)">Editar</button>
            </div>
          </template>
        </UiTable>
      </UiCard>

      <UiCard title="Movimientos recientes">
        <p v-if="movements.length === 0" class="panel-muted">Sin movimientos.</p>
        <UiTable v-else label="Movimientos del almacén" :columns="movementColumns" :rows="movements">
          <template #cell-movementDate="{ row }">{{ formatDate(row.movementDate) }}</template>
          <template #cell-movementType="{ row }">
            {{ movementShort[row.movementType] }}<span v-if="row.unitCost !== null" class="panel-muted"> · {{ formatMoney(row.unitCost) }} c/u</span>
          </template>
          <template #cell-notes="{ row }">{{ row.notes ?? '' }}</template>
          <template #cell-id="{ row }">
            <button v-if="can('health.delete')" type="button" class="panel-icon-button panel-icon-button--neutral" :aria-label="`Eliminar movimiento de ${row.medicationName}`" @click="removeMovement(row)">Eliminar</button>
          </template>
        </UiTable>
      </UiCard>

      <UiCard v-if="can('health.write')" id="medication-form" :title="editingId ? 'Editar medicamento' : 'Nuevo medicamento'" description="Los días de retiro se proponen al aplicarlo y se pueden cambiar en cada evento.">
        <form class="panel-form" novalidate @submit.prevent="save">
          <UiField v-model="form.supplyTypeId" as="select" label="Tipo *" :options="typeOptions" />
          <UiField v-model="form.commercialName" label="Nombre comercial *" maxlength="120" required />
          <UiField v-model="form.activeIngredient" label="Principio activo" maxlength="120" />
          <UiField v-model="form.packageDescription" label="Envase" maxlength="60" placeholder="Ej. Frasco de 500 ml" />
          <UiField v-model="form.milkDays" label="Retiro de leche (días)" type="number" min="0" max="365" step="1" inputmode="numeric" />
          <UiField v-model="form.meatDays" label="Retiro de carne (días)" type="number" min="0" max="365" step="1" inputmode="numeric" />
          <div class="panel-span panel-actions">
            <UiButton type="submit" :loading="saving">{{ editingId ? 'Guardar cambios' : 'Agregar medicamento' }}</UiButton>
            <UiButton v-if="editingId" variant="secondary" @click="cancelEdit">Cancelar</UiButton>
          </div>
        </form>
        <UiAlert v-if="saveError" tone="danger" title="No se guardó">{{ saveError }}</UiAlert>
      </UiCard>
    </div>

    <UiDialog v-model="movementOpen" :title="movementTarget ? `Almacén: ${movementTarget.commercialName}` : 'Almacén'">
      <form id="movement-form" class="ui-form" novalidate @submit.prevent="saveMovement">
        <p v-if="movementTarget" class="panel-muted">Guardados: {{ movementTarget.inStorage }} · En uso: {{ movementTarget.inUse }}</p>
        <UiField v-model="movementForm.type" as="select" label="Movimiento *" :options="movementOptions" />
        <UiField v-model="movementForm.quantity" label="Envases *" type="number" min="1" step="1" inputmode="numeric" />
        <UiField v-model="movementForm.date" label="Fecha *" type="date" :max="today" />
        <UiField v-if="movementForm.type === 'purchase'" v-model="movementForm.unitCost" label="Costo por envase (MXN)" type="number" min="0" step="0.01" inputmode="decimal" />
        <UiField v-model="movementForm.notes" label="Notas" maxlength="255" />
        <UiAlert v-if="movementError" tone="danger" title="No se guardó">{{ movementError }}</UiAlert>
      </form>
      <template #actions>
        <UiButton type="submit" form="movement-form" :loading="savingMovement">Guardar</UiButton>
        <UiButton variant="secondary" @click="movementOpen = false">Cancelar</UiButton>
      </template>
    </UiDialog>

    <UiToast ref="toast" />
  </UiBasePage>
</template>

<style scoped>
.md-sub { display: block; font-size: 0.82rem; color: var(--color-text-muted); }
.md-actions { display: flex; flex-wrap: wrap; gap: 6px; }
</style>
