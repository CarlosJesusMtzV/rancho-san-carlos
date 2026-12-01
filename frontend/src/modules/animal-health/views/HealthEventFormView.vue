<script setup lang="ts">
import { computed, onMounted, reactive, ref, watch } from 'vue'
import { RouterLink, useRoute, useRouter } from 'vue-router'

import { getApiErrorMessage } from '../../../shared/api/errors'
import { UiAlert, UiBasePage, UiButton, UiCard, UiField, UiLoadError, UiRadio } from '../../../shared/components'
import { formatDate, todayIso } from '../../../shared/utils/format'
import { getHerdCatalog, listAnimals, speciesLabels, type AnimalSummary, type LotItem } from '../../herd'
import { createEvents, getHealthCatalog, listVisits } from '../api/healthApi'
import AnimalPicker from '../components/AnimalPicker.vue'
import TreatmentEditor from '../components/TreatmentEditor.vue'
import { newTreatmentRow, toTreatmentInputs, treatmentError, type TreatmentRow } from '../components/treatments'
import { eventTypeLabels, eventTypeOptions, typesRequiringTreatment } from '../data/labels'
import type { HealthEventType, MedicationItem, VetVisitSummary } from '../types/health'
import '../styles.css'

const route = useRoute()
const router = useRouter()
const today = todayIso()

const loadError = ref('')
const ready = ref(false)
const animals = ref<AnimalSummary[]>([])
const lots = ref<LotItem[]>([])
const medications = ref<MedicationItem[]>([])
const visits = ref<VetVisitSummary[]>([])

const form = reactive({
  target: 'animals' as 'animals' | 'lot',
  selected: [] as number[],
  lotId: '',
  eventDate: today,
  eventType: 'vaccination' as HealthEventType,
  diagnosis: '',
  visitId: '',
  treatments: [newTreatmentRow()] as TreatmentRow[],
})
const saveError = ref('')
const saving = ref(false)

const selectedVisit = computed(() => visits.value.find((visit) => String(visit.id) === form.visitId) ?? null)
const lotOptions = computed(() => [
  { value: '', label: 'Selecciona una situación' },
  ...lots.value.map((lot) => ({
    value: String(lot.id),
    label: `${lot.description ?? lot.code} · ${speciesLabels[lot.speciesId]} · ${lot.activeAnimals} activo${lot.activeAnimals === 1 ? '' : 's'}`,
  })),
])
const visitOptions = computed(() => [
  { value: '', label: 'Sin visita (lo aplicó la familia)' },
  ...visits.value.map((visit) => ({ value: String(visit.id), label: `${formatDate(visit.visitDate)} · ${visit.vetName}` })),
])
const needsTreatment = computed(() => typesRequiringTreatment.includes(form.eventType))
const targetCount = computed(() =>
  form.target === 'lot' ? (lots.value.find((lot) => String(lot.id) === form.lotId)?.activeAnimals ?? 0) : form.selected.length,
)

// La fecha del evento es la de la visita (regla S4).
watch(selectedVisit, (visit) => {
  if (visit) form.eventDate = visit.visitDate
})

async function load(): Promise<void> {
  loadError.value = ''
  ready.value = false
  try {
    const [animalPage, herdCatalog, healthCatalog, visitList] = await Promise.all([
      listAnimals({ status: 'active', pageSize: 500 }),
      getHerdCatalog(),
      getHealthCatalog(),
      listVisits(),
    ])
    animals.value = animalPage.items
    lots.value = herdCatalog.lots.filter((lot) => lot.activeAnimals > 0)
    medications.value = healthCatalog.medications
    visits.value = visitList

    const visitId = Number(route.query.visita)
    if (visitList.some((visit) => visit.id === visitId)) form.visitId = String(visitId)
    const animalId = Number(route.query.animal)
    if (animalPage.items.some((animal) => animal.id === animalId)) form.selected = [animalId]
    ready.value = true
  } catch (cause) {
    loadError.value = getApiErrorMessage(cause)
  }
}

function validate(): string {
  if (form.target === 'animals' && form.selected.length === 0) return 'Elige al menos un animal.'
  if (form.target === 'lot' && !form.lotId) return 'Elige la situación.'
  if (!form.eventDate) return 'Indica la fecha del evento.'
  return treatmentError(form.treatments, needsTreatment.value, eventTypeLabels[form.eventType])
}

async function save(): Promise<void> {
  if (saving.value) return
  saveError.value = validate()
  if (saveError.value) return

  saving.value = true
  try {
    const result = await createEvents({
      ...(form.target === 'lot' ? { lotId: Number(form.lotId) } : { animalIds: form.selected }),
      eventDate: form.eventDate,
      eventType: form.eventType,
      diagnosis: form.diagnosis.trim() || null,
      vetVisitId: form.visitId ? Number(form.visitId) : null,
      treatments: toTreatmentInputs(form.treatments),
    })
    // La vista de destino muestra la confirmación a partir de ?registrados=.
    const registrados = String(result.created)
    await router.push(
      form.visitId
        ? { name: 'health-visit', params: { id: form.visitId }, query: { registrados } }
        : {
            name: 'health-history',
            query: form.target === 'animals' && form.selected.length === 1 ? { animal: form.selected[0], registrados } : { registrados },
          },
    )
  } catch (cause) {
    saveError.value = getApiErrorMessage(cause)
  } finally {
    saving.value = false
  }
}

onMounted(load)
</script>

<template>
  <UiBasePage fluid title="Registrar evento sanitario" description="Para uno o varios animales, o para todos los activos de una situación.">
    <template #actions>
      <div class="panel-toolbar">
        <RouterLink class="btn secondary" :to="{ name: 'health' }">Volver a sanidad</RouterLink>
      </div>
    </template>

    <UiLoadError v-if="loadError" :message="loadError" @retry="load" />
    <p v-else-if="!ready" aria-busy="true">Cargando…</p>

    <form v-else class="stack" novalidate @submit.prevent="save">
      <UiAlert v-if="saveError" tone="danger" title="No se registró">{{ saveError }}</UiAlert>

      <UiCard title="¿A quién se aplicó?">
        <fieldset class="panel-radios">
          <legend>Destino *</legend>
          <UiRadio v-model="form.target" name="target" value="animals" label="Animales elegidos" />
          <UiRadio v-model="form.target" name="target" value="lot" label="Toda una situación" />
        </fieldset>

        <AnimalPicker v-if="form.target === 'animals'" v-model="form.selected" :animals="animals" />
        <UiField v-else v-model="form.lotId" as="select" label="Situación *" :options="lotOptions" hint="Se registra para cada animal activo en esa situación." />
      </UiCard>

      <UiCard title="Evento">
        <div class="panel-form">
          <UiField v-model="form.visitId" as="select" label="Visita del veterinario" :options="visitOptions" />
          <UiField
            v-model="form.eventDate"
            label="Fecha *"
            type="date"
            :max="today"
            :disabled="!!selectedVisit"
            :hint="selectedVisit ? 'Es la fecha de la visita.' : undefined"
          />
          <UiField v-model="form.eventType" as="select" label="Tipo *" :options="eventTypeOptions" />
          <UiField v-model="form.diagnosis" label="Diagnóstico o motivo" maxlength="255" />
        </div>
      </UiCard>

      <UiCard title="Medicamentos" :description="needsTreatment ? 'Obligatorio para este tipo de evento.' : 'Opcional.'">
        <TreatmentEditor v-model="form.treatments" :medications="medications" />
      </UiCard>

      <div class="panel-actions">
        <UiButton type="submit" :loading="saving">
          Registrar{{ targetCount > 1 ? ` para ${targetCount} animales` : '' }}
        </UiButton>
        <RouterLink class="btn secondary" :to="{ name: 'health' }">Cancelar</RouterLink>
      </div>
    </form>
  </UiBasePage>
</template>
