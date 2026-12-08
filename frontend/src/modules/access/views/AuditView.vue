<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'

import { getApiErrorMessage } from '../../../shared/api/errors'
import { UiAlert, UiBasePage, UiButton, UiCard, UiField, UiLoadError, UiPager, UiToggle } from '../../../shared/components'
import { exportAudit, listAudit, listUsers } from '../api/accessApi'
import type { AuditAction, AuditChange, AuditItem, AuditPage, UserItem } from '../types/access'

// Bitácora de cambios: la llenan los triggers de la base en cada alta, cambio y baja; aquí solo se consulta.
const page = ref<AuditPage | null>(null)
const users = ref<UserItem[]>([])
const error = ref('')
const loading = ref(false)
const filter = reactive({ table: '', action: '', userId: '', recordId: '', from: '', to: '', logins: false, page: 1 })

const actionLabel: Record<AuditAction, string> = { insert: 'Alta', update: 'Cambio', delete: 'Baja', restore: 'Recuperado' }
const actionOptions = [
  { value: '', label: 'Todas' },
  ...Object.entries(actionLabel).map(([value, label]) => ({ value, label })),
]
const tableOptions = computed(() => [{ value: '', label: 'Todas las tablas' }, ...(page.value?.tables ?? []).map((table) => ({ value: table.name, label: table.label }))])
const userOptions = computed(() => [
  { value: '', label: 'Todos' },
  { value: '0', label: 'Página pública o sistema' },
  ...users.value.map((user) => ({ value: String(user.id), label: user.fullName })),
])
const pages = computed(() => (page.value ? Math.max(1, Math.ceil(page.value.total / page.value.pageSize)) : 1))

async function load(): Promise<void> {
  error.value = ''
  loading.value = true
  try {
    page.value = await listAudit({
      table: filter.table || undefined,
      action: filter.action || undefined,
      userId: filter.userId === '' ? undefined : Number(filter.userId),
      recordId: filter.recordId ? Number(filter.recordId) : undefined,
      from: filter.from || undefined,
      to: filter.to || undefined,
      logins: filter.logins || undefined,
      page: filter.page,
    })
  } catch (cause) {
    error.value = getApiErrorMessage(cause)
  } finally {
    loading.value = false
  }
}

// El Excel lleva los mismos filtros que la pantalla.
const exporting = ref(false)
const exportError = ref('')
async function exportExcel(): Promise<void> {
  exporting.value = true
  exportError.value = ''
  try {
    await exportAudit({
      table: filter.table || undefined,
      action: filter.action || undefined,
      userId: filter.userId === '' ? undefined : Number(filter.userId),
      recordId: filter.recordId ? Number(filter.recordId) : undefined,
      from: filter.from || undefined,
      to: filter.to || undefined,
      logins: filter.logins || undefined,
    })
  } catch (cause) {
    exportError.value = getApiErrorMessage(cause)
  } finally {
    exporting.value = false
  }
}

function search(): void {
  filter.page = 1
  void load()
}

function clear(): void {
  Object.assign(filter, { table: '', action: '', userId: '', recordId: '', from: '', to: '', logins: false, page: 1 })
  void load()
}

onMounted(async () => {
  await load()
  try {
    users.value = await listUsers()
  } catch {
    // Sin la lista de usuarios solo falta ese filtro.
  }
})

const ranchDay = (iso: string) => new Date(iso).toLocaleDateString('en-CA', { timeZone: 'America/Monterrey' })
const when = (iso: string) =>
  new Date(iso).toLocaleString('es-MX', { timeZone: 'America/Monterrey', day: 'numeric', month: 'long', year: 'numeric', hour: '2-digit', minute: '2-digit', second: '2-digit' })
const hour = (iso: string) => new Date(iso).toLocaleTimeString('es-MX', { timeZone: 'America/Monterrey', hour: 'numeric', minute: '2-digit' })

// Los cambios agrupados por día del rancho, con «Hoy» y «Ayer».
const days = computed(() => {
  const today = ranchDay(new Date().toISOString())
  const yesterday = ranchDay(new Date(Date.now() - 864e5).toISOString())
  const groups: { key: string; title: string; items: AuditItem[] }[] = []
  for (const item of page.value?.items ?? []) {
    const key = ranchDay(item.changedAt)
    let group = groups.at(-1)
    if (!group || group.key !== key) {
      const date = new Date(`${key}T12:00:00`).toLocaleDateString('es-MX', { weekday: 'long', day: 'numeric', month: 'long', year: 'numeric' })
      group = { key, title: key === today ? `Hoy · ${date}` : key === yesterday ? `Ayer · ${date}` : date, items: [] }
      groups.push(group)
    }
    group.items.push(item)
  }
  return groups
})

const actionVerb: Record<AuditAction, string> = { insert: 'Alta', update: 'Cambio', delete: 'Baja', restore: 'Recuperado' }
const title = (item: AuditItem) => item.description ?? (item.recordId !== null ? `${item.tableLabel} #${item.recordId}` : item.tableLabel)
const preview = 4
const expanded = reactive(new Set<number>())
const toggle = (id: number) => (expanded.has(id) ? expanded.delete(id) : expanded.add(id))
const shownChanges = (item: AuditItem) => (item.action === 'update' || item.action === 'restore' || expanded.has(item.id) ? item.changes : item.changes.slice(0, preview))
const value = (item: AuditItem, change: AuditChange) => (item.action === 'delete' ? change.before : change.after)
const initials = (name: string) =>
  name
    .split(/\s+/)
    .filter(Boolean)
    .slice(0, 2)
    .map((word) => word[0]?.toUpperCase())
    .join('')
</script>

<template>
  <UiBasePage fluid title="Bitácora de cambios" description="Quién dio de alta, cambió o dio de baja cada registro y cuándo. La guarda la base de datos con un trigger por tabla; no se puede editar.">
    <div class="stack">
      <UiCard>
        <form class="audit-filters" @submit.prevent="search">
          <UiField v-model="filter.table" as="select" label="Tabla" :options="tableOptions" />
          <UiField v-model="filter.action" as="select" label="Acción" :options="actionOptions" />
          <UiField v-model="filter.userId" as="select" label="Usuario" :options="userOptions" />
          <UiField v-model="filter.recordId" label="Registro (id)" inputmode="numeric" />
          <UiField v-model="filter.from" label="Desde" type="date" />
          <UiField v-model="filter.to" label="Hasta" type="date" />
          <div class="audit-actions">
            <UiToggle v-model="filter.logins" type="switch" label="Mostrar entradas al sistema" @update:model-value="search" />
            <div class="audit-buttons">
              <UiButton variant="secondary" @click="clear">Quitar filtros</UiButton>
              <UiButton variant="secondary" :loading="exporting" @click="exportExcel">Exportar a Excel</UiButton>
              <UiButton type="submit" :loading="loading">Buscar</UiButton>
            </div>
          </div>
        </form>
      </UiCard>

      <UiAlert v-if="exportError" tone="danger" title="No se pudo exportar">{{ exportError }}</UiAlert>
      <UiLoadError v-if="error" :message="error" @retry="load" />
      <p v-else-if="!page" aria-busy="true">Cargando…</p>
      <template v-else>
        <p class="panel-muted">{{ page.total.toLocaleString('es-MX') }} cambio{{ page.total === 1 ? '' : 's' }} · página {{ page.page }} de {{ pages }}</p>
        <p v-if="page.items.length === 0" class="panel-muted">No hay cambios con estos filtros.</p>
        <section v-for="day in days" :key="day.key" class="audit-day" :aria-busy="loading">
          <h2 class="audit-day-title">{{ day.title }}</h2>
          <ol class="audit-list">
            <li v-for="item in day.items" :key="item.id" class="audit-item" :class="item.summary ? 'is-account' : `is-${item.action}`">
              <span class="audit-icon" aria-hidden="true">
                <svg v-if="item.summary" viewBox="0 0 24 24"><path d="M10 17l5-5-5-5M15 12H3M14 4h5a2 2 0 0 1 2 2v12a2 2 0 0 1-2 2h-5" /></svg>
                <svg v-else-if="item.action === 'insert'" viewBox="0 0 24 24"><path d="M12 5v14M5 12h14" /></svg>
                <svg v-else-if="item.action === 'update'" viewBox="0 0 24 24"><path d="M4 20h4L19 9l-4-4L4 16v4zM14 6l4 4" /></svg>
                <svg v-else-if="item.action === 'delete'" viewBox="0 0 24 24"><path d="M4 7h16M9 7V4h6v3M6 7l1 13h10l1-13" /></svg>
                <svg v-else viewBox="0 0 24 24"><path d="M4 12a8 8 0 1 0 3-6.2M4 4v4h4" /></svg>
              </span>

              <div class="audit-body">
                <template v-if="item.summary">
                  <p class="audit-title"><strong>{{ item.userName }}</strong> · {{ item.summary }}</p>
                  <p class="audit-meta"><time :datetime="item.changedAt" :title="when(item.changedAt)">{{ hour(item.changedAt) }}</time></p>
                </template>
                <template v-else>
                  <p class="audit-title">{{ title(item) }}</p>
                  <p class="audit-meta">
                    <span class="audit-action">{{ actionVerb[item.action] }}</span>
                    <span>en {{ item.tableLabel }}</span>
                    <span v-if="item.description && item.recordId !== null" class="audit-record">#{{ item.recordId }}</span>
                    <span class="audit-sep" aria-hidden="true">·</span>
                    <span class="audit-user"><span class="audit-avatar" aria-hidden="true">{{ initials(item.userName) }}</span>{{ item.userName }}</span>
                    <span class="audit-sep" aria-hidden="true">·</span>
                    <time :datetime="item.changedAt" :title="when(item.changedAt)">{{ hour(item.changedAt) }}</time>
                  </p>

                  <ul v-if="item.action === 'update' || item.action === 'restore'" class="audit-diff">
                    <li v-for="change in shownChanges(item)" :key="change.field">
                      <span class="audit-label">{{ change.label }}</span>
                      <span class="audit-values">
                        <del v-if="change.before !== null">{{ change.before }}</del>
                        <span v-else class="audit-empty">vacío</span>
                        <span class="audit-arrow" aria-label="cambió a">→</span>
                        <ins v-if="change.after !== null">{{ change.after }}</ins>
                        <span v-else class="audit-empty">vacío</span>
                      </span>
                    </li>
                  </ul>
                  <template v-else-if="item.changes.length">
                    <dl class="audit-fields">
                      <div v-for="change in shownChanges(item)" :key="change.field">
                        <dt>{{ change.label }}</dt>
                        <dd>{{ value(item, change) ?? '—' }}</dd>
                      </div>
                    </dl>
                    <button v-if="item.changes.length > preview" type="button" class="audit-more" :aria-expanded="expanded.has(item.id)" @click="toggle(item.id)">
                      {{ expanded.has(item.id) ? 'Ver menos' : `Ver los ${item.changes.length} datos` }}
                    </button>
                  </template>
                </template>
              </div>
            </li>
          </ol>
        </section>
        <UiPager v-model="filter.page" :total="page.total" :page-size="page.pageSize" label="Páginas de la bitácora" @update:model-value="load" />
      </template>
    </div>
  </UiBasePage>
</template>

<style scoped>
.audit-filters { display: grid; gap: 12px; grid-template-columns: repeat(auto-fill, minmax(min(100%, 180px), 1fr)); align-items: end; }
.audit-filters :deep(.field) { margin: 0; }
.audit-actions { grid-column: 1 / -1; display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 12px; padding-top: 4px; }
.audit-buttons { display: flex; flex-wrap: wrap; gap: 8px; }

.audit-day { display: grid; gap: 10px; }
.audit-day + .audit-day { margin-top: 8px; }
.audit-day-title { margin: 0; font-size: 0.82rem; font-weight: 600; letter-spacing: 0.06em; text-transform: uppercase; color: var(--color-text-secondary); }
.audit-day-title::first-letter { text-transform: uppercase; }
.audit-list { list-style: none; margin: 0; padding: 0; display: grid; gap: 8px; }

.audit-item { --tone: var(--color-info); --tone-bg: var(--color-info-bg); display: grid; grid-template-columns: 36px 1fr; gap: 14px; padding: 14px 18px; border: 1px solid var(--color-border-light); border-radius: 14px; background: var(--color-surface-white); min-width: 0; }
.audit-item.is-insert { --tone: var(--color-success); --tone-bg: var(--color-success-bg); }
.audit-item.is-delete { --tone: var(--color-danger); --tone-bg: var(--color-danger-bg); }
.audit-item.is-restore { --tone: var(--color-warning); --tone-bg: var(--color-warning-bg); }
.audit-item.is-account { --tone: var(--color-text-secondary); --tone-bg: var(--color-bg-light); padding-block: 10px; align-items: center; }
.audit-icon { width: 36px; height: 36px; border-radius: 50%; display: grid; place-items: center; background: var(--tone-bg); color: var(--tone); }
.audit-icon svg { width: 18px; height: 18px; fill: none; stroke: currentColor; stroke-width: 2; stroke-linecap: round; stroke-linejoin: round; }
.audit-body { min-width: 0; display: grid; gap: 4px; }
.is-account .audit-body { display: flex; flex-wrap: wrap; align-items: baseline; justify-content: space-between; gap: 4px 12px; }

.audit-title { margin: 0; font-size: 1rem; font-weight: 600; color: var(--color-text-primary); overflow-wrap: anywhere; }
.is-account .audit-title { font-weight: 400; font-size: 0.95rem; }
.audit-meta { margin: 0; display: flex; flex-wrap: wrap; align-items: center; gap: 4px 6px; font-size: 0.86rem; color: var(--color-text-secondary); }
.audit-action { font-weight: 600; color: var(--tone); }
.audit-record { font-variant-numeric: tabular-nums; color: var(--color-text-muted); }
.audit-sep { color: var(--color-border-medium); }
.audit-user { display: inline-flex; align-items: center; gap: 6px; }
.audit-avatar { width: 20px; height: 20px; border-radius: 50%; display: inline-grid; place-items: center; font-size: 0.62rem; font-weight: 700; background: var(--color-bg-light); color: var(--color-text-primary); border: 1px solid var(--color-border); }

.audit-diff { list-style: none; margin: 8px 0 0; padding: 0; display: grid; gap: 6px; }
.audit-diff li { display: grid; grid-template-columns: minmax(120px, 200px) 1fr; gap: 12px; align-items: baseline; font-size: 0.92rem; }
.audit-label { color: var(--color-text-secondary); }
.audit-values { display: flex; flex-wrap: wrap; align-items: baseline; gap: 6px; min-width: 0; overflow-wrap: anywhere; }
.audit-values del { color: var(--color-danger-text); background: var(--color-danger-bg); text-decoration-thickness: 1px; padding: 1px 6px; border-radius: 6px; }
.audit-values ins { text-decoration: none; font-weight: 600; color: var(--color-success-text); background: var(--color-success-bg); padding: 1px 6px; border-radius: 6px; }
.audit-arrow { color: var(--color-text-muted); }
.audit-empty { font-style: italic; color: var(--color-text-muted); }

.audit-fields { margin: 8px 0 0; display: grid; grid-template-columns: repeat(auto-fill, minmax(min(100%, 190px), 1fr)); gap: 10px 20px; }
.audit-fields div { min-width: 0; }
.audit-fields dt { font-size: 0.78rem; color: var(--color-text-secondary); }
.audit-fields dd { margin: 2px 0 0; font-size: 0.94rem; color: var(--color-text-primary); overflow-wrap: anywhere; }
.audit-more { justify-self: start; margin-top: 4px; padding: 0; border: 0; background: none; font: inherit; font-size: 0.88rem; font-weight: 600; color: var(--color-primary); cursor: pointer; }
.audit-more:hover { text-decoration: underline; }

@media (max-width: 560px) {
  .audit-item { grid-template-columns: 28px 1fr; gap: 10px; padding: 12px; }
  .audit-icon { width: 28px; height: 28px; }
  .audit-diff li { grid-template-columns: 1fr; gap: 2px; }
}
</style>
