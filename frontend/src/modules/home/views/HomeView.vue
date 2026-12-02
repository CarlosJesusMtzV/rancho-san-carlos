<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { RouterLink, useRoute } from 'vue-router'

import { canVisit } from '../../../app/access'
import { getApiErrorMessage } from '../../../shared/api/errors'
import { session } from '../../../shared/auth/session'
import { UiAlert, UiBadge, UiBasePage, UiChart, UiChip, UiCollapse, UiLoadError } from '../../../shared/components'
import { formatDate, formatMoney } from '../../../shared/utils/format'
import { getCharts, getDashboard } from '../api/dashboardApi'
import type { ChartGroup, ChartSeries, DashboardCharts, DashboardSummary } from '../types/dashboard'

const route = useRoute()
const summary = ref<DashboardSummary | null>(null)
const charts = ref<DashboardCharts | null>(null)
const group = ref<ChartGroup>('week')
const error = ref('')
const chartsError = ref('')
const loadingCharts = ref(false)

const groupLabels: Record<ChartGroup, string> = { day: 'Por día', week: 'Por semana', month: 'Por mes', year: 'Por año' }
const groupRange: Record<ChartGroup, string> = { day: 'últimos 30 días', week: 'últimas 12 semanas', month: 'últimos 12 meses', year: 'últimos 5 años' }
const periodWord = computed(() => ({ day: 'día', week: 'semana', month: 'mes', year: 'año' })[group.value])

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

// «Ver más indicadores»: se recuerda en este navegador.
function readMore(): boolean {
  try {
    return localStorage.getItem('rsc-panel-mas') === '1'
  } catch {
    return false
  }
}
const showMore = ref(readMore())
watch(showMore, (value) => {
  try {
    localStorage.setItem('rsc-panel-mas', value ? '1' : '0')
  } catch {
    // Sin almacenamiento disponible.
  }
})

const number = (value: number, digits = 1) => value.toLocaleString('es-MX', { maximumFractionDigits: digits })
const roleNames = computed(() => session.value?.roles.map((role) => role.name).join(', ') ?? '')
const cheese = (sku: string) => summary.value?.cheese?.products.find((product) => product.sku === sku)
const sum = (series: ChartSeries[] | null | undefined) => (series ?? []).reduce((total, serie) => total + serie.values.reduce((a, b) => a + b, 0), 0)

interface Kpi {
  key: string
  label: string
  value: string
  details: string[]
  tone: 'cattle' | 'goat' | 'cheese' | 'sales' | 'health'
  to?: string
  link?: string
}

const kpis = computed<Kpi[]>(() => {
  const data = summary.value
  if (!data) return []
  const list: Kpi[] = []
  if (data.herd) {
    list.push({
      key: 'animals', label: 'Animales', value: number(data.herd.cattleTotal + data.herd.goatsTotal, 0), tone: 'cattle',
      details: [`${data.herd.cattleTotal} vacunos`, `${data.herd.goatsTotal} caprinos`], to: '/panel/hato', link: 'Ver el hato',
    })
    list.push({
      key: 'sale', label: 'Machos para venta', value: number(data.herd.calvesForSale + data.herd.kidsForSale, 0), tone: 'goat',
      details: [`${data.herd.calvesForSale} becerros · ${data.herd.calvesReady} listos`, `${data.herd.kidsForSale} cabritos · ${data.herd.kidsReady} listos`],
      to: '/panel/hato/cabritos', link: 'Ver cabritos',
    })
  }
  if (data.cheese) {
    const can = cheese('QSO-CAN')
    list.push({
      key: 'cheese', label: 'Cremería', value: `${number(can?.available ?? 0, 1)} kg`, tone: 'cheese',
      details: [
        `Canasta${can?.piecesLeft && can.available >= 2 ? ` · ${can.piecesLeft} ${can.piecesLeft === 1 ? 'pieza' : 'piezas'}` : ''}`,
        `Panela ${number(cheese('QSO-PAN')?.available ?? 0, 0)} · asadero ${number(cheese('QSO-ASA')?.available ?? 0, 0)} piezas`,
      ],
      to: '/panel/queseria', link: 'Ver existencias',
    })
  }
  if (data.sales) {
    list.push({
      key: 'pending', label: 'Ventas pendientes', value: number(data.sales.pendingOrders + data.sales.webPending, 0), tone: 'sales',
      details: [`${data.sales.pendingOrders} encargos · ${data.sales.dueSoon} en 2 días`, `${data.sales.webPending} de la página por confirmar`],
      to: data.sales.webPending ? '/panel/ventas/pedidos-web' : '/panel/ventas', link: data.sales.webPending ? 'Confirmar pedidos' : 'Ver ventas',
    })
  }
  if (data.health) {
    list.push({
      key: 'withdrawals', label: 'Retiros activos', value: number(data.health.animals.length, 0), tone: 'health',
      details: [`${data.health.milkWithdrawals} de leche`, `${data.health.meatWithdrawals} de carne`], to: '/panel/sanidad', link: 'Ver sanidad',
    })
  }
  if (data.milking) {
    list.push({
      key: 'milking', label: 'Última ordeña', value: `${number(data.milking.lastDayLiters)} L`, tone: 'goat',
      details: data.milking.lastDay
        ? [`${formatDate(data.milking.lastDay)} · ${data.milking.lastDayGoats} chivas`, `${number(data.milking.purchasedLastDay, 0)} L comprados · prom. ${number(data.milking.weekAverage)} L/día`]
        : ['Sin ordeñas en 7 días'],
      to: '/panel/ordena', link: 'Registrar ordeña',
    })
  }
  if (data.sales?.monthTotal != null) {
    list.push({ key: 'month', label: 'Vendido en el mes', value: formatMoney(data.sales.monthTotal), tone: 'sales', details: ['Entregado y cobrado'] })
  }
  return list.map((kpi) => (kpi.to && !canVisit(kpi.to) ? { ...kpi, to: undefined } : kpi))
})
const mainKpis = computed(() => kpis.value.slice(0, 3))
const extraKpis = computed(() => kpis.value.slice(3))

// Tiendas: hasta 3 con nombre y las demás juntas.
const storeSeries = computed(() => {
  const stores = charts.value?.stores ?? []
  const top = stores.slice(0, 3).map((store) => ({ key: `c${store.customerId}`, label: store.name, values: store.kgByPeriod }))
  const rest = stores.slice(3)
  if (rest.length === 1 && rest[0]) top.push({ key: `c${rest[0].customerId}`, label: rest[0].name, values: rest[0].kgByPeriod })
  else if (rest.length > 1)
    top.push({
      key: 'otras',
      label: `Otras ${rest.length} tiendas`,
      values: (charts.value?.labels ?? []).map((_, i) => rest.reduce((total, store) => total + (store.kgByPeriod[i] ?? 0), 0)),
    })
  return top
})

const herdSummary = computed(() => {
  const herd = summary.value?.herd
  const health = summary.value?.health
  return [herd ? `${herd.cattleTotal} vacunos · ${herd.goatsTotal} caprinos` : '', health ? `${health.animals.length} con retiro` : ''].filter(Boolean).join(' · ')
})
const livestockSummary = computed(() =>
  [charts.value?.births ? `${number(sum(charts.value.births), 0)} crías` : '', charts.value?.milking ? `${number(sum(charts.value.milking), 0)} L ordeñados` : '']
    .filter(Boolean)
    .join(' · '),
)
const cheeseSummary = computed(() =>
  [
    charts.value?.milkPurchases ? `${number(sum(charts.value.milkPurchases), 0)} L comprados` : '',
    charts.value?.batches ? `${number(sum(charts.value.batches), 0)} kg producidos` : '',
    charts.value?.cheeseSold ? `${number(sum(charts.value.cheeseSold), 0)} kg vendidos` : '',
  ]
    .filter(Boolean)
    .join(' · '),
)
const storesSummary = computed(() => {
  const stores = charts.value?.stores ?? []
  return stores.length ? `${stores.length} tiendas · ${number(stores.reduce((total, store) => total + store.kg, 0), 0)} kg de canasta` : 'Sin entregas'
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
        <RouterLink v-for="link in quickLinks" :key="link.to" class="dash-quick-link" :to="link.to">{{ link.label }}</RouterLink>
      </nav>

      <UiLoadError v-if="error" :message="error" @retry="loadSummary" />
      <p v-else-if="!summary" aria-busy="true">Cargando…</p>

      <template v-else>
        <!-- Indicadores: tres a la vista y el resto en «Ver más» -->
        <section v-if="kpis.length" aria-labelledby="dash-kpis" class="dash-kpis-wrap">
          <h2 id="dash-kpis" class="visually-hidden">Indicadores</h2>
          <div class="dash-kpis">
            <article v-for="kpi in mainKpis" :key="kpi.key" class="dash-kpi" :class="`dash-kpi--${kpi.tone}`">
              <p class="dash-kpi-label">{{ kpi.label }}</p>
              <p class="dash-kpi-value">{{ kpi.value }}</p>
              <ul class="dash-kpi-details"><li v-for="detail in kpi.details" :key="detail">{{ detail }}</li></ul>
              <RouterLink v-if="kpi.to" class="dash-kpi-link" :to="kpi.to">{{ kpi.link }} →</RouterLink>
            </article>
          </div>
          <div v-if="showMore && extraKpis.length" id="dash-more" class="dash-kpis dash-kpis--more">
            <article v-for="kpi in extraKpis" :key="kpi.key" class="dash-kpi dash-kpi--small" :class="`dash-kpi--${kpi.tone}`">
              <p class="dash-kpi-label">{{ kpi.label }}</p>
              <p class="dash-kpi-value">{{ kpi.value }}</p>
              <ul class="dash-kpi-details"><li v-for="detail in kpi.details" :key="detail">{{ detail }}</li></ul>
              <RouterLink v-if="kpi.to" class="dash-kpi-link" :to="kpi.to">{{ kpi.link }} →</RouterLink>
            </article>
          </div>
          <button v-if="extraKpis.length" type="button" class="dash-more" :aria-expanded="showMore" aria-controls="dash-more" @click="showMore = !showMore">
            {{ showMore ? 'Ver menos' : `Ver más indicadores (${extraKpis.length})` }}
          </button>
        </section>

        <!-- Hato y retiros -->
        <UiCollapse v-if="summary.herd || summary.health" title="Hato y retiros" :summary="herdSummary" :default-open="false" storage-key="panel-hato" tone="cattle">
          <div class="dash-two">
            <div v-if="summary.herd" class="dash-herd">
              <div>
                <h3>Vacunos <span>{{ summary.herd.cattleTotal }}</span></h3>
                <ul>
                  <li v-for="row in summary.herd.cattle" :key="row.label">
                    <span>{{ row.label }}</span>
                    <span class="dash-bar"><i :style="{ width: `${(row.count / Math.max(1, summary.herd.cattleTotal)) * 100}%` }" /></span>
                    <strong>{{ row.count }}</strong>
                  </li>
                </ul>
              </div>
              <div>
                <h3>Caprinos <span>{{ summary.herd.goatsTotal }}</span></h3>
                <ul>
                  <li v-for="row in summary.herd.goats" :key="row.label">
                    <span>{{ row.label }}</span>
                    <span class="dash-bar dash-bar--goat"><i :style="{ width: `${(row.count / Math.max(1, summary.herd.goatsTotal)) * 100}%` }" /></span>
                    <strong>{{ row.count }}</strong>
                  </li>
                </ul>
              </div>
            </div>
            <div v-if="summary.health">
              <h3 class="dash-sub">Retiros activos</h3>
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
            </div>
          </div>
        </UiCollapse>
      </template>

      <!-- Gráficas -->
      <section v-if="summary && (summary.herd || summary.cheese || summary.milking)" class="stack" aria-labelledby="dash-charts">
        <div class="dash-charts-head">
          <div>
            <h2 id="dash-charts">Gráficas</h2>
            <p class="panel-muted">{{ groupRange[group] }} · pasa el cursor o toca una barra para ver el detalle</p>
          </div>
          <div class="dash-segment" role="group" aria-label="Agrupar">
            <UiChip v-for="(label, key) in groupLabels" :key="key" :pressed="group === key" @click="group = key">{{ label }}</UiChip>
          </div>
        </div>
        <UiLoadError v-if="chartsError" :message="chartsError" @retry="loadCharts" />
        <p v-else-if="!charts" aria-busy="true">Cargando gráficas…</p>
        <div v-else class="stack" :aria-busy="loadingCharts" :class="{ 'is-loading': loadingCharts }">
          <UiCollapse v-if="charts.births || charts.milking" title="Ganado y ordeña" :summary="livestockSummary" storage-key="panel-g-ganado" tone="goat">
            <div class="dash-grid">
              <article v-if="charts.births" class="dash-chart">
                <h3>Partos: crías nacidas</h3>
                <UiChart title="Partos: crías nacidas" hide-title :labels="charts.labels" :series="charts.births" unit="crías" unit-singular="cría" :decimals="0" :period-word="periodWord" :partial-last="group !== 'day'" />
              </article>
              <article v-if="charts.milking" class="dash-chart">
                <h3>Ordeña propia</h3>
                <UiChart title="Ordeña propia" hide-title kind="line" :labels="charts.labels" :series="charts.milking" unit="L" :period-word="periodWord" :partial-last="group !== 'day'" />
              </article>
            </div>
          </UiCollapse>

          <UiCollapse v-if="charts.milkPurchases || charts.batches" title="Leche y quesería" :summary="cheeseSummary" :default-open="false" storage-key="panel-g-queseria" tone="cheese">
            <div class="dash-grid">
              <article v-if="charts.milkPurchases" class="dash-chart">
                <h3>Leche comprada por productor</h3>
                <UiChart title="Leche comprada por productor" hide-title kind="line" :labels="charts.labels" :series="charts.milkPurchases.slice(0, 4)" unit="L" :decimals="0" :period-word="periodWord" :partial-last="group !== 'day'" />
              </article>
              <article v-if="charts.batches" class="dash-chart">
                <h3>Tandas: queso producido</h3>
                <UiChart title="Tandas: queso producido" hide-title :labels="charts.labels" :series="charts.batches" unit="kg" :period-word="periodWord" :partial-last="group !== 'day'" />
              </article>
              <article v-if="charts.batchPieces" class="dash-chart">
                <h3>Tandas: piezas producidas</h3>
                <UiChart title="Tandas: piezas producidas" hide-title :labels="charts.labels" :series="charts.batchPieces" unit="piezas" unit-singular="pieza" :decimals="0" :period-word="periodWord" :partial-last="group !== 'day'" />
              </article>
              <article v-if="charts.cheeseSold" class="dash-chart">
                <h3>Consumo de queso (vendido)</h3>
                <UiChart title="Consumo de queso (vendido)" hide-title :labels="charts.labels" :series="charts.cheeseSold" unit="kg" :period-word="periodWord" :partial-last="group !== 'day'" />
              </article>
              <article v-if="charts.asadero" class="dash-chart">
                <h3>Asadero: comprado contra vendido</h3>
                <UiChart title="Asadero: comprado contra vendido" hide-title :labels="charts.labels" :series="charts.asadero" unit="pzas" :decimals="0" :period-word="periodWord" :partial-last="group !== 'day'" />
              </article>
            </div>
          </UiCollapse>

          <UiCollapse v-if="charts.stores" title="Consumo de canasta por tienda" :summary="storesSummary" :default-open="false" storage-key="panel-g-tiendas" tone="cheese">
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
              <article class="dash-chart">
                <h3>Kilos de canasta por tienda, por {{ periodWord }}</h3>
                <UiChart title="Kilos de canasta por tienda" hide-title :labels="charts.labels" :series="storeSeries" unit="kg" :period-word="periodWord" :partial-last="group !== 'day'" />
              </article>
            </template>
          </UiCollapse>
        </div>
      </section>
    </div>
  </UiBasePage>
</template>

<style scoped>
.dash-quick { display: flex; flex-wrap: wrap; gap: 8px; }
.dash-quick-link {
  display: inline-flex; align-items: center; min-height: 40px; padding: 0 14px; border-radius: 999px;
  border: 1px solid var(--color-border); background: var(--color-surface-white); color: var(--color-text-primary);
  font-size: 0.9rem; font-weight: 600; text-decoration: none;
}
.dash-quick-link:hover { border-color: var(--color-border-focus); }

.dash-kpis-wrap { display: grid; gap: 12px; }
.dash-kpis { display: grid; gap: 16px; grid-template-columns: repeat(auto-fit, minmax(min(100%, 250px), 1fr)); }
.dash-kpis--more { grid-template-columns: repeat(auto-fit, minmax(min(100%, 220px), 1fr)); gap: 12px; }
.dash-kpi {
  position: relative; display: flex; flex-direction: column; gap: 4px; padding: 20px 22px 18px; border-radius: 16px; overflow: hidden;
  background: var(--color-surface-white); border: 1px solid var(--color-border); box-shadow: 0 1px 3px rgb(0 0 0 / 0.05);
}
.dash-kpi::before { content: ''; position: absolute; inset: 0 auto 0 0; width: 5px; background: var(--kpi-accent); }
.dash-kpi::after {
  content: ''; position: absolute; right: -40px; top: -40px; width: 140px; height: 140px; border-radius: 50%;
  background: var(--kpi-accent); opacity: 0.07; pointer-events: none;
}
.dash-kpi--cattle { --kpi-accent: var(--brand-terracota); }
.dash-kpi--goat { --kpi-accent: var(--brand-mezquite); }
.dash-kpi--cheese { --kpi-accent: var(--brand-ocre); }
.dash-kpi--sales { --kpi-accent: var(--brand-cobre, var(--brand-ocre)); }
.dash-kpi--health { --kpi-accent: var(--brand-ink, var(--color-text-primary)); }
.dash-kpi-label { margin: 0; font-size: 0.78rem; font-weight: 700; letter-spacing: 0.06em; text-transform: uppercase; color: var(--color-text-secondary); }
.dash-kpi-value { margin: 2px 0 6px; font-family: var(--font-display); font-size: 2.3rem; line-height: 1.05; font-weight: 700; color: var(--color-text-primary); font-variant-numeric: tabular-nums; }
.dash-kpi--small { padding: 14px 18px; }
.dash-kpi--small .dash-kpi-value { font-size: 1.6rem; }
.dash-kpi-details { list-style: none; margin: 0; padding: 0; display: grid; gap: 2px; font-size: 0.88rem; color: var(--color-text-secondary); }
.dash-kpi-link { margin-top: auto; padding-top: 10px; font-size: 0.88rem; font-weight: 600; color: var(--color-text-primary); text-decoration: underline; text-underline-offset: 3px; position: relative; z-index: 1; }
.dash-more {
  justify-self: center; min-height: 40px; padding: 0 18px; border-radius: 999px; border: 1px dashed var(--color-border-medium, var(--color-border));
  background: transparent; color: var(--color-text-primary); font: inherit; font-weight: 600; font-size: 0.9rem; cursor: pointer;
}

.dash-two { display: grid; gap: 24px; grid-template-columns: repeat(auto-fit, minmax(min(100%, 380px), 1fr)); }
.dash-herd { display: grid; gap: 20px; grid-template-columns: repeat(auto-fit, minmax(min(100%, 200px), 1fr)); }
.dash-herd h3, .dash-sub { display: flex; justify-content: space-between; font-size: 0.95rem; margin: 0 0 8px; }
.dash-herd h3 span { color: var(--color-text-secondary); font-variant-numeric: tabular-nums; }
.dash-herd ul, .dash-withdrawals { list-style: none; margin: 0; padding: 0; }
.dash-herd li { display: grid; grid-template-columns: 1fr 70px 32px; align-items: center; gap: 10px; padding: 6px 0; border-top: 1px solid var(--color-border-light); font-variant-numeric: tabular-nums; }
.dash-herd li strong { text-align: right; }
.dash-bar { height: 6px; border-radius: 999px; background: var(--color-border-light); overflow: hidden; }
.dash-bar i { display: block; height: 100%; border-radius: inherit; background: var(--brand-terracota); }
.dash-bar--goat i { background: var(--brand-mezquite); }
.dash-withdrawals li { display: flex; flex-wrap: wrap; align-items: center; gap: 4px 12px; padding: 8px 0; border-top: 1px solid var(--color-border-light); }
.dash-withdrawals li:first-child, .dash-herd li:first-child { border-top: 0; }
.dash-withdrawals li > span:last-child { display: inline-flex; flex-wrap: wrap; gap: 6px; margin-left: auto; }

.dash-charts-head { display: flex; flex-wrap: wrap; justify-content: space-between; align-items: end; gap: 8px 16px; }
.dash-charts-head h2 { margin: 0; }
.dash-charts-head p { margin: 2px 0 0; font-size: 0.88rem; }
.dash-segment { display: flex; flex-wrap: wrap; gap: 6px; }
.dash-grid { display: grid; gap: 16px; grid-template-columns: repeat(auto-fill, minmax(min(100%, 460px), 1fr)); }
.dash-chart { min-width: 0; padding: 16px; border: 1px solid var(--color-border-light); border-radius: 12px; background: var(--color-bg-light, transparent); }
.dash-chart h3 { margin: 0 0 10px; font-size: 0.98rem; }
.is-loading { opacity: 0.6; }
.dash-table { width: 100%; border-collapse: collapse; margin-bottom: 16px; font-size: 14px; }
.dash-table th, .dash-table td { padding: 8px; text-align: right; border-bottom: 1px solid var(--color-border-light); font-variant-numeric: tabular-nums; white-space: nowrap; }
.dash-table th[scope='row'], .dash-table thead th:first-child { text-align: left; }
.table-scroll { overflow-x: auto; }
</style>
