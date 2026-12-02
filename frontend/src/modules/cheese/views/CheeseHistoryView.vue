<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { RouterLink } from 'vue-router'

import { getApiErrorMessage } from '../../../shared/api/errors'
import { can } from '../../../shared/auth/session'
import { UiBasePage, UiCard, UiLoadError, UiTable } from '../../../shared/components'
import { formatDate, formatMoney } from '../../../shared/utils/format'
import { listBatches, listPurchases } from '../api/cheeseApi'
import { formatQuantity } from '../data/labels'
import type { CheeseBatch, CheesePurchase } from '../types/cheese'

const batches = ref<CheeseBatch[] | null>(null)
const purchases = ref<CheesePurchase[] | null>(null)
const error = ref('')

const batchColumns = [
  { key: 'code' as const, label: 'Tanda' },
  { key: 'madeOn' as const, label: 'Elaboración' },
  { key: 'milk' as const, label: 'Leche' },
  { key: 'litersUsed' as const, label: 'Litros' },
  { key: 'outputs' as const, label: 'Salió' },
]
const purchaseColumns = [
  { key: 'code' as const, label: 'Compra' },
  { key: 'purchaseDate' as const, label: 'Fecha' },
  { key: 'supplierName' as const, label: 'Proveedor' },
  { key: 'quantity' as const, label: 'Piezas' },
  { key: 'unitCost' as const, label: 'Costo' },
  { key: 'total' as const, label: 'Total' },
]
async function load(): Promise<void> {
  error.value = ''
  try {
    // Las compras llevan costos: solo las ve quien administra la quesería.
    ;[batches.value, purchases.value] = await Promise.all([listBatches(), can('cheese.purchases') ? listPurchases() : []])
  } catch (cause) {
    error.value = getApiErrorMessage(cause)
  }
}

onMounted(load)
</script>

<template>
  <UiBasePage fluid title="Historial de quesería" :description="can('cheese.purchases') ? 'Tandas y compras de asadero de los últimos 90 días.' : 'Tandas de los últimos 90 días.'">
    <template #actions>
      <div class="panel-toolbar">
        <RouterLink class="btn secondary" :to="{ name: 'cheese' }">Volver a quesería</RouterLink>
      </div>
    </template>

    <UiLoadError v-if="error" :message="error" @retry="load" />
    <p v-else-if="!batches || !purchases" aria-busy="true">Cargando…</p>

    <div v-else class="stack">
      <UiCard title="Tandas" :description="`${batches.length} registrada${batches.length === 1 ? '' : 's'}`">
        <p v-if="batches.length === 0" class="panel-muted">Sin tandas registradas.</p>
        <UiTable v-else label="Tandas de queso" :columns="batchColumns" :rows="batches">
          <template #cell-code="{ row }"><RouterLink class="panel-link" :to="{ name: 'cheese-batch', params: { id: row.id } }">{{ row.code }}</RouterLink></template>
          <template #cell-madeOn="{ row }">{{ formatDate(row.madeOn) }}</template>
          <template #cell-milk="{ row }">
            <template v-for="(item, index) in row.milk" :key="`${item.source}-${item.sourceId}`">
              <template v-if="index">, </template>
              <RouterLink v-if="item.source === 'own' && can('milking.read')" class="panel-link" :to="{ name: 'milking-day', params: { id: item.sourceId } }">ordeña {{ formatDate(item.date) }}</RouterLink>
              <template v-else-if="item.source === 'own'">ordeña {{ formatDate(item.date) }}</template>
              <template v-else>comprada a {{ item.supplierName }}</template>
            </template>
          </template>
          <template #cell-litersUsed="{ row }">{{ row.litersUsed }} L<span v-if="row.purchasedLiters" class="panel-muted"> ({{ row.purchasedLiters }} comprados)</span></template>
          <template #cell-outputs="{ row }">{{ row.outputs.map((output) => `${formatQuantity(output.quantity, output.saleUnit)} de ${output.productName.toLowerCase()}`).join(', ') }}</template>
        </UiTable>
      </UiCard>

      <UiCard v-if="can('cheese.purchases')" title="Compras de asadero" :description="`${purchases.length} registrada${purchases.length === 1 ? '' : 's'} · ${formatMoney(purchases.reduce((sum, item) => sum + item.total, 0))}`">
        <p v-if="purchases.length === 0" class="panel-muted">Sin compras registradas.</p>
        <UiTable v-else label="Compras de queso de reventa" :columns="purchaseColumns" :rows="purchases">
          <template #cell-code="{ row }"><RouterLink class="panel-link" :to="{ name: 'cheese-purchase', params: { id: row.id } }">{{ row.code }}</RouterLink></template>
          <template #cell-purchaseDate="{ row }">{{ formatDate(row.purchaseDate) }}</template>
          <template #cell-quantity="{ row }">{{ row.quantity }}</template>
          <template #cell-unitCost="{ row }">{{ formatMoney(row.unitCost) }}</template>
          <template #cell-total="{ row }"><strong>{{ formatMoney(row.total) }}</strong></template>
        </UiTable>
      </UiCard>
    </div>
  </UiBasePage>
</template>
