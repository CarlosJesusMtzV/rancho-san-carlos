<script setup lang="ts">
import { onMounted, reactive, ref } from 'vue'

import { getApiErrorMessage } from '../../../shared/api/errors'
import { can } from '../../../shared/auth/session'
import { UiAlert, UiBadge, UiBasePage, UiButton, UiCard, UiField, UiLoadError, UiTable, UiToast } from '../../../shared/components'
import { formatDate } from '../../../shared/utils/format'
import { createVeterinarian, listVeterinarians, updateVeterinarian } from '../api/healthApi'
import type { Veterinarian } from '../types/health'

const toast = ref<InstanceType<typeof UiToast> | null>(null)
const vets = ref<Veterinarian[] | null>(null)
const error = ref('')
const form = reactive({ id: 0, fullName: '', phone: '', notes: '', active: true })
const saveError = ref('')
const saving = ref(false)

const columns = [
  { key: 'fullName' as const, label: 'Veterinario' },
  { key: 'phone' as const, label: 'Teléfono' },
  { key: 'visitCount' as const, label: 'Visitas' },
  { key: 'lastVisit' as const, label: 'Última visita' },
  { key: 'active' as const, label: 'Estado' },
  { key: 'id' as const, label: 'Acciones' },
]

async function load(): Promise<void> {
  error.value = ''
  try {
    vets.value = await listVeterinarians(true)
  } catch (cause) {
    error.value = getApiErrorMessage(cause)
  }
}
onMounted(load)

function reset(): void {
  Object.assign(form, { id: 0, fullName: '', phone: '', notes: '', active: true })
  saveError.value = ''
}

function edit(vet: Veterinarian): void {
  Object.assign(form, { id: vet.id, fullName: vet.fullName, phone: vet.phone ?? '', notes: vet.notes ?? '', active: vet.active })
  saveError.value = ''
}

async function save(): Promise<void> {
  if (saving.value) return
  saveError.value = form.fullName.trim() ? '' : 'Escribe el nombre del veterinario.'
  if (saveError.value) return
  saving.value = true
  try {
    const input = { fullName: form.fullName.trim(), phone: form.phone.trim() || null, notes: form.notes.trim() || null, active: form.active }
    const saved = form.id ? await updateVeterinarian(form.id, input) : await createVeterinarian(input)
    toast.value?.show(form.id ? `${saved.fullName} actualizado.` : `${saved.fullName} agregado a la lista.`)
    reset()
    await load()
  } catch (cause) {
    saveError.value = getApiErrorMessage(cause)
  } finally {
    saving.value = false
  }
}

async function toggle(vet: Veterinarian): Promise<void> {
  try {
    await updateVeterinarian(vet.id, { fullName: vet.fullName, phone: vet.phone, notes: vet.notes, active: !vet.active })
    toast.value?.show(vet.active ? `${vet.fullName} dado de baja: ya no sale en la lista de la visita.` : `${vet.fullName} dado de alta.`)
    await load()
  } catch (cause) {
    error.value = getApiErrorMessage(cause)
  }
}
</script>

<template>
  <UiBasePage fluid title="Veterinarios" description="Los que vienen al rancho. En cada visita se elige quién vino; si llega uno nuevo, se escribe en «Otro» y queda aquí.">
    <UiLoadError v-if="error" :message="error" @retry="load" />
    <p v-else-if="!vets" aria-busy="true">Cargando…</p>

    <div v-else class="stack">
      <UiCard v-if="can('health.write')" :title="form.id ? `Editar a ${form.fullName}` : 'Agregar veterinario'">
        <form class="panel-form" novalidate @submit.prevent="save">
          <UiField v-model="form.fullName" label="Nombre *" maxlength="120" placeholder="Ej. MVZ Juan Pérez" required />
          <UiField v-model="form.phone" label="Teléfono" type="tel" inputmode="tel" maxlength="20" />
          <div class="panel-span"><UiField v-model="form.notes" label="Notas" maxlength="255" placeholder="Ej. Viene los martes; especialista en cabras" /></div>
          <div class="panel-span panel-actions">
            <UiButton type="submit" :loading="saving">{{ form.id ? 'Guardar cambios' : 'Agregar a la lista' }}</UiButton>
            <UiButton v-if="form.id" variant="secondary" @click="reset">Cancelar</UiButton>
          </div>
          <div v-if="saveError" class="panel-span"><UiAlert tone="danger" title="No se guardó">{{ saveError }}</UiAlert></div>
        </form>
      </UiCard>

      <UiCard title="Lista" description="Los de baja no salen al registrar una visita, pero sus visitas se conservan.">
        <p v-if="vets.length === 0" class="panel-muted">Aún no hay veterinarios.</p>
        <UiTable v-else label="Veterinarios" :columns="columns" :rows="vets">
          <template #cell-fullName="{ row }">
            <strong>{{ row.fullName }}</strong>
            <span v-if="row.notes" class="panel-muted"><br />{{ row.notes }}</span>
          </template>
          <template #cell-phone="{ row }">
            <a v-if="row.phone" class="panel-link" :href="`tel:${row.phone.replace(/[^0-9+]/g, '')}`">{{ row.phone }}</a>
            <span v-else class="panel-muted">—</span>
          </template>
          <template #cell-lastVisit="{ row }">{{ row.lastVisit ? formatDate(row.lastVisit) : '—' }}</template>
          <template #cell-active="{ row }"><UiBadge :tone="row.active ? 'success' : 'warning'">{{ row.active ? 'Activo' : 'De baja' }}</UiBadge></template>
          <template #cell-id="{ row }">
            <div v-if="can('health.write')" class="panel-toolbar">
              <UiButton variant="secondary" :aria-label="`Editar ${row.fullName}`" @click="edit(row)">Editar</UiButton>
              <UiButton variant="secondary" @click="toggle(row)">{{ row.active ? 'Dar de baja' : 'Dar de alta' }}</UiButton>
            </div>
          </template>
        </UiTable>
      </UiCard>
    </div>

    <UiToast ref="toast" />
  </UiBasePage>
</template>
