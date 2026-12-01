<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'
import { RouterLink, useRouter } from 'vue-router'

import { getApiErrorMessage } from '../../../shared/api/errors'
import { can } from '../../../shared/auth/session'
import { UiAlert, UiBasePage, UiButton, UiCard, UiChip, UiField, UiLoadError, UiRadio } from '../../../shared/components'
import { formatMoney, todayIso } from '../../../shared/utils/format'
import { listAnimals, type AnimalSummary } from '../../herd'
import { createVisit, getHealthCatalog } from '../api/healthApi'
import AnimalPicker from '../components/AnimalPicker.vue'
import TreatmentEditor from '../components/TreatmentEditor.vue'
import { newTreatmentRow, toTreatmentInputs, treatmentError, type TreatmentRow } from '../components/treatments'
import { eventTypeLabels, eventTypeOptions, typesRequiringTreatment } from '../data/labels'
import type { HealthEventType, MedicationItem } from '../types/health'
import '../styles.css'

const router = useRouter()
const today = todayIso()

const loadError = ref('')
const ready = ref(false)
const animals = ref<AnimalSummary[]>([])
const medications = ref<MedicationItem[]>([])

const form = reactive({
  visitDate: today,
  vetName: '',
  serviceFee: '',
  medicationCost: '',
  notes: '',
  target: 'animals' as 'animals' | 'all' | 'none',
  species: 0 as 0 | 1 | 2,
  selected: [] as number[],
  eventType: 'checkup' as HealthEventType,
  diagnosis: '',
  treatments: [newTreatmentRow()] as TreatmentRow[],
})
const saveError = ref('')
const saving = ref(false)

const needsTreatment = computed(() => typesRequiringTreatment.includes(form.eventType))
const allCount = computed(() => animals.value.filter((animal) => form.species === 0 || animal.speciesId === form.species).length)
const targetCount = computed(() => (form.target === 'all' ? allCount.value : form.target === 'animals' ? form.selected.length : 0))
const formTotal = computed(() => (Number(form.serviceFee) || 0) + (Number(form.medicationCost) || 0))
const speciesWord = computed(() => (form.species === 1 ? 'vacas activas' : form.species === 2 ? 'chivas activas' : 'animales activos'))

async function load(): Promise<void> {
  loadError.value = ''
  ready.value = false
  try {
    const [animalPage, catalog] = await Promise.all([listAnimals({ status: 'active', pageSize: 500 }), getHealthCatalog()])
    animals.value = animalPage.items
    medications.value = catalog.medications
    ready.value = true
  } catch (cause) {
    loadError.value = getApiErrorMessage(cause)
  }
}

function validate(): string {
  if (!form.visitDate || !form.vetName.trim()) return 'Indica la fecha y el nombre del veterinario.'
  if (form.target === 'none') return ''
  if (form.target === 'animals' && form.selected.length === 0) return 'Elige al menos un animal, o marca «Solo registrar la visita».'
  if (form.target === 'all' && allCount.value === 0) return `No hay ${speciesWord.value}.`
  return treatmentError(form.treatments, needsTreatment.value, eventTypeLabels[form.eventType])
}

async function save(): Promise<void> {
  if (saving.value) return
  saveError.value = validate()
  if (saveError.value) return

  saving.value = true
  try {
    const visit = await createVisit({
      visitDate: form.visitDate,
      vetName: form.vetName.trim(),
      serviceFee: Number(form.serviceFee) || 0,
      medicationCost: Number(form.medicationCost) || 0,
      notes: form.notes.trim() || null,
      ...(form.target === 'none'
        ? {}
        : {
            attention: {
              ...(form.target === 'all'
                ? { allActive: true, ...(form.species ? { speciesId: form.species } : {}) }
                : { animalIds: form.selected }),
              eventType: form.eventType,
              diagnosis: form.diagnosis.trim() || null,
              treatments: toTreatmentInputs(form.treatments),
            },
          }),
    })
    await router.push({
      name: 'health-visit',
      params: { id: visit.id },
      query: form.target === 'none' ? { nueva: '1' } : { registrados: String(visit.eventCount) },
    })
  } catch (cause) {
    saveError.value = getApiErrorMessage(cause)
  } finally {
    saving.value = false
  }
}

onMounted(load)
</script>

<template>
  <UiBasePage fluid title="Registrar visita del veterinario" description="Los datos de la visita, a quién atendió y qué aplicó, en un solo paso.">
    <template #actions>
      <div class="panel-toolbar">
        <RouterLink class="btn secondary" :to="{ name: 'health-visits' }">Volver a visitas</RouterLink>
      </div>
    </template>

    <UiLoadError v-if="loadError" :message="loadError" @retry="load" />
    <p v-else-if="!ready" aria-busy="true">Cargando…</p>

    <form v-else class="stack" novalidate @submit.prevent="save">
      <UiAlert v-if="saveError" tone="danger" title="No se registró">{{ saveError }}</UiAlert>

      <UiCard title="Visita">
        <div class="panel-form">
          <UiField v-model="form.visitDate" label="Fecha *" type="date" :max="today" required />
          <UiField v-model="form.vetName" label="Veterinario *" maxlength="120" placeholder="Ej. MVZ Juan Pérez" required />
          <template v-if="can('payments.view')">
            <UiField v-model="form.serviceFee" label="Honorarios ($)" type="number" min="0" step="0.01" inputmode="decimal" />
            <UiField v-model="form.medicationCost" label="Medicamentos ($)" type="number" min="0" step="0.01" inputmode="decimal" />
          </template>
          <div class="panel-span"><UiField v-model="form.notes" label="Notas" maxlength="255" /></div>
        </div>
        <p v-if="can('payments.view')" class="panel-muted">Total pagado: <strong>{{ formatMoney(formTotal) }}</strong></p>
      </UiCard>

      <UiCard title="¿A quién atendió?">
        <fieldset class="panel-radios">
          <legend>Destino *</legend>
          <UiRadio v-model="form.target" name="target" value="animals" label="Animales elegidos" />
          <UiRadio v-model="form.target" name="target" value="all" label="General, a todos los activos" />
          <UiRadio v-model="form.target" name="target" value="none" label="Solo registrar la visita" />
        </fieldset>

        <AnimalPicker v-if="form.target === 'animals'" v-model="form.selected" :animals="animals" />
        <template v-else-if="form.target === 'all'">
          <div class="panel-chips" role="group" aria-label="Especie">
            <UiChip :pressed="form.species === 0" @click="form.species = 0">Todos</UiChip>
            <UiChip :pressed="form.species === 1" @click="form.species = 1">Solo vacas</UiChip>
            <UiChip :pressed="form.species === 2" @click="form.species = 2">Solo chivas</UiChip>
          </div>
          <p class="panel-muted">Se registra para {{ allCount }} {{ allCount === 1 ? speciesWord.replace(/s(\s|$)/g, '$1') : speciesWord }}.</p>
        </template>
        <p v-else class="panel-muted">La visita queda sin animales; después puedes registrar eventos en ella.</p>
      </UiCard>

      <template v-if="form.target !== 'none'">
        <UiCard title="¿Qué hizo?">
          <div class="panel-form">
            <UiField v-model="form.eventType" as="select" label="Tipo *" :options="eventTypeOptions" />
            <UiField v-model="form.diagnosis" label="Diagnóstico o motivo" maxlength="255" />
          </div>
        </UiCard>

        <UiCard title="Medicamentos" :description="needsTreatment ? 'Obligatorio para este tipo de evento.' : 'Opcional.'">
          <TreatmentEditor v-model="form.treatments" :medications="medications" />
        </UiCard>
      </template>

      <div class="panel-actions">
        <UiButton type="submit" :loading="saving">
          Registrar visita{{ targetCount > 0 ? ` para ${targetCount} animal${targetCount === 1 ? '' : 'es'}` : '' }}
        </UiButton>
        <RouterLink class="btn secondary" :to="{ name: 'health-visits' }">Cancelar</RouterLink>
      </div>
    </form>
  </UiBasePage>
</template>
