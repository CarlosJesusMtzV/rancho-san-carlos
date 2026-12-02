<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { RouterLink, useRoute } from 'vue-router'

import { canVisit } from '../../../app/access'
import { getApiErrorMessage } from '../../../shared/api/errors'
import { session } from '../../../shared/auth/session'
import { UiAlert, UiBadge, UiBasePage, UiCard, UiChart, UiChip, UiLoadError, UiMetric } from '../../../shared/components'
import { formatDate, formatMoney } from '../../../shared/utils/format'
import { getCharts, getDashboard } from '../api/dashboardApi'
import type { ChartGroup, DashboardCharts, DashboardSummary } from '../types/dashboard'

const route = useRoute()
const summary = ref<DashboardSummary | null>(null)
const charts = ref<DashboardCharts | null>(null)
const group = ref<ChartGroup>('week')
const error = ref('')
const chartsError = ref('')
const loadingCharts = ref(false)

const groupLabels: Record<ChartGroup, string> = { day: 'Por día (30 días)', week: 'Por semana (12 semanas)', month: 'Por mes (12 meses)' }
const periodWord = computed(() => ({ day: 'día', week: 'semana', month: 'mes' })[group.value])

async function loadSummary(): Promise<void> {
  error.value = ''
  try {
    summary.value = await getDashboard()
  } catch (cause) {
    error.value = getApiErrorMessage(cause)
  }
}

async function loadCharts(): Promise<void> {
  chartsError.value = ''
  loadingCharts.value = true
  try {
    charts.value = await getCharts(group.value)
  } catch (cause) {
    chartsError.value = getApiErrorMessage(cause)
  } finally {
    loadingCharts.value = false
  }
}

onMounted(() => Promise.all([loadSummary(), loadCharts()]))
watch(group, loadCharts)

const number = (value: number, digits = 1) => value.toLocaleString('es-MX', { maximumFractionDigits: digits })
const roleNames = computed(() => session.value?.roles.map((role) => role.name).join(', ') ?? '')

const cheeseLine = (sku: string) => summary.value?.cheese?.products.find((product) => product.sku === sku)
const cheeseText = computed(() => {
  const can = cheeseLine('QSO-CAN')
  const pan = cheeseLine('QSO-PAN')
  const asa = cheeseLine('QSO-ASA')
  return {
    can: can ? `${number(can.available, 2)} kg` : '—',
    rest: `${can?.piecesLeft && can.available >= 2 ? `${can.piecesLeft} ${can.piecesLeft === 1 ? 'pieza' : 'piezas'} de canasta · ` : ''}panela ${pan ? number(pan.available, 0) : 0} pzas · asadero ${asa ? number(asa.available, 0) : 0} pzas`,
  }
})

// Series de tiendas para la gráfica: hasta 4, las demás juntas en «Otras».
const storeSeries = computed(() => {
  const stores = charts.value?.stores ?? []
  const top = stores.slice(0, 3).map((store) => ({ key: `c${store.customerId}`, label: store.name, values: store.kgByPeriod }))
  const rest = stores.slice(3)
  if (rest.length === 1 && rest[0]) top.push({ key: `c${rest[0].customerId}`, label: rest[0].name, values: rest[0].kgByPeriod })
  else if (rest.length > 1)
    top.push({
      key: 'otras',
      label: `Otras ${rest.length} tiendas`,
      values: (charts.value?.labels ?? []).map((_, i) => rest.reduce((sum, store) => sum + (store.kgByPeriod[i] ?? 0), 0)),
    })
  return top
})

const quickLinks = [
  { label: 'Registrar ordeña', to: '/panel/ordena' },
  { label: 'Registrar tanda', to: '/panel/queseria/tandas/nueva' },
  { label: 'Nueva venta', to: '/panel/ventas/nueva' },
  { label: 'Pedidos de la página', to: '/panel/ventas/pedidos-web' },
  { label: 'Registrar parto', to: '/panel/reproduccion/partos/nuevo' },
  { label: 'Sanidad', to: '/panel/sanidad' },
].filter((link) => canVisit(link.to))
</script>

<template>
  <UiBasePage fluid title="Panel" :description="session ? `${session.fullName} · ${roleNames}` : 'Rancho San Carlos y La Cremería San Carlos'">
    <div class="stack">
      <UiAlert v-if="route.query['sin-permiso']" tone="warning" title="Tu rol no incluye esa sección">
        Estos son los datos y módulos que puedes usar. Si necesitas otro, pídeselo al dueño.
      </UiAlert>

      <nav v-if="quickLinks.length" class="dash-quick" aria-label="Accesos rápidos">
        <RouterLink v-for="link in quickLinks" :key="link.to" class="btn secondary" :to="link.to">{{ link.label }}</RouterLink>
      </nav>

      <UiLoadError v-if="error" :message="error" @retry="loadSummary" />
      <p v-else-if="!summary" aria-busy="true">Cargando…</p>

      <template v-else>
        <div class="panel-metrics dash-metrics">
          <UiCard v-if="summary.herd" metric>
            <UiMetric label="Animales" :value="summary.herd.cattleTotal + summary.herd.goatsTotal" :description="`${summary.herd.cattleTotal} vacunos · ${summary.herd.goatsTotal} caprinos`" />
          </UiCard>
          <UiCard v-if="summary.herd" metric>
            <UiMetric
              label="Machos para venta"
              :value="summary.herd.calvesForSale + summary.herd.kidsForSale"
              :description="`${summary.herd.calvesForSale} becerros (${summary.herd.calvesReady} listos) · ${summary.herd.kidsForSale} cabritos (${summary.herd.kidsReady} listos)`"
            />
          </UiCard>
          <UiCard v-if="summary.cheese" metric>
            <UiMetric label="Cremería · canasta" :value="cheeseText.can" :description="cheeseText.rest" />
          </UiCard>
          <UiCard v-if="summary.sales" metric>
            <UiMetric
              label="Ventas pendientes"
              :value="summary.sales.pendingOrders + summary.sales.webPending"
              :description="`${summary.sales.pendingOrders} encargos (${summary.sales.dueSoon} en 2 días) · ${summary.sales.webPending} de la página por confirmar`"
            />
          </UiCard>
          <UiCard v-if="summary.health" metric>
            <UiMetric label="Retiros activos" :value="summary.health.animals.length" :description="`${summary.health.milkWithdrawals} de leche · ${summary.health.meatWithdrawals} de carne`" />
          </UiCard>
          <UiCard v-if="summary.milking" metric>
            <UiMetric
              label="Última ordeña"
              :value="`${number(summary.milking.lastDayLiters)} L`"
              :description="summary.milking.lastDay ? `${formatDate(summary.milking.lastDay)} · ${summary.milking.lastDayGoats} chivas · ${number(summary.milking.purchasedLastDay, 0)} L comprados` : 'Sin ordeñas en 7 días'"
            />
          </UiCard>
          <UiCard v-if="summary.sales?.monthTotal != null" metric>
            <UiMetric label="Vendido en el mes" :value="formatMoney(summary.sales.monthTotal)" description="Entregado y cobrado" />
          </UiCard>
        </div>

        <div v-if="summary.herd || summary.health" class="dash-two">
          <UiCard v-if="summary.herd" title="Hato" description="Animales activos por etapa.">
            <div class="dash-herd">
              <div>
                <h3>Vacunos <span>{{ summary.herd.cattleTotal }}</span></h3>
                <ul><li v-for="row in summary.herd.cattle" :key="row.label"><span>{{ row.label }}</span><strong>{{ row.count }}</strong></li></ul>
              </div>
              <div>
                <h3>Caprinos <span>{{ summary.herd.goatsTotal }}</span></h3>
                <ul><li v-for="row in summary.herd.goats" :key="row.label"><span>{{ row.label }}</span><strong>{{ row.count }}</strong></li></ul>
              </div>
            </div>
          </UiCard>
          <UiCard v-if="summary.health" title="Retiros activos" description="Su leche no va a quesería y no se sacrifican antes de la fecha.">
            <p v-if="summary.health.animals.length === 0" class="panel-muted">Ningún animal con retiro.</p>
            <ul v-else class="dash-withdrawals">
              <li v-for="animal in summary.health.animals" :key="animal.animalId">
                <RouterLink class="panel-link" :to="{ name: 'herd-animal', params: { id: animal.animalId } }">{{ animal.visualTag }}</RouterLink>
                <span class="panel-muted">{{ animal.species }}</span>
                <span>
                  <UiBadge v-if="animal.milkAllowedFrom" tone="warning">leche desde {{ formatDate(animal.milkAllowedFrom) }}</UiBadge>
                  <UiBadge v-if="animal.meatAllowedFrom" tone="danger">carne desde {{ formatDate(animal.meatAllowedFrom) }}</UiBadge>
                </span>
              </li>
            </ul>
          </UiCard>
        </div>
      </template>

      <section v-if="summary && (summary.herd || summary.cheese || summary.milking)" class="stack" aria-labelledby="dash-charts">
        <div class="dash-charts-head">
          <h2 id="dash-charts">Gráficas</h2>
          <div class="panel-chips" role="group" aria-label="Agrupar">
            <UiChip v-for="(label, key) in groupLabels" :key="key" :pressed="group === key" @click="group = key">{{ label }}</UiChip>
          </div>
        </div>
        <UiLoadError v-if="chartsError" :message="chartsError" @retry="loadCharts" />
        <p v-else-if="!charts" aria-busy="true">Cargando gráficas…</p>
        <div v-else class="dash-grid" :aria-busy="loadingCharts">
          <UiCard v-if="charts.births"><UiChart title="Partos: crías nacidas" :labels="charts.labels" :series="charts.births" unit="crías" :decimals="0" /></UiCard>
          <UiCard v-if="charts.milking"><UiChart title="Ordeña propia" kind="line" :labels="charts.labels" :series="charts.milking" unit="L" /></UiCard>
          <UiCard v-if="charts.milkPurchases">
            <UiChart :title="`Leche comprada por productor, por ${periodWord}`" kind="line" :labels="charts.labels" :series="charts.milkPurchases.slice(0, 4)" unit="L" :decimals="0" />
          </UiCard>
          <UiCard v-if="charts.batches"><UiChart title="Tandas: queso producido" :labels="charts.labels" :series="charts.batches" unit="kg" /></UiCard>
          <UiCard v-if="charts.cheeseSold"><UiChart :title="`Consumo de queso por ${periodWord} (vendido)`" :labels="charts.labels" :series="charts.cheeseSold" unit="kg" /></UiCard>
          <UiCard v-if="charts.asadero"><UiChart title="Asadero: comprado contra vendido" :labels="charts.labels" :series="charts.asadero" unit="pzas" :decimals="0" /></UiCard>
          <UiCard
            v-if="charts.stores"
            class="dash-wide"
            title="Consumo de canasta por tienda"
            :description="`Piezas pesadas y kilos entregados del ${charts.labels[0]} al ${charts.labels[charts.labels.length - 1]}.`"
          >
            <p v-if="charts.stores.length === 0" class="panel-muted">Sin entregas a tiendas en el periodo.</p>
            <template v-else>
              <div class="table-scroll">
                <table class="dash-table">
                  <thead>
                    <tr>
                      <th scope="col">Tienda</th><th scope="col">Entregas</th><th scope="col">Piezas</th><th scope="col">Kilos</th>
                      <th scope="col">kg por pieza</th><th scope="col">kg por entrega</th>
                    </tr>
                  </thead>
                  <tbody>
                    <tr v-for="store in charts.stores" :key="store.customerId">
                      <th scope="row">{{ store.name }}</th>
                      <td>{{ store.deliveries }}</td>
                      <td>{{ store.pieces }}</td>
                      <td>{{ number(store.kg, 1) }}</td>
                      <td>{{ store.avgKgPerPiece !== null ? number(store.avgKgPerPiece, 2) : '—' }}</td>
                      <td>{{ number(store.kg / Math.max(1, store.deliveries), 1) }}</td>
                    </tr>
                  </tbody>
                </table>
              </div>
              <UiChart :title="`Kilos de canasta por tienda, por ${periodWord}`" :labels="charts.labels" :series="storeSeries" unit="kg" />
            </template>
          </UiCard>
        </div>
      </section>
    </div>
  </UiBasePage>
</template>

<style scoped>
.dash-quick { display: flex; flex-wrap: wrap; gap: 8px; }
.dash-metrics { grid-template-columns: repeat(auto-fill, minmax(min(100%, 220px), 1fr)); }
.dash-two { display: grid; gap: 16px; grid-template-columns: repeat(auto-fit, minmax(min(100%, 420px), 1fr)); }
.dash-herd { display: grid; gap: 16px; grid-template-columns: repeat(auto-fit, minmax(160px, 1fr)); }
.dash-herd h3 { display: flex; justify-content: space-between; font-size: 16px; margin: 0 0 8px; }
.dash-herd h3 span { color: var(--color-text-secondary); font-variant-numeric: tabular-nums; }
.dash-herd ul, .dash-withdrawals { list-style: none; margin: 0; padding: 0; }
.dash-herd li { display: flex; justify-content: space-between; padding: 6px 0; border-top: 1px solid var(--color-border-light); font-variant-numeric: tabular-nums; }
.dash-withdrawals li { display: flex; flex-wrap: wrap; align-items: center; gap: 4px 12px; padding: 8px 0; border-top: 1px solid var(--color-border-light); }
.dash-withdrawals li:first-child, .dash-herd li:first-child { border-top: 0; }
.dash-withdrawals li > span:last-child { display: inline-flex; flex-wrap: wrap; gap: 6px; margin-left: auto; }
.dash-charts-head { display: flex; flex-wrap: wrap; justify-content: space-between; align-items: center; gap: 8px 16px; }
.dash-charts-head h2 { margin: 0; }
.dash-grid { display: grid; gap: 16px; grid-template-columns: repeat(auto-fill, minmax(min(100%, 460px), 1fr)); }
.dash-grid[aria-busy='true'] { opacity: .6; }
.dash-wide { grid-column: 1 / -1; }
.dash-table { width: 100%; border-collapse: collapse; margin-bottom: 16px; font-size: 14px; }
.dash-table th, .dash-table td { padding: 8px; text-align: right; border-bottom: 1px solid var(--color-border-light); font-variant-numeric: tabular-nums; white-space: nowrap; }
.dash-table th[scope='row'], .dash-table thead th:first-child { text-align: left; }
.table-scroll { overflow-x: auto; }
</style>
