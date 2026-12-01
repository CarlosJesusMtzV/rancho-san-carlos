<script setup lang="ts">
import { computed } from 'vue'
import { RouterLink } from 'vue-router'

import { UiButton, UiField } from '../../../shared/components'
import type { MedicationItem } from '../types/health'
import { newTreatmentRow, type TreatmentRow } from './treatments'

const props = defineProps<{ medications: MedicationItem[] }>()
const rows = defineModel<TreatmentRow[]>({ required: true })

const medicationOptions = computed(() => [
  { value: '', label: 'Selecciona' },
  ...props.medications.map((medication) => ({ value: String(medication.id), label: `${medication.commercialName} (${medication.supplyTypeName})` })),
])

// Al elegir un medicamento se proponen sus retiros; quedan editables.
function chooseMedication(row: TreatmentRow, supplyId: string): void {
  row.supplyId = supplyId
  const medication = props.medications.find((item) => String(item.id) === supplyId)
  if (medication) {
    row.milkDays = String(medication.defaultMilkWithdrawalDays)
    row.meatDays = String(medication.defaultMeatWithdrawalDays)
  }
}
</script>

<template>
  <p v-if="medications.length === 0" class="panel-muted">
    No hay medicamentos en el catálogo.
    <RouterLink class="panel-link" :to="{ name: 'health-medications' }">Registrar medicamentos</RouterLink>
  </p>
  <template v-else>
    <div v-for="(row, index) in rows" :key="row.key" class="hl-treatment">
      <UiField
        as="select"
        :label="`Medicamento ${index + 1}`"
        :options="medicationOptions"
        :model-value="row.supplyId"
        @update:model-value="chooseMedication(row, $event)"
      />
      <UiField v-model="row.dose" label="Dosis" maxlength="60" placeholder="Ej. 5 ml IM" />
      <UiField v-model="row.milkDays" label="Retiro leche (días)" type="number" min="0" max="365" step="1" inputmode="numeric" />
      <UiField v-model="row.meatDays" label="Retiro carne (días)" type="number" min="0" max="365" step="1" inputmode="numeric" />
      <button type="button" class="panel-icon-button" :aria-label="`Quitar medicamento ${index + 1}`" @click="rows = rows.filter((item) => item.key !== row.key)">Quitar</button>
    </div>
    <UiButton variant="secondary" :disabled="rows.length >= 10" @click="rows = [...rows, newTreatmentRow()]">Agregar medicamento</UiButton>
  </template>
</template>
