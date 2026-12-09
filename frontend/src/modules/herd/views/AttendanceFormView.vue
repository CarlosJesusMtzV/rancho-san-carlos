<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'
import { RouterLink, useRoute, useRouter } from 'vue-router'

import { getApiErrorMessage } from '../../../shared/api/errors'
import { can } from '../../../shared/auth/session'
import { UiAlert, UiBasePage, UiButton, UiCard, UiChip, UiDialog, UiField, UiLoadError, UiToast } from '../../../shared/components'
import { createAttendance, deleteAttendance, getAttendance, listAnimals, listMissing, updateAttendance } from '../api/herdApi'
import { formatDate, todayIso } from '../data/labels'
import type { AttendanceDetail } from '../types/herd'

// Pasar lista al ganado bovino: cada animal activo «Vino» o «Faltó». Al pasar lista nueva todos empiezan en «Vino»
// y solo se marcan los que faltaron. Al abrir uno guardado se corrige en su lugar.
type Mark = true | false | null
interface Row {
  animalId: number
  visualTag: string
  name: string | null
  markings: string | null
  active: boolean
  /** null: no estaba en ese pase de lista (animal que llegó después). */
  present: Mark
  missedBefore: number
}

const route = useRoute()
const router = useRouter()
const id = computed(() => (route.params.id ? Number(route.params.id) : null))
const editable = can('herd.write')
const canDelete = can('herd.delete')

const rows = ref<Row[]>([])
const saved = ref<AttendanceDetail | null>(null)
const form = reactive({ checkDate: todayIso(), feed: '', notes: '' })
const loading = ref(true)
const loadError = ref('')
const error = ref('')
const busy = ref(false)
const search = ref('')
const show = ref<'all' | 'absent'>('all')
const confirmDelete = ref(false)
const toast = ref<InstanceType<typeof UiToast> | null>(null)

async function load(): Promise<void> {
  loading.value = true
  loadError.value = ''
  try {
    const [herd, missing, detail] = await Promise.all([
      listAnimals({ speciesId: 1, status: 'active', pageSize: 500 }),
      listMissing(),
      id.value ? getAttendance(id.value) : Promise.resolve(null),
    ])
    const missed = new Map(missing.map((item) => [item.animalId, item.absences]))
    const marked = new Map(detail?.animals.map((item) => [item.animalId, item]) ?? [])
    const list: Row[] = herd.items.map((animal) => ({
      animalId: animal.id,
      visualTag: animal.visualTag,
      name: animal.name,
      markings: null,
      active: true,
      present: detail ? (marked.get(animal.id)?.present ?? null) : true,
      missedBefore: missed.get(animal.id) ?? 0,
    }))
    // En uno guardado también van los que ya salieron del hato después de ese día.
    for (const item of detail?.animals ?? []) {
      if (!herd.items.some((animal) => animal.id === item.animalId)) {
        list.push({ ...item, missedBefore: 0 })
      }
    }
    rows.value = list.sort((a, b) => a.visualTag.localeCompare(b.visualTag, 'es', { numeric: true }))
    if (detail) {
      saved.value = detail
      Object.assign(form, { checkDate: detail.checkDate, feed: detail.feed ?? '', notes: detail.notes ?? '' })
    }
  } catch (cause) {
    loadError.value = getApiErrorMessage(cause)
  } finally {
    loading.value = false
  }
}

onMounted(load)

const present = computed(() => rows.value.filter((row) => row.present === true).length)
const absent = computed(() => rows.value.filter((row) => row.present === false).length)
const unmarked = computed(() => rows.value.filter((row) => row.present === null).length)
const visible = computed(() => {
  const text = search.value.trim().toLowerCase()
  return rows.value.filter(
    (row) =>
      (show.value === 'all' || row.present === false) &&
      (!text || row.visualTag.toLowerCase().includes(text) || (row.name ?? '').toLowerCase().includes(text)),
  )
})

function markAll(value: boolean): void {
  for (const row of rows.value) if (row.active || row.present !== null) row.present = value
}

async function save(): Promise<void> {
  error.value = ''
  if (!form.checkDate) {
    error.value = 'Elige la fecha.'
    return
  }
  const animals = rows.value.filter((row) => row.present !== null).map((row) => ({ animalId: row.animalId, present: row.present === true }))
  if (animals.length === 0) {
    error.value = 'Marca al menos un animal.'
    return
  }
  busy.value = true
  try {
    const input = { checkDate: form.checkDate, feed: form.feed.trim() || null, notes: form.notes.trim() || null, animals }
    if (id.value) {
      saved.value = await updateAttendance(id.value, input)
      toast.value?.show('Pase de lista corregido.')
    } else {
      const created = await createAttendance(input)
      await router.replace({ name: 'herd-attendance-check', params: { id: created.id }, query: { guardado: '1' } })
      await load()
      toast.value?.show(`Listo: vinieron ${created.present} y faltaron ${created.absent}.`)
    }
  } catch (cause) {
    error.value = getApiErrorMessage(cause)
  } finally {
    busy.value = false
  }
}

async function remove(): Promise<void> {
  if (!id.value) return
  busy.value = true
  try {
    await deleteAttendance(id.value)
    await router.push({ name: 'herd-attendance' })
  } catch (cause) {
    error.value = getApiErrorMessage(cause)
    confirmDelete.value = false
  } finally {
    busy.value = false
  }
}
</script>

<template>
  <UiBasePage
    fluid
    :title="id ? `Pase de lista del ${formatDate(saved?.checkDate ?? form.checkDate)}` : 'Pasar lista'"
    :description="id ? 'Quiénes vinieron y quiénes faltaron ese día.' : 'Todos empiezan en «Vino»: marca solo los que faltaron.'"
  >
    <template #actions>
      <div class="panel-toolbar">
        <RouterLink class="btn secondary" :to="{ name: 'herd-attendance' }">Volver a asistencia</RouterLink>
        <UiButton v-if="id && canDelete" variant="secondary" @click="confirmDelete = true">Eliminar</UiButton>
      </div>
    </template>

    <UiLoadError v-if="loadError" :message="loadError" @retry="load" />
    <p v-else-if="loading" aria-busy="true">Cargando…</p>

    <form v-else class="stack" novalidate @submit.prevent="save">
      <UiCard title="Pase de lista">
        <div class="at-head">
          <UiField v-model="form.checkDate" label="Fecha *" type="date" :max="todayIso()" :disabled="!editable" />
          <UiField v-model="form.feed" label="Alimento que se le echó" placeholder="Ej. 4 bultos de pollinaza" maxlength="255" :disabled="!editable" />
          <UiField v-model="form.notes" label="Notas" maxlength="255" :disabled="!editable" />
        </div>
      </UiCard>

      <UiCard title="¿Quiénes vinieron?">
        <div class="at-counts" aria-live="polite">
          <span class="at-count is-present"><strong>{{ present }}</strong> vinieron</span>
          <span class="at-count is-absent"><strong>{{ absent }}</strong> faltaron</span>
          <span v-if="unmarked" class="at-count"><strong>{{ unmarked }}</strong> sin anotar</span>
          <span class="at-count">de {{ rows.length }} bovinos</span>
        </div>

        <div class="at-tools">
          <UiField v-model="search" label="Buscar por arete o nombre" placeholder="Ej. 505366961 o Lola" />
          <div class="panel-chips" role="group" aria-label="Qué mostrar">
            <UiChip :pressed="show === 'all'" @click="show = 'all'">Todos</UiChip>
            <UiChip :pressed="show === 'absent'" @click="show = 'absent'">Solo los que faltaron</UiChip>
          </div>
          <div v-if="editable" class="at-bulk">
            <UiButton variant="secondary" @click="markAll(true)">Todos vinieron</UiButton>
            <UiButton variant="secondary" @click="markAll(false)">Nadie ha venido</UiButton>
          </div>
        </div>

        <p v-if="rows.length === 0" class="panel-muted">No hay bovinos activos en el hato.</p>
        <p v-else-if="visible.length === 0" class="panel-muted">Ninguno coincide.</p>
        <ul v-else class="at-list">
          <li v-for="row in visible" :key="row.animalId" :class="row.present === false ? 'is-absent' : row.present === null ? 'is-unmarked' : ''">
            <div class="at-animal">
              <span class="at-tag">{{ row.visualTag }}</span>
              <span class="at-name">{{ row.name ?? 'Sin nombre' }}</span>
              <span v-if="!row.active" class="at-note">Ya salió del hato</span>
              <span v-else-if="row.present === null" class="at-note">No estaba en este pase de lista</span>
              <span v-else-if="!id && row.missedBefore" class="at-note is-warn">
                {{ row.missedBefore === 1 ? 'Faltó la vez pasada' : `Lleva ${row.missedBefore} faltas seguidas` }}
              </span>
            </div>
            <div class="at-toggle" role="group" :aria-label="`${row.visualTag}: ¿vino?`">
              <button type="button" class="at-btn is-yes" :aria-pressed="row.present === true" :disabled="!editable" @click="row.present = true">Vino</button>
              <button type="button" class="at-btn is-no" :aria-pressed="row.present === false" :disabled="!editable" @click="row.present = false">Faltó</button>
            </div>
          </li>
        </ul>
      </UiCard>

      <UiAlert v-if="error" tone="danger" title="No se guardó">{{ error }}</UiAlert>
      <div v-if="editable" class="panel-toolbar">
        <UiButton type="submit" :loading="busy">{{ id ? 'Guardar cambios' : 'Guardar pase de lista' }}</UiButton>
      </div>
    </form>

    <UiDialog v-model="confirmDelete" title="Eliminar pase de lista">
      <p>Se quita el pase de lista del {{ formatDate(saved?.checkDate) }} y dejan de contar sus faltas.</p>
      <template #actions>
        <UiButton :loading="busy" @click="remove">Eliminar</UiButton>
        <UiButton variant="secondary" @click="confirmDelete = false">Cancelar</UiButton>
      </template>
    </UiDialog>
    <UiToast ref="toast" />
  </UiBasePage>
</template>

<style scoped>
.at-head { display: grid; gap: 12px; grid-template-columns: minmax(160px, 200px) 1fr 1fr; }
.at-head :deep(.field) { margin: 0; }
.at-counts { display: flex; flex-wrap: wrap; gap: 8px 18px; margin-bottom: 14px; font-size: 0.95rem; color: var(--color-text-secondary); }
.at-count strong { font-size: 1.3rem; color: var(--color-text-primary); }
.at-count.is-present strong { color: var(--color-success-text); }
.at-count.is-absent strong { color: var(--color-danger-text); }
.at-tools { display: grid; gap: 10px; grid-template-columns: minmax(0, 1fr) auto auto; align-items: end; margin-bottom: 12px; }
.at-tools :deep(.field) { margin: 0; }
.at-bulk { display: flex; flex-wrap: wrap; gap: 8px; }

.at-list { list-style: none; margin: 0; padding: 0; display: grid; gap: 6px; grid-template-columns: repeat(auto-fill, minmax(min(100%, 360px), 1fr)); }
.at-list li { display: flex; align-items: center; justify-content: space-between; gap: 12px; padding: 10px 12px; border: 1px solid var(--color-border-light); border-left: 4px solid var(--color-success); border-radius: 12px; background: var(--color-surface-white); min-width: 0; }
.at-list li.is-absent { border-left-color: var(--color-danger); background: var(--color-danger-bg); }
.at-list li.is-unmarked { border-left-color: var(--color-border-medium); }
.at-animal { display: grid; min-width: 0; }
.at-tag { font-weight: 700; font-variant-numeric: tabular-nums; color: var(--color-text-primary); }
.at-name { font-size: 0.88rem; color: var(--color-text-secondary); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.at-note { font-size: 0.78rem; color: var(--color-text-muted); }
.at-note.is-warn { color: var(--color-warning-text); font-weight: 600; }

.at-toggle { display: inline-flex; flex: none; border: 1px solid var(--color-border); border-radius: 999px; overflow: hidden; }
.at-btn { min-height: 40px; min-width: 64px; padding: 0 14px; border: 0; background: var(--color-surface-white); font: inherit; font-size: 0.9rem; color: var(--color-text-secondary); cursor: pointer; }
.at-btn + .at-btn { border-left: 1px solid var(--color-border); }
.at-btn.is-yes[aria-pressed='true'] { background: var(--color-success); color: var(--color-surface-white); font-weight: 600; }
.at-btn.is-no[aria-pressed='true'] { background: var(--color-danger); color: var(--color-surface-white); font-weight: 600; }
.at-btn:disabled { cursor: default; }
.at-btn:focus-visible { outline: 2px solid var(--color-primary); outline-offset: -2px; }

@media (max-width: 720px) {
  .at-head, .at-tools { grid-template-columns: 1fr; }
}
</style>
