<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { RouterLink } from 'vue-router'

import { getApiErrorMessage } from '../../../shared/api/errors'
import { can } from '../../../shared/auth/session'
import { UiBasePage, UiCard, UiLoadError, UiMetric, UiPager, UiTable } from '../../../shared/components'
import { listAttendance, listMissing } from '../api/herdApi'
import { formatDate } from '../data/labels'
import type { AttendancePage, MissingAnimal } from '../types/herd'

// Asistencia del ganado bovino: cada vez que se le echa alimento se pasa lista. Arriba, los que faltaron
// en su último pase de lista (primero los que llevan más faltas seguidas); abajo, los pases de lista.
const page = ref<AttendancePage | null>(null)
const missing = ref<MissingAnimal[] | null>(null)
const current = ref(1)
const error = ref('')

async function load(): Promise<void> {
  error.value = ''
  try {
    ;[page.value, missing.value] = await Promise.all([listAttendance(current.value), listMissing()])
  } catch (cause) {
    error.value = getApiErrorMessage(cause)
  }
}

async function goTo(value: number): Promise<void> {
  current.value = value
  await load()
}

onMounted(load)

const last = computed(() => (current.value === 1 ? page.value?.items[0] : undefined))
const worried = computed(() => (missing.value ?? []).filter((animal) => animal.absences >= 2))
const columns = [
  { key: 'checkDate' as const, label: 'Fecha' },
  { key: 'feed' as const, label: 'Alimento' },
  { key: 'present' as const, label: 'Vinieron' },
  { key: 'absent' as const, label: 'Faltaron' },
  { key: 'notes' as const, label: 'Notas' },
]
const weekday = (iso: string) => {
  const text = new Date(`${iso}T12:00:00`).toLocaleDateString('es-MX', { weekday: 'long' })
  return text.charAt(0).toUpperCase() + text.slice(1)
}
</script>

<template>
  <UiBasePage fluid title="Asistencia del ganado" description="Cada vez que se le echa alimento al ganado bovino se pasa lista: quiénes vinieron y quiénes faltaron.">
    <template #actions>
      <div class="panel-toolbar">
        <RouterLink v-if="can('herd.write')" class="btn" :to="{ name: 'herd-attendance-new' }">Pasar lista</RouterLink>
      </div>
    </template>

    <UiLoadError v-if="error" :message="error" @retry="load" />
    <p v-else-if="!page || !missing" aria-busy="true">Cargando…</p>

    <div v-else class="stack">
      <div class="panel-metrics">
        <UiCard metric>
          <UiMetric label="Último pase de lista" :value="last ? formatDate(last.checkDate) : '—'" :description="last ? weekday(last.checkDate) : 'Todavía no se pasa lista'" />
        </UiCard>
        <UiCard metric><UiMetric label="Vinieron" :value="last?.present ?? '—'" description="En el último pase de lista" /></UiCard>
        <UiCard metric><UiMetric label="Faltaron" :value="last?.absent ?? '—'" description="En el último pase de lista" /></UiCard>
        <UiCard metric><UiMetric label="Faltan 2 veces o más" :value="worried.length" description="Seguidas; conviene buscarlos" /></UiCard>
      </div>

      <UiCard v-if="missing.length" title="Faltaron en su último pase de lista" description="Los que llevan más faltas seguidas van primero.">
        <ul class="at-missing">
          <li v-for="animal in missing" :key="animal.animalId" :class="{ 'is-worried': animal.absences >= 2 }">
            <RouterLink :to="{ name: 'herd-animal', params: { id: animal.animalId } }" class="at-missing-name">
              {{ animal.visualTag }}<template v-if="animal.name"> · {{ animal.name }}</template>
            </RouterLink>
            <span class="at-missing-count">{{ animal.absences === 1 ? 'Faltó 1 vez' : `Faltó ${animal.absences} veces seguidas` }}</span>
            <span class="at-missing-seen">{{ animal.lastSeen ? `Vino por última vez el ${formatDate(animal.lastSeen)}` : 'No ha venido en ningún pase de lista' }}</span>
          </li>
        </ul>
      </UiCard>

      <UiCard title="Pases de lista">
        <p v-if="page.total === 0" class="panel-muted">
          Todavía no hay pases de lista.
          <RouterLink v-if="can('herd.write')" class="panel-link" :to="{ name: 'herd-attendance-new' }">Pasar lista ahora</RouterLink>
        </p>
        <template v-else>
          <UiTable label="Pases de lista" :columns="columns" :rows="page.items" :page-size="0">
            <template #cell-checkDate="{ row }">
              <RouterLink class="panel-link" :to="{ name: 'herd-attendance-check', params: { id: row.id } }">{{ formatDate(row.checkDate) }}</RouterLink>
              <span class="at-weekday">{{ weekday(row.checkDate) }}</span>
            </template>
            <template #cell-feed="{ value }">{{ value ?? '—' }}</template>
            <template #cell-absent="{ value }"><strong v-if="Number(value) > 0" class="at-absent">{{ value }}</strong><template v-else>0</template></template>
            <template #cell-notes="{ value }">{{ value ?? '' }}</template>
          </UiTable>
          <UiPager v-if="page.total > page.pageSize" :model-value="current" :total="page.total" :page-size="page.pageSize" label="Páginas de pases de lista" @update:model-value="goTo" />
        </template>
      </UiCard>
    </div>
  </UiBasePage>
</template>

<style scoped>
.at-missing { list-style: none; margin: 0; padding: 0; display: grid; gap: 8px; grid-template-columns: repeat(auto-fill, minmax(min(100%, 260px), 1fr)); }
.at-missing li { display: grid; gap: 2px; padding: 10px 14px; border-radius: 12px; border: 1px solid var(--color-border-light); border-left: 4px solid var(--color-warning); background: var(--color-surface-white); }
.at-missing li.is-worried { border-left-color: var(--color-danger); background: var(--color-danger-bg); }
.at-missing-name { font-weight: 600; color: var(--color-text-primary); text-decoration: none; }
.at-missing-name:hover { text-decoration: underline; }
.at-missing-count { font-size: 0.88rem; font-weight: 600; color: var(--color-warning-text); }
.is-worried .at-missing-count { color: var(--color-danger-text); }
.at-missing-seen { font-size: 0.82rem; color: var(--color-text-secondary); }
.at-weekday { display: block; font-size: 0.8rem; color: var(--color-text-secondary); }
.at-absent { color: var(--color-danger-text); }
</style>
