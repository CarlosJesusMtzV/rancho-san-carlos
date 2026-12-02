<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { RouterLink, useRoute } from 'vue-router'

import { getApiErrorMessage } from '../../../shared/api/errors'
import { can } from '../../../shared/auth/session'
import { UiAlert, UiBasePage, UiButton, UiCard, UiChart, UiChip, UiCollapse, UiLoadError, UiMetric, UiTable } from '../../../shared/components'
import { formatDate, formatMoney, todayIso } from '../../../shared/utils/format'
import { listMilkPurchases } from '../api/cheeseApi'
import type { MilkPurchase } from '../types/cheese'

const route = useRoute()
const all = ref<MilkPurchase[] | null>(null)
const error = ref('')
const saved = computed(() => (typeof route.query.guardado === 'string' ? route.query.guardado : ''))

// Periodo: esta semana (lunes a hoy), último mes (30 días) o último año (12 meses); se compara con el periodo anterior igual.
type Period = 'week' | 'month' | 'year'
const period = ref<Period>('week')
const periodLabels: Record<Period, string> = { week: 'Esta semana', month: 'Último mes', year: 'Último año' }
const previousLabels: Record<Period, string> = { week: 'la semana pasada', month: 'el mes anterior', year: 'el año anterior' }

const iso = (date: Date) => `${date.getFullYear()}-${String(date.getMonth() + 1).padStart(2, '0')}-${String(date.getDate()).padStart(2, '0')}`
const addDays = (date: Date, days: number) => new Date(date.getFullYear(), date.getMonth(), date.getDate() + days)
const today = new Date(`${todayIso()}T12:00:00`)
const range = computed(() => {
  if (period.value === 'week') {
    const monday = addDays(today, -((today.getDay() + 6) % 7))
    const days = Math.round((today.getTime() - monday.getTime()) / 86400000)
    return { start: monday, previousStart: addDays(monday, -7), previousEnd: addDays(monday, -7 + days) }
  }
  if (period.value === 'month') {
    const start = addDays(today, -29)
    return { start, previousStart: addDays(start, -30), previousEnd: addDays(start, -1) }
  }
  const start = new Date(today.getFullYear(), today.getMonth() - 11, 1)
  return { start, previousStart: new Date(start.getFullYear() - 1, start.getMonth(), 1), previousEnd: addDays(start, -1) }
})

const startIso = computed(() => iso(range.value.start))
const purchases = computed(() => (all.value ?? []).filter((item) => item.purchaseDate >= startIso.value))
const previous = computed(() =>
  (all.value ?? []).filter((item) => item.purchaseDate >= iso(range.value.previousStart) && item.purchaseDate <= iso(range.value.previousEnd)),
)

const litersFormat = new Intl.NumberFormat('es-MX', { maximumFractionDigits: 0 })
const sumLiters = (list: MilkPurchase[]) => list.reduce((sum, item) => sum + item.liters, 0)
const totals = computed(() => ({ liters: sumLiters(purchases.value), money: purchases.value.reduce((sum, item) => sum + item.total, 0) }))
const days = computed(() => new Set(purchases.value.map((item) => item.purchaseDate)).size)
const changeText = computed(() => {
  const before = sumLiters(previous.value)
  if (!before) return `Sin compras en ${previousLabels[period.value]}`
  const change = ((totals.value.liters - before) / before) * 100
  return `${change >= 0 ? '+' : ''}${change.toFixed(0)} % contra ${previousLabels[period.value]} (${litersFormat.format(before)} L al mismo día)`
})

// Gráfica: por día (semana y mes) o por mes (año), una serie por productor (hasta 4; con más, 3 y «Otros»).
const monthNames = ['Ene', 'Feb', 'Mar', 'Abr', 'May', 'Jun', 'Jul', 'Ago', 'Sep', 'Oct', 'Nov', 'Dic']
const dayNames = ['Dom', 'Lun', 'Mar', 'Mié', 'Jue', 'Vie', 'Sáb']
const buckets = computed(() => {
  if (period.value === 'year') {
    return Array.from({ length: 12 }, (_, i) => {
      const day = new Date(range.value.start.getFullYear(), range.value.start.getMonth() + i, 1)
      return { key: iso(day).slice(0, 7), label: `${monthNames[day.getMonth()]} ${String(day.getFullYear()).slice(2)}` }
    })
  }
  const count = Math.round((today.getTime() - range.value.start.getTime()) / 86400000) + 1
  return Array.from({ length: count }, (_, i) => {
    const day = addDays(range.value.start, i)
    return { key: iso(day), label: period.value === 'week' ? `${dayNames[day.getDay()]} ${day.getDate()}` : `${day.getDate()}/${day.getMonth() + 1}` }
  })
})
const bucketOf = (date: string) => (period.value === 'year' ? date.slice(0, 7) : date)
const producers = computed(() => {
  const byName = new Map<string, number>()
  for (const item of purchases.value) byName.set(item.supplierName, (byName.get(item.supplierName) ?? 0) + item.liters)
  return [...byName.entries()].sort((a, b) => b[1] - a[1])
})
const series = computed(() => {
  const names = producers.value.map(([name]) => name)
  const shown = names.length > 4 ? names.slice(0, 3) : names
  const values = (match: (item: MilkPurchase) => boolean) =>
    buckets.value.map((bucket) => purchases.value.filter((item) => match(item) && bucketOf(item.purchaseDate) === bucket.key).reduce((sum, item) => sum + item.liters, 0))
  const list = shown.map((name) => ({ key: name, label: name, values: values((item) => item.supplierName === name) }))
  if (names.length > 4) list.push({ key: 'otros', label: 'Otros', values: values((item) => !shown.includes(item.supplierName)) })
  return list
})
const producerSummary = computed(() =>
  producers.value.length
    ? producers.value.map(([name, liters]) => `${name.replace('Productor ', '')} ${litersFormat.format(liters)} L`).join(' · ')
    : 'Sin compras en el periodo',
)

const columns = [
  { key: 'code' as const, label: 'Compra' },
  { key: 'purchaseDate' as const, label: 'Fecha' },
  { key: 'supplierName' as const, label: 'Productor' },
  { key: 'liters' as const, label: 'Litros' },
  { key: 'usedLiters' as const, label: 'Usados en tandas' },
  ...(can('cheese.purchases') ? [{ key: 'pricePerLiter' as const, label: 'Precio por litro' }, { key: 'total' as const, label: 'Total' }] : []),
]

// Tabla de 15 en 15.
const PAGE = 15
const page = ref(1)
const pages = computed(() => Math.max(1, Math.ceil(purchases.value.length / PAGE)))
const paged = computed(() => purchases.value.slice((page.value - 1) * PAGE, page.value * PAGE))

async function load(): Promise<void> {
  error.value = ''
  try {
    // Se trae también el periodo anterior para comparar.
    all.value = await listMilkPurchases({ from: iso(range.value.previousStart), to: iso(today) })
  } catch (cause) {
    error.value = getApiErrorMessage(cause)
  }
}

watch(period, () => {
  page.value = 1
  void load()
})
onMounted(load)
</script>

<template>
  <UiBasePage fluid title="Compras de leche" description="Leche de cabra comprada a otros productores.">
    <template #actions>
      <div class="panel-toolbar">
        <RouterLink v-if="can('cheese.purchases')" class="btn" :to="{ name: 'cheese-milk-purchase-new' }">Comprar leche</RouterLink>
      </div>
    </template>

    <div class="stack">
      <UiAlert v-if="saved" tone="success" title="Listo">{{ saved }}</UiAlert>
      <div class="panel-chips" role="group" aria-label="Periodo">
        <UiChip v-for="(label, key) in periodLabels" :key="key" :pressed="period === key" @click="period = key">{{ label }}</UiChip>
      </div>

      <UiLoadError v-if="error" :message="error" @retry="load" />
      <p v-else-if="!all" aria-busy="true">Cargando…</p>
      <template v-else>
        <div class="panel-metrics">
          <UiCard metric><UiMetric label="Litros comprados" :value="`${litersFormat.format(totals.liters)} L`" :description="changeText" /></UiCard>
          <UiCard metric>
            <UiMetric
              label="Promedio por día"
              :value="`${litersFormat.format(days ? totals.liters / days : 0)} L`"
              :description="`${purchases.length} compras en ${days} ${days === 1 ? 'día' : 'días'}`"
            />
          </UiCard>
          <UiCard v-if="can('cheese.purchases')" metric>
            <UiMetric label="Pagado" :value="formatMoney(totals.money)" :description="totals.liters ? `${formatMoney(totals.money / totals.liters)} por litro en promedio` : undefined" />
          </UiCard>
        </div>

        <UiCollapse title="Comparar productores" :summary="producerSummary" storage-key="leche-grafica" tone="cheese">
          <UiChart
            :title="`Litros comprados por productor · ${periodLabels[period].toLowerCase()}`"
            hide-title
            :kind="period === 'month' ? 'line' : 'bar'"
            :labels="buckets.map((bucket) => bucket.label)"
            :series="series"
            unit="L"
            :decimals="0"
            :period-word="period === 'year' ? 'mes' : 'día'"
            :partial-last="period === 'year'"
          />
        </UiCollapse>

        <UiCard title="Compras" :description="`${periodLabels[period]}: desde el ${formatDate(startIso)}`">
          <p v-if="purchases.length === 0" class="panel-muted">Sin compras de leche en este periodo.</p>
          <template v-else>
            <UiTable label="Compras de leche" :columns="columns" :rows="paged">
              <template #cell-code="{ row }"><RouterLink class="panel-link" :to="{ name: 'cheese-milk-purchase', params: { id: row.id } }">{{ row.code }}</RouterLink></template>
              <template #cell-purchaseDate="{ row }">{{ formatDate(row.purchaseDate) }}</template>
              <template #cell-liters="{ row }">{{ litersFormat.format(row.liters) }} L</template>
              <template #cell-usedLiters="{ row }">{{ litersFormat.format(row.usedLiters) }} L</template>
              <template #cell-pricePerLiter="{ row }">{{ formatMoney(row.pricePerLiter) }}</template>
              <template #cell-total="{ row }">{{ formatMoney(row.total) }}</template>
            </UiTable>
            <nav v-if="pages > 1" class="panel-pager" aria-label="Páginas de compras">
              <UiButton variant="secondary" :disabled="page <= 1" @click="page--">Anterior</UiButton>
              <span>Página {{ page }} de {{ pages }}</span>
              <UiButton variant="secondary" :disabled="page >= pages" @click="page++">Siguiente</UiButton>
            </nav>
          </template>
        </UiCard>
      </template>
    </div>
  </UiBasePage>
</template>
