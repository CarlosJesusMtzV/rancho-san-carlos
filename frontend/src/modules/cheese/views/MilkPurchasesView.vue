<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { RouterLink, useRoute } from 'vue-router'

import { getApiErrorMessage } from '../../../shared/api/errors'
import { can } from '../../../shared/auth/session'
import { UiAlert, UiBasePage, UiCard, UiLoadError, UiMetric, UiTable } from '../../../shared/components'
import { formatDate, formatMoney } from '../../../shared/utils/format'
import { listMilkPurchases } from '../api/cheeseApi'
import type { MilkPurchase } from '../types/cheese'

const route = useRoute()
const purchases = ref<MilkPurchase[] | null>(null)
const error = ref('')
const saved = computed(() => (typeof route.query.guardado === 'string' ? route.query.guardado : ''))

const columns = [
  { key: 'code' as const, label: 'Compra' },
  { key: 'purchaseDate' as const, label: 'Fecha' },
  { key: 'supplierName' as const, label: 'Productor' },
  { key: 'liters' as const, label: 'Litros' },
  { key: 'usedLiters' as const, label: 'Usados en tandas' },
  ...(can('cheese.purchases') ? [{ key: 'pricePerLiter' as const, label: 'Precio por litro' }, { key: 'total' as const, label: 'Total' }] : []),
]
const litersFormat = new Intl.NumberFormat('es-MX', { maximumFractionDigits: 2 })
const totals = computed(() => {
  const list = purchases.value ?? []
  return { liters: list.reduce((sum, item) => sum + item.liters, 0), money: list.reduce((sum, item) => sum + item.total, 0) }
})

async function load(): Promise<void> {
  error.value = ''
  try {
    purchases.value = await listMilkPurchases()
  } catch (cause) {
    error.value = getApiErrorMessage(cause)
  }
}

onMounted(load)
</script>

<template>
  <UiBasePage fluid title="Compras de leche" description="Leche de cabra comprada a otros productores en los últimos 90 días.">
    <template #actions>
      <div class="panel-toolbar">
        <RouterLink v-if="can('cheese.purchases')" class="btn" :to="{ name: 'cheese-milk-purchase-new' }">Comprar leche</RouterLink>
      </div>
    </template>

    <UiAlert v-if="saved" tone="success" title="Listo">{{ saved }}</UiAlert>
    <UiLoadError v-if="error" :message="error" @retry="load" />
    <p v-else-if="!purchases" aria-busy="true">Cargando…</p>
    <template v-else>
      <div class="panel-metrics">
        <UiMetric label="Compras" :value="String(purchases.length)" />
        <UiMetric label="Litros comprados" :value="`${litersFormat.format(totals.liters)} L`" />
        <UiMetric v-if="can('cheese.purchases')" label="Pagado" :value="formatMoney(totals.money)" />
      </div>
      <UiCard title="Compras">
        <p v-if="purchases.length === 0" class="panel-muted">Sin compras de leche registradas.</p>
        <UiTable v-else label="Compras de leche" :columns="columns" :rows="purchases">
          <template #cell-code="{ row }"><RouterLink class="panel-link" :to="{ name: 'cheese-milk-purchase', params: { id: row.id } }">{{ row.code }}</RouterLink></template>
          <template #cell-purchaseDate="{ row }">{{ formatDate(row.purchaseDate) }}</template>
          <template #cell-liters="{ row }">{{ litersFormat.format(row.liters) }} L</template>
          <template #cell-usedLiters="{ row }">{{ litersFormat.format(row.usedLiters) }} L</template>
          <template #cell-pricePerLiter="{ row }">{{ formatMoney(row.pricePerLiter) }}</template>
          <template #cell-total="{ row }">{{ formatMoney(row.total) }}</template>
        </UiTable>
      </UiCard>
    </template>
  </UiBasePage>
</template>
