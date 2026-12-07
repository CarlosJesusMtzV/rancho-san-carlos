<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'

import { getApiErrorMessage } from '../../../shared/api/errors'
import { UiBadge, UiBasePage, UiButton, UiCard, UiField, UiLoadError } from '../../../shared/components'
import { listAudit, listUsers } from '../api/accessApi'
import type { AuditAction, AuditItem, AuditPage, UserItem } from '../types/access'

// Bitácora de cambios: la llenan los triggers de la base en cada alta, cambio y baja; aquí solo se consulta.
const page = ref<AuditPage | null>(null)
const users = ref<UserItem[]>([])
const error = ref('')
const loading = ref(false)
const filter = reactive({ table: '', action: '', userId: '', recordId: '', from: '', to: '', page: 1 })

const actionLabel: Record<AuditAction, string> = { insert: 'Alta', update: 'Cambio', delete: 'Baja', restore: 'Recuperado' }
const actionTone: Record<AuditAction, 'success' | 'info' | 'danger' | 'warning'> = { insert: 'success', update: 'info', delete: 'danger', restore: 'warning' }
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
      page: filter.page,
    })
  } catch (cause) {
    error.value = getApiErrorMessage(cause)
  } finally {
    loading.value = false
  }
}

function search(): void {
  filter.page = 1
  void load()
}

function clear(): void {
  Object.assign(filter, { table: '', action: '', userId: '', recordId: '', from: '', to: '', page: 1 })
  void load()
}

function go(delta: number): void {
  filter.page = Math.min(pages.value, Math.max(1, filter.page + delta))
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

const when = (iso: string) => new Date(iso).toLocaleString('es-MX', { day: 'numeric', month: 'short', year: 'numeric', hour: '2-digit', minute: '2-digit', second: '2-digit' })
const shown = (value: string | null) => (value === null || value === '' ? '—' : value.length > 80 ? `${value.slice(0, 80)}…` : value)
const summary = (item: AuditItem) => (item.action === 'update' || item.action === 'restore' ? `${item.changes.length} campo${item.changes.length === 1 ? '' : 's'}` : '')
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
          <div class="audit-buttons">
            <UiButton type="submit" :loading="loading">Buscar</UiButton>
            <UiButton variant="secondary" @click="clear">Quitar filtros</UiButton>
          </div>
        </form>
      </UiCard>

      <UiLoadError v-if="error" :message="error" @retry="load" />
      <p v-else-if="!page" aria-busy="true">Cargando…</p>
      <template v-else>
        <p class="panel-muted">{{ page.total.toLocaleString('es-MX') }} cambio{{ page.total === 1 ? '' : 's' }} · página {{ page.page }} de {{ pages }}</p>
        <p v-if="page.items.length === 0" class="panel-muted">No hay cambios con estos filtros.</p>
        <ol class="audit-list" :aria-busy="loading">
          <li v-for="item in page.items" :key="item.id" class="audit-item">
            <header class="audit-head">
              <UiBadge :tone="actionTone[item.action]">{{ actionLabel[item.action] }}</UiBadge>
              <strong>{{ item.tableLabel }}</strong>
              <span v-if="item.recordId !== null" class="panel-muted">#{{ item.recordId }}</span>
              <span class="audit-meta">{{ item.userName }} · {{ when(item.changedAt) }}</span>
            </header>
            <details v-if="item.changes.length" :open="item.action === 'update'">
              <summary>{{ summary(item) || 'Ver datos' }}</summary>
              <div class="table-scroll">
                <table class="audit-table">
                  <thead>
                    <tr>
                      <th scope="col">Campo</th>
                      <th v-if="item.action !== 'insert'" scope="col">Antes</th>
                      <th v-if="item.action !== 'delete' || item.changes.some((change) => change.after !== null)" scope="col">Después</th>
                    </tr>
                  </thead>
                  <tbody>
                    <tr v-for="change in item.changes" :key="change.field">
                      <th scope="row"><code>{{ change.field }}</code></th>
                      <td v-if="item.action !== 'insert'">{{ shown(change.before) }}</td>
                      <td v-if="item.action !== 'delete' || item.changes.some((other) => other.after !== null)">{{ shown(change.after) }}</td>
                    </tr>
                  </tbody>
                </table>
              </div>
            </details>
          </li>
        </ol>
        <nav v-if="pages > 1" class="panel-pager" aria-label="Páginas de la bitácora">
          <UiButton variant="secondary" :disabled="filter.page <= 1 || loading" @click="go(-1)">Anterior</UiButton>
          <span>Página {{ filter.page }} de {{ pages }}</span>
          <UiButton variant="secondary" :disabled="filter.page >= pages || loading" @click="go(1)">Siguiente</UiButton>
        </nav>
      </template>
    </div>
  </UiBasePage>
</template>

<style scoped>
.audit-filters { display: grid; gap: 12px; grid-template-columns: repeat(auto-fill, minmax(min(100%, 180px), 1fr)); align-items: end; }
.audit-filters :deep(.field) { margin: 0; }
.audit-buttons { display: flex; flex-wrap: wrap; gap: 8px; }
.audit-list { list-style: none; margin: 0; padding: 0; display: grid; gap: 10px; }
.audit-item { padding: 12px 16px; border: 1px solid var(--color-border); border-radius: 12px; background: var(--color-surface-white); min-width: 0; }
.audit-head { display: flex; flex-wrap: wrap; align-items: center; gap: 6px 10px; }
.audit-meta { margin-left: auto; font-size: 0.88rem; color: var(--color-text-secondary); }
.audit-item details { margin-top: 8px; }
.audit-item summary { cursor: pointer; font-size: 0.9rem; color: var(--color-text-secondary); }
.audit-table { width: 100%; border-collapse: collapse; margin-top: 8px; font-size: 13px; }
.audit-table th, .audit-table td { padding: 6px 8px; text-align: left; border-bottom: 1px solid var(--color-border-light); vertical-align: top; overflow-wrap: anywhere; }
.audit-table th[scope='row'] { width: 30%; font-weight: 500; }
.table-scroll { overflow-x: auto; }
</style>
