<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { RouterLink, useRoute, useRouter } from 'vue-router'

import { getApiErrorMessage } from '../../../shared/api/errors'
import { can } from '../../../shared/auth/session'
import { UiBadge, UiBasePage, UiCard, UiLoadError, UiMetric, UiTable, UiToast, UiToggle } from '../../../shared/components'
import { formatDate } from '../../../shared/utils/format'
import { getSummary, listStock } from '../api/cheeseApi'
import ProductionCharts from '../components/ProductionCharts.vue'
import { formatQuantity } from '../data/labels'
import type { CheeseSummary, StockItem } from '../types/cheese'

const route = useRoute()
const router = useRouter()
const toast = ref<InstanceType<typeof UiToast> | null>(null)

const summary = ref<CheeseSummary | null>(null)
const stock = ref<StockItem[] | null>(null)
const showAll = ref(false)
const error = ref('')

const rows = computed(() => (stock.value ?? []).map((item) => ({ ...item, id: `${item.source}-${item.sourceId}` })))
const columns = [
  { key: 'code' as const, label: 'Tanda o compra' },
  { key: 'productName' as const, label: 'Queso' },
  { key: 'entryDate' as const, label: 'Entró' },
  { key: 'available' as const, label: 'Disponible' },
]

const detailRoute = (item: StockItem) =>
  item.source === 'batch' ? { name: 'cheese-batch', params: { id: item.parentId } } : { name: 'cheese-purchase', params: { id: item.parentId } }

async function load(): Promise<void> {
  error.value = ''
  try {
    ;[summary.value, stock.value] = await Promise.all([getSummary(), listStock(showAll.value)])
  } catch (cause) {
    error.value = getApiErrorMessage(cause)
  }
}

async function toggleAll(value: boolean): Promise<void> {
  showAll.value = value
  try {
    stock.value = await listStock(value)
  } catch (cause) {
    toast.value?.show(getApiErrorMessage(cause))
  }
}

onMounted(async () => {
  await load()
  if (typeof route.query.guardado === 'string' && route.query.guardado) {
    toast.value?.show(route.query.guardado)
    void router.replace({ query: {} })
  }
})
</script>

<template>
  <UiBasePage fluid title="Quesería" description="Canasta y panela de leche de cabra (ordeña propia y leche comprada a productores); asadero de proveedor para reventa.">
    <template #actions>
      <div class="panel-toolbar">
        <RouterLink v-if="can('cheese.produce')" class="btn" :to="{ name: 'cheese-batch-new' }">Registrar tanda</RouterLink>
        <RouterLink v-if="can('cheese.purchases')" class="btn secondary" :to="{ name: 'cheese-purchase-new' }">Comprar asadero</RouterLink>
        <RouterLink class="btn secondary" :to="{ name: 'cheese-history' }">Historial</RouterLink>
      </div>
    </template>

    <UiLoadError v-if="error" :message="error" @retry="load" />
    <p v-else-if="!summary || !stock" aria-busy="true">Cargando…</p>

    <div v-else class="stack">
      <div class="panel-metrics">
        <UiCard v-for="product in summary.products" :key="product.productId" metric>
          <UiMetric
            :label="product.productName"
            :value="formatQuantity(product.available, product.saleUnit)"
            :description="product.sku === 'QSO-ASA' ? 'De proveedor, leche de vaca' : 'Leche de cabra'"
          />
        </UiCard>
      </div>

      <ProductionCharts />
      <UiCard title="Existencias" :description="showAll ? 'Incluye lo agotado de los últimos 90 días.' : 'Solo lo que queda, de lo más viejo a lo más nuevo.'">
        <div class="panel-filters">
          <UiToggle :model-value="showAll" label="Mostrar agotados" @update:model-value="toggleAll" />
        </div>
        <p v-if="rows.length === 0" class="panel-muted">
          No hay queso en existencia.
          <RouterLink v-if="can('cheese.produce')" class="panel-link" :to="{ name: 'cheese-batch-new' }">Registrar una tanda</RouterLink>
        </p>
        <UiTable v-else label="Existencias de queso" :columns="columns" :rows="rows">
          <template #cell-code="{ row }">
            <RouterLink v-if="row.source === 'batch' || can('cheese.purchases')" class="panel-link" :to="detailRoute(row)">{{ row.code }}</RouterLink>
            <template v-else>{{ row.code }}</template>
          </template>
          <template #cell-productName="{ row }">
            {{ row.productName }}
            <UiBadge v-if="row.source === 'purchase'" tone="purple">De proveedor</UiBadge>
          </template>
          <template #cell-entryDate="{ row }">{{ formatDate(row.entryDate) }}</template>
          <template #cell-available="{ row }">
            <UiBadge v-if="row.available <= 0" tone="warning">Agotado</UiBadge>
            <strong v-else>{{ formatQuantity(row.available, row.saleUnit) }}</strong>
            <span class="panel-muted"> de {{ formatQuantity(row.quantityIn, row.saleUnit) }}</span>
            <span v-if="row.piecesIn" class="panel-muted"> · {{ row.piecesLeft }} de {{ row.piecesIn }} piezas</span>
          </template>
        </UiTable>
      </UiCard>
    </div>

    <UiToast ref="toast" />
  </UiBasePage>
</template>
