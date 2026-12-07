<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { RouterLink, useRoute } from 'vue-router'

import { canVisit } from '../../../app/access'
import { getApiErrorMessage } from '../../../shared/api/errors'
import { session } from '../../../shared/auth/session'
import { UiAlert, UiBadge, UiBasePage, UiCollapse, UiLoadError, UiPager } from '../../../shared/components'
import { formatDate, formatMoney } from '../../../shared/utils/format'
import { getDashboard } from '../api/dashboardApi'
import DashboardChart from '../components/DashboardChart.vue'
import type { ChartSeries, DashboardCharts, DashboardSummary } from '../types/dashboard'

const route = useRoute()
const summary = ref<DashboardSummary | null>(null)
const error = ref('')

async function loadSummary(): Promise<void> {
  error.value = ''
  try {
    summary.value = await getDashboard()
  } catch (cause) {
    error.value = getApiErrorMessage(cause)
  }
}

onMounted(loadSummary)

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

// Tabla de tiendas de 20 en 20.
const storePage = ref(1)

// Tiendas: hasta 3 con nombre y las demás juntas.
function storeSeries(data: DashboardCharts): ChartSeries[] | null {
  if (!data.stores) return null
  const top = data.stores.slice(0, 3).map((store) => ({ key: `c${store.customerId}`, label: store.name, values: store.kgByPeriod }))
  const rest = data.stores.slice(3)
  if (rest.length === 1 && rest[0]) top.push({ key: `c${rest[0].customerId}`, label: rest[0].name, values: rest[0].kgByPeriod })
  else if (rest.length > 1)
    top.push({
      key: 'otras',
      label: `Otras ${rest.length} tiendas`,
      values: data.labels.map((_, i) => rest.reduce((total, store) => total + (store.kgByPeriod[i] ?? 0), 0)),
    })
  return top
}

const herdSummary = computed(() => {
  const herd = summary.value?.herd
  const health = summary.value?.health
  return [herd ? `${herd.cattleTotal} vacunos · ${herd.goatsTotal} caprinos` : '', health ? `${health.animals.length} con retiro` : ''].filter(Boolean).join(' · ')
})
function storesSummary(_series: ChartSeries[], data: DashboardCharts): string {
  const stores = data.stores ?? []
  return stores.length ? `${stores.length} tiendas · ${number(stores.reduce((total, store) => total + store.kg, 0), 0)} kg de canasta` : 'Sin entregas'
}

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

      <!-- Gráficas: cada una en su tarjeta, con su propio filtro -->
      <section v-if="summary && (summary.herd || summary.cheese || summary.milking)" class="stack" aria-labelledby="dash-charts">
        <div class="dash-charts-head">
          <h2 id="dash-charts">Gráficas</h2>
          <p class="panel-muted">Cada gráfica tiene su filtro: por día, semana, mes o año, y de qué fecha a qué fecha. Pasa el cursor o toca una barra para ver el detalle.</p>
        </div>

        <template v-if="canVisit('/panel/reproduccion')">
          <DashboardChart
            title="Partos: crías nacidas"
            source="births"
            :pick="(data) => data.births"
            unit="crías"
            unit-singular="cría"
            :decimals="0"
            tone="cattle"
            storage-key="partos"
          />
        </template>
        <DashboardChart v-if="canVisit('/panel/ordena')" title="Ordeña propia" source="milking" :pick="(data) => data.milking" unit="L" kind="line" tone="goat" storage-key="ordena" />

        <template v-if="summary.cheese">
          <DashboardChart
            title="Leche comprada por productor"
            source="milkPurchases"
            :pick="(data) => data.milkPurchases?.slice(0, 4) ?? null"
            unit="L"
            :decimals="0"
            kind="line"
            tone="cheese"
            storage-key="leche-comprada"
            :default-open="false"
          />
          <DashboardChart
            title="Tandas: queso producido"
            description="Kilos de canasta y panela que salieron de las tandas."
            source="batches"
            :pick="(data) => data.batches"
            unit="kg"
            tone="cheese"
            storage-key="tandas-kg"
            :default-open="false"
          />
          <DashboardChart
            title="Tandas: piezas producidas"
            description="Canasta: las piezas anotadas en la tanda. Panela: cada pieza es 1 kg."
            source="batches"
            :pick="(data) => data.batchPieces"
            unit="piezas"
            unit-singular="pieza"
            :decimals="0"
            tone="cheese"
            storage-key="tandas-piezas"
            :default-open="false"
          />
          <DashboardChart
            v-if="canVisit('/panel/ventas/pedidos-web')"
            title="Consumo de queso (vendido)"
            source="sold"
            :pick="(data) => data.cheeseSold"
            unit="kg"
            tone="cheese"
            storage-key="queso-vendido"
            :default-open="false"
          />
          <DashboardChart
            v-if="canVisit('/panel/ventas/pedidos-web')"
            title="Asadero: comprado contra vendido"
            source="sold"
            :pick="(data) => data.asadero"
            unit="piezas"
            unit-singular="pieza"
            :decimals="0"
            tone="cheese"
            storage-key="asadero"
            :default-open="false"
          />
          <DashboardChart
            v-if="canVisit('/panel/ventas/pedidos-web')"
            title="Consumo de canasta por tienda"
            source="sold"
            :pick="storeSeries"
            unit="kg"
            tone="cheese"
            storage-key="tiendas"
            :default-open="false"
            :summarize="storesSummary"
          >
            <template #extra="{ charts: data }">
              <p v-if="!data.stores || data.stores.length === 0" class="panel-muted">Sin entregas a tiendas en el periodo.</p>
              <div v-else class="table-scroll">
                <table class="dash-table">
                  <thead>
                    <tr>
                      <th scope="col">Tienda</th><th scope="col">Entregas</th><th scope="col">Piezas</th><th scope="col">Kilos</th>
                      <th scope="col">kg por pieza</th><th scope="col">kg por entrega</th>
                    </tr>
                  </thead>
                  <tbody>
                    <tr v-for="store in data.stores.slice((storePage - 1) * 20, storePage * 20)" :key="store.customerId">
                      <th scope="row">{{ store.name }}</th>
                      <td>{{ store.deliveries }}</td>
                      <td>{{ store.pieces }}</td>
                      <td>{{ number(store.kg, 1) }}</td>
                      <td>{{ store.avgKgPerPiece !== null ? number(store.avgKgPerPiece, 2) : '—' }}</td>
                      <td>{{ number(store.kg / Math.max(1, store.deliveries), 1) }}</td>
                    </tr>
                  </tbody>
                </table>
                <UiPager v-model="storePage" :total="data.stores.length" label="Páginas de tiendas" />
              </div>
            </template>
          </DashboardChart>
        </template>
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

.dash-charts-head h2 { margin: 0; }
.dash-charts-head p { margin: 2px 0 0; font-size: 0.88rem; }
.dash-table { width: 100%; border-collapse: collapse; margin-top: 16px; font-size: 14px; }
.dash-table th, .dash-table td { padding: 8px; text-align: right; border-bottom: 1px solid var(--color-border-light); font-variant-numeric: tabular-nums; white-space: nowrap; }
.dash-table th[scope='row'], .dash-table thead th:first-child { text-align: left; }
.table-scroll { overflow-x: auto; }
</style>
