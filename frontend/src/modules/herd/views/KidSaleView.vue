<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { RouterLink } from 'vue-router'

import { getApiErrorMessage } from '../../../shared/api/errors'
import { can } from '../../../shared/auth/session'
import { UiBadge, UiBasePage, UiCard, UiLoadError, UiMetric, UiTable } from '../../../shared/components'
import { getKidSaleCandidates } from '../api/herdApi'
import { formatDate, formatKg } from '../data/labels'
import type { KidSaleCandidate } from '../types/herd'

/** Meta de venta en pie: 40 días de pura leche u 8 kg. Igual que la vista v_kid_sale_candidates. */
const targetDays = 40
const targetKg = 8

const kids = ref<KidSaleCandidate[] | null>(null)
const error = ref('')

const rows = computed(() => (kids.value ?? []).map((kid) => ({ ...kid, id: kid.animalId })))
const ready = computed(() => rows.value.filter((kid) => kid.reachedSaleTarget).length)
const soon = computed(() => rows.value.filter((kid) => !kid.reachedSaleTarget && kid.ageDays >= targetDays - 10).length)

const columns = [
  { key: 'visualTag' as const, label: 'Arete' },
  { key: 'reachedSaleTarget' as const, label: 'Meta' },
  { key: 'ageDays' as const, label: 'Edad' },
  { key: 'lastWeightKg' as const, label: 'Peso' },
  { key: 'breedName' as const, label: 'Raza' },
  { key: 'damTag' as const, label: 'Madre' },
  { key: 'meatAllowedFrom' as const, label: 'Retiro sanitario' },
]

const ageText = (days: number) => (days === 1 ? '1 día' : `${days} días`)

async function load(): Promise<void> {
  error.value = ''
  try {
    kids.value = await getKidSaleCandidates()
  } catch (cause) {
    error.value = getApiErrorMessage(cause)
  }
}

onMounted(load)
</script>

<template>
  <UiBasePage
    fluid
    title="Cabritos para venta"
    :description="`Cabritos machos activos de menos de 6 meses, sin vender. Están listos con ${targetDays} días de pura leche o ${targetKg} kg (lo normal es de 8 a 10 kg). Las hembras se quedan en el hato.`"
  >
    <template #actions>
      <div class="panel-toolbar">
        <RouterLink class="btn secondary" :to="{ name: 'herd' }">Volver al hato</RouterLink>
        <RouterLink v-if="can('sales.livestock')" class="btn" to="/panel/ventas/nueva">Nueva venta</RouterLink>
      </div>
    </template>

    <UiLoadError v-if="error" :message="error" @retry="load" />
    <p v-else-if="!kids" aria-busy="true">Cargando…</p>

    <div v-else class="stack">
      <div class="panel-metrics">
        <UiCard metric><UiMetric label="Cabritos machos" :value="rows.length" /></UiCard>
        <UiCard metric><UiMetric label="Listos para venta" :value="ready" :description="`${targetDays} días u ${targetKg} kg`" /></UiCard>
        <UiCard metric><UiMetric label="Listos en 10 días o menos" :value="soon" /></UiCard>
      </div>

      <UiCard title="Cabritos">
        <p v-if="rows.length === 0" class="panel-muted">No hay cabritos machos en crecimiento.</p>
        <UiTable v-else label="Cabritos rumbo a la venta" :columns="columns" :rows="rows">
          <template #cell-visualTag="{ row }">
            <RouterLink class="panel-link" :to="{ name: 'herd-animal', params: { id: row.animalId } }">{{ row.visualTag }}</RouterLink>
          </template>
          <template #cell-reachedSaleTarget="{ row }">
            <UiBadge :tone="row.reachedSaleTarget ? 'success' : 'info'">
              {{ row.reachedSaleTarget ? 'Listo para venta' : `Faltan ${targetDays - row.ageDays} días` }}
            </UiBadge>
          </template>
          <template #cell-ageDays="{ row }">{{ ageText(row.ageDays) }}<span class="panel-muted"> · nació {{ formatDate(row.birthDate) }}</span></template>
          <template #cell-lastWeightKg="{ row }">
            {{ formatKg(row.lastWeightKg) }}<span class="panel-muted">{{ row.lastWeighedOn ? ` · ${formatDate(row.lastWeighedOn)}` : row.lastWeightKg ? ' · al nacer' : '' }}</span>
          </template>
          <template #cell-damTag="{ row }">{{ row.damTag ?? '—' }}</template>
          <template #cell-meatAllowedFrom="{ row }">
            <UiBadge v-if="row.meatAllowedFrom" tone="warning">Hasta {{ formatDate(row.meatAllowedFrom) }}</UiBadge>
            <template v-else>Sin retiro</template>
          </template>
        </UiTable>
      </UiCard>
    </div>
  </UiBasePage>
</template>
