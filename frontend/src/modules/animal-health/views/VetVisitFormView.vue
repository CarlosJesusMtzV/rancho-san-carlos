<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'
import { RouterLink, useRouter } from 'vue-router'

import { getApiErrorMessage } from '../../../shared/api/errors'
import { can } from '../../../shared/auth/session'
import { UiAlert, UiBasePage, UiButton, UiCard, UiChip, UiField, UiLoadError, UiRadio } from '../../../shared/components'
import { formatMoney, todayIso } from '../../../shared/utils/format'
import { getHerdCatalog, listAnimals, speciesLabels, type AnimalSummary, type LotItem } from '../../herd'
import { createVisit, getHealthCatalog, listVeterinarians } from '../api/healthApi'
import AnimalPicker from '../components/AnimalPicker.vue'
import TreatmentEditor from '../components/TreatmentEditor.vue'
import VetPicker from '../components/VetPicker.vue'
import { vetPayload } from '../components/vetChoice'
import { newTreatmentRow, toTreatmentInputs, treatmentError, type TreatmentRow } from '../components/treatments'
import { eventTypeLabels, eventTypeOptions, typesRequiringTreatment } from '../data/labels'
import type { HealthEventType, MedicationItem, Veterinarian } from '../types/health'
import '../styles.css'

const router = useRouter()
const today = todayIso()

const loadError = ref('')
const ready = ref(false)
const animals = ref<AnimalSummary[]>([])
const lots = ref<LotItem[]>([])
const medications = ref<MedicationItem[]>([])
const vets = ref<Veterinarian[]>([])

const form = reactive({
  visitDate: today,
  vetChoice: '',
  otherVet: '',
  serviceFee: '',
  medicationCost: '',
  notes: '',
  target: 'animals' as 'animals' | 'lot' | 'all' | 'none',
  lotId: '',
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
const lotCount = computed(() => lots.value.find((lot) => String(lot.id) === form.lotId)?.activeAnimals ?? 0)
const targetCount = computed(() =>
  form.target === 'all' ? allCount.value : form.target === 'lot' ? lotCount.value : form.target === 'animals' ? form.selected.length : 0,
)
// Igual que en «Registrar evento»: toda una situación de manejo con animales activos.
const lotOptions = computed(() => [
  { value: '', label: 'Selecciona una situación' },
  ...lots.value.map((lot) => ({
    value: String(lot.id),
    label: `${lot.description ?? lot.code} · ${speciesLabels[lot.speciesId]} · ${lot.activeAnimals} activo${lot.activeAnimals === 1 ? '' : 's'}`,
  })),
])
const formTotal = computed(() => (Number(form.serviceFee) || 0) + (Number(form.medicationCost) || 0))
const speciesWord = computed(() => (form.species === 1 ? 'vacas activas' : form.species === 2 ? 'chivas activas' : 'animales activos'))

async function load(): Promise<void> {
  loadError.value = ''
  ready.value = false
  try {
    const [animalPage, catalog, vetList, herdCatalog] = await Promise.all([
      listAnimals({ status: 'active', pageSize: 500 }),
      getHealthCatalog(),
      listVeterinarians(),
      getHerdCatalog(),
    ])
    animals.value = animalPage.items
    lots.value = herdCatalog.lots.filter((lot) => lot.activeAnimals > 0)
    medications.value = catalog.medications
    vets.value = vetList
    // Por omisión, el que más viene; si no vino, se cambia en la lista.
    if (!form.vetChoice) form.vetChoice = vetList[0] ? String(vetList[0].id) : 'other'
    ready.value = true
  } catch (cause) {
    loadError.value = getApiErrorMessage(cause)
  }
}

function validate(): string {
  if (!form.visitDate) return 'Indica la fecha de la visita.'
  const vet = vetPayload(form.vetChoice, form.otherVet)
  if (typeof vet === 'string') return vet
  if (form.target === 'none') return ''
  if (form.target === 'animals' && form.selected.length === 0) return 'Elige al menos un animal, o marca «Solo registrar la visita».'
  if (form.target === 'all' && allCount.value === 0) return `No hay ${speciesWord.value}.`
  if (form.target === 'lot' && !form.lotId) return 'Elige la situación.'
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
      ...(vetPayload(form.vetChoice, form.otherVet) as object),
      serviceFee: Number(form.serviceFee) || 0,
      medicationCost: Number(form.medicationCost) || 0,
      notes: form.notes.trim() || null,
      ...(form.target === 'none'
        ? {}
        : {
            attention: {
              ...(form.target === 'all'
                ? { allActive: true, ...(form.species ? { speciesId: form.species } : {}) }
                : form.target === 'lot'
                  ? { lotId: Number(form.lotId) }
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
          <VetPicker v-model:choice="form.vetChoice" v-model:other-name="form.otherVet" :vets="vets" />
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
          <UiRadio v-model="form.target" name="target" value="lot" label="Toda una situación" />
          <UiRadio v-model="form.target" name="target" value="all" label="General, a todos los activos" />
          <UiRadio v-model="form.target" name="target" value="none" label="Solo registrar la visita" />
        </fieldset>

        <AnimalPicker v-if="form.target === 'animals'" v-model="form.selected" :animals="animals" />
        <template v-else-if="form.target === 'lot'">
          <UiField v-model="form.lotId" as="select" label="Situación *" :options="lotOptions" hint="Se registra para cada animal activo en esa situación." />
          <p v-if="form.lotId" class="panel-muted">Se registra para {{ lotCount }} animal{{ lotCount === 1 ? '' : 'es' }}.</p>
        </template>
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
