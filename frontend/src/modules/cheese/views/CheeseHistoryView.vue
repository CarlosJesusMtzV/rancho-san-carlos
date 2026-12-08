<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { RouterLink } from 'vue-router'

import { getApiErrorMessage } from '../../../shared/api/errors'
import { can } from '../../../shared/auth/session'
import { UiBasePage, UiCard, UiChip, UiLoadError, UiMetric } from '../../../shared/components'
import { formatDate, formatMoney } from '../../../shared/utils/format'
import { listBatches, listPurchases } from '../api/cheeseApi'
import { formatQuantity } from '../data/labels'
import type { CheeseBatch, CheesePurchase, SaleUnit } from '../types/cheese'

// Historial de quesería: tandas agrupadas por mes, con su leche y lo que salió de cada una
// (cuánto ya se vendió o se mermó y cuánto queda), y las compras de asadero para quien las administra.
const batches = ref<CheeseBatch[] | null>(null)
const purchases = ref<CheesePurchase[] | null>(null)
const error = ref('')
const view = ref<'batches' | 'purchases'>('batches')
const canPurchases = can('cheese.purchases')

async function load(): Promise<void> {
  error.value = ''
  try {
    // Las compras llevan costos: solo las ve quien administra la quesería.
    ;[batches.value, purchases.value] = await Promise.all([listBatches(), canPurchases ? listPurchases() : []])
  } catch (cause) {
    error.value = getApiErrorMessage(cause)
  }
}

onMounted(load)

const liters = computed(() => (batches.value ?? []).reduce((sum, batch) => sum + batch.litersUsed, 0))
const boughtLiters = computed(() => (batches.value ?? []).reduce((sum, batch) => sum + batch.purchasedLiters, 0))
const produced = computed(() => {
  const totals = new Map<string, { name: string; unit: SaleUnit; quantity: number }>()
  for (const output of (batches.value ?? []).flatMap((batch) => batch.outputs)) {
    const item = totals.get(output.sku) ?? { name: output.productName, unit: output.saleUnit, quantity: 0 }
    item.quantity += output.quantity
    totals.set(output.sku, item)
  }
  return [...totals.values()]
})
const purchaseTotal = computed(() => (purchases.value ?? []).reduce((sum, item) => sum + item.total, 0))

const monthTitle = (iso: string) => {
  const text = new Date(`${iso.slice(0, 7)}-15T12:00:00`).toLocaleDateString('es-MX', { month: 'long', year: 'numeric' })
  return text.charAt(0).toUpperCase() + text.slice(1)
}

function byMonth<T>(items: T[], date: (item: T) => string): { key: string; title: string; items: T[] }[] {
  const groups: { key: string; title: string; items: T[] }[] = []
  for (const item of items) {
    const key = date(item).slice(0, 7)
    let group = groups.at(-1)
    if (!group || group.key !== key) {
      group = { key, title: monthTitle(date(item)), items: [] }
      groups.push(group)
    }
    group.items.push(item)
  }
  return groups
}

const batchMonths = computed(() => byMonth(batches.value ?? [], (batch) => batch.madeOn))
const purchaseMonths = computed(() => byMonth(purchases.value ?? [], (purchase) => purchase.purchaseDate))

/** Parte que ya salió (vendida, mermada o regalada), de 0 a 100. */
const usedShare = (consumed: number, quantity: number) => (quantity > 0 ? Math.min(100, Math.round((consumed / quantity) * 100)) : 0)
const weekday = (iso: string) => new Date(`${iso}T12:00:00`).toLocaleDateString('es-MX', { weekday: 'long', day: 'numeric', month: 'long' })
const liter = new Intl.NumberFormat('es-MX', { maximumFractionDigits: 1 })
</script>

<template>
  <UiBasePage fluid title="Historial de quesería" :description="canPurchases ? 'Tandas y compras de asadero de los últimos 90 días.' : 'Tandas de los últimos 90 días.'">
    <template #actions>
      <div class="panel-toolbar">
        <RouterLink class="btn secondary" :to="{ name: 'cheese' }">Volver a quesería</RouterLink>
      </div>
    </template>

    <UiLoadError v-if="error" :message="error" @retry="load" />
    <p v-else-if="!batches || !purchases" aria-busy="true">Cargando…</p>

    <div v-else class="stack">
      <div class="panel-metrics">
        <UiCard metric><UiMetric label="Tandas" :value="batches.length" description="En los últimos 90 días" /></UiCard>
        <UiCard metric>
          <UiMetric label="Leche usada" :value="`${liter.format(liters)} L`" :description="boughtLiters ? `${liter.format(boughtLiters)} L comprados` : 'Toda de la ordeña propia'" />
        </UiCard>
        <UiCard v-for="item in produced.slice(0, 2)" :key="item.name" metric>
          <UiMetric :label="item.name" :value="formatQuantity(item.quantity, item.unit)" description="Producido en las tandas" />
        </UiCard>
        <UiCard v-if="canPurchases" metric>
          <UiMetric label="Compras de asadero" :value="formatMoney(purchaseTotal)" :description="`${purchases.length} compra${purchases.length === 1 ? '' : 's'}`" />
        </UiCard>
      </div>

      <div v-if="canPurchases" class="panel-chips" role="group" aria-label="Qué ver">
        <UiChip :pressed="view === 'batches'" @click="view = 'batches'">Tandas ({{ batches.length }})</UiChip>
        <UiChip :pressed="view === 'purchases'" @click="view = 'purchases'">Compras de asadero ({{ purchases.length }})</UiChip>
      </div>

      <!-- Tandas -->
      <template v-if="view === 'batches'">
        <UiCard v-if="batches.length === 0">
          <p class="panel-muted">Sin tandas en los últimos 90 días. <RouterLink class="panel-link" :to="{ name: 'cheese-batch-new' }">Registrar una tanda</RouterLink></p>
        </UiCard>
        <section v-for="month in batchMonths" :key="month.key" class="ch-month">
          <h2 class="ch-month-title">{{ month.title }} <span>{{ month.items.length }} tanda{{ month.items.length === 1 ? '' : 's' }}</span></h2>
          <div class="ch-grid">
            <article v-for="batch in month.items" :key="batch.id" class="ch-card">
              <header class="ch-head">
                <div>
                  <RouterLink class="ch-code" :to="{ name: 'cheese-batch', params: { id: batch.id } }">{{ batch.code }}</RouterLink>
                  <p class="ch-date">{{ weekday(batch.madeOn) }}</p>
                </div>
                <span class="ch-pill">{{ liter.format(batch.litersUsed) }} L</span>
              </header>

              <ul class="ch-milk" aria-label="Leche de la tanda">
                <li v-for="item in batch.milk" :key="`${item.source}-${item.sourceId}`" :class="item.source === 'own' ? 'is-own' : 'is-bought'">
                  <RouterLink v-if="item.source === 'own' && can('milking.read')" :to="{ name: 'milking-day', params: { id: item.sourceId } }">
                    Ordeña {{ formatDate(item.date) }} · {{ liter.format(item.liters) }} L
                  </RouterLink>
                  <template v-else-if="item.source === 'own'">Ordeña {{ formatDate(item.date) }} · {{ liter.format(item.liters) }} L</template>
                  <template v-else>Comprada a {{ item.supplierName }} · {{ liter.format(item.liters) }} L</template>
                </li>
              </ul>

              <ul class="ch-outputs" aria-label="Queso que salió">
                <li v-for="output in batch.outputs" :key="output.outputId">
                  <div class="ch-output-line">
                    <strong>{{ output.productName }}</strong>
                    <span>{{ formatQuantity(output.quantity, output.saleUnit) }}<template v-if="output.pieces"> · {{ output.pieces }} piezas</template></span>
                  </div>
                  <div class="ch-bar" role="img" :aria-label="`Salió el ${usedShare(output.consumed, output.quantity)} %`">
                    <span :style="{ width: `${usedShare(output.consumed, output.quantity)}%` }" />
                  </div>
                  <p class="ch-output-note">
                    <template v-if="output.available <= 0">Ya no queda</template>
                    <template v-else-if="output.consumed === 0">Sin vender todavía</template>
                    <template v-else>Salieron {{ formatQuantity(output.consumed, output.saleUnit) }} · quedan {{ formatQuantity(output.available, output.saleUnit) }}</template>
                  </p>
                </li>
              </ul>
            </article>
          </div>
        </section>
      </template>

      <!-- Compras de asadero -->
      <template v-else>
        <UiCard v-if="purchases.length === 0"><p class="panel-muted">Sin compras de asadero en los últimos 90 días.</p></UiCard>
        <section v-for="month in purchaseMonths" :key="month.key" class="ch-month">
          <h2 class="ch-month-title">
            {{ month.title }}
            <span>{{ formatMoney(month.items.reduce((sum, item) => sum + item.total, 0)) }}</span>
          </h2>
          <div class="ch-grid">
            <article v-for="purchase in month.items" :key="purchase.id" class="ch-card">
              <header class="ch-head">
                <div>
                  <RouterLink class="ch-code" :to="{ name: 'cheese-purchase', params: { id: purchase.id } }">{{ purchase.code }}</RouterLink>
                  <p class="ch-date">{{ weekday(purchase.purchaseDate) }} · {{ purchase.supplierName }}</p>
                </div>
                <span class="ch-pill">{{ formatMoney(purchase.total) }}</span>
              </header>
              <ul class="ch-outputs">
                <li>
                  <div class="ch-output-line">
                    <strong>{{ purchase.productName }}</strong>
                    <span>{{ purchase.quantity }} piezas a {{ formatMoney(purchase.unitCost) }}</span>
                  </div>
                  <div class="ch-bar" role="img" :aria-label="`Salió el ${usedShare(purchase.consumed, purchase.quantity)} %`">
                    <span :style="{ width: `${usedShare(purchase.consumed, purchase.quantity)}%` }" />
                  </div>
                  <p class="ch-output-note">
                    <template v-if="purchase.available <= 0">Ya no queda</template>
                    <template v-else-if="purchase.consumed === 0">Sin vender todavía</template>
                    <template v-else>Salieron {{ purchase.consumed }} · quedan {{ purchase.available }} piezas</template>
                  </p>
                </li>
              </ul>
            </article>
          </div>
        </section>
      </template>
    </div>
  </UiBasePage>
</template>

<style scoped>
.ch-month { display: grid; gap: 12px; }
.ch-month-title { margin: 8px 0 0; font-size: 1.05rem; font-weight: 600; display: flex; align-items: baseline; gap: 10px; }
.ch-month-title span { font-size: 0.85rem; font-weight: 400; color: var(--color-text-secondary); }
.ch-grid { display: grid; gap: 14px; grid-template-columns: repeat(auto-fill, minmax(min(100%, 320px), 1fr)); }

.ch-card { display: grid; gap: 14px; align-content: start; padding: 18px; border: 1px solid var(--color-border-light); border-top: 4px solid var(--brand-ocre); border-radius: 14px; background: var(--color-surface-white); min-width: 0; }
.ch-head { display: flex; justify-content: space-between; align-items: flex-start; gap: 12px; }
.ch-code { font-family: var(--font-display); font-size: 1.2rem; font-weight: 600; color: var(--color-text-primary); text-decoration: none; }
.ch-code:hover { text-decoration: underline; }
.ch-date { margin: 2px 0 0; font-size: 0.86rem; color: var(--color-text-secondary); }
.ch-date::first-letter { text-transform: uppercase; }
.ch-pill { flex: none; padding: 4px 10px; border-radius: 999px; font-size: 0.85rem; font-weight: 600; background: var(--color-bg-light); color: var(--color-text-primary); }

.ch-milk { list-style: none; margin: 0; padding: 0; display: flex; flex-wrap: wrap; gap: 6px; }
.ch-milk li { padding: 3px 10px; border-radius: 999px; font-size: 0.82rem; border: 1px solid var(--color-border); color: var(--color-text-secondary); }
.ch-milk li.is-own { border-color: color-mix(in srgb, var(--brand-mezquite) 45%, transparent); color: var(--brand-mezquite); }
.ch-milk a { color: inherit; text-decoration: none; }
.ch-milk a:hover { text-decoration: underline; }

.ch-outputs { list-style: none; margin: 0; padding: 0; display: grid; gap: 12px; }
.ch-output-line { display: flex; justify-content: space-between; gap: 10px; font-size: 0.94rem; }
.ch-output-line span { color: var(--color-text-secondary); text-align: right; }
.ch-bar { height: 6px; margin-top: 6px; border-radius: 999px; background: var(--color-bg-light); overflow: hidden; }
.ch-bar span { display: block; height: 100%; border-radius: inherit; background: var(--brand-ocre); }
.ch-output-note { margin: 4px 0 0; font-size: 0.8rem; color: var(--color-text-secondary); }
</style>
