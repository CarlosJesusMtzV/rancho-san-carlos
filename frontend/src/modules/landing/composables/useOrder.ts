import { computed, ref } from 'vue'

import type { OrderLine, Presentation, Product } from '../types/catalog'

const currency = new Intl.NumberFormat('es-MX', { style: 'currency', currency: 'MXN', maximumFractionDigits: 0 })

export function formatPrice(value: number): string {
  return `${currency.format(value)} MXN`
}

const KG_STEP = 0.5

/** Kilos de un renglón: la canasta por piezas usa su peso aproximado. */
export function lineKg(line: OrderLine): number {
  if (line.kg === null) return 0
  return line.byKg && line.mode === 'kg' ? line.quantity : line.quantity * line.kg
}

/** Canasta pedida por pieza: no tiene precio hasta pesarla (el rancho avisa cuánto pesó y cuánto cuesta). */
export function weighLater(line: OrderLine): boolean {
  return line.byKg && line.mode === 'piece'
}

/** Importe estimado: lo que se vende por kilo, precio × kg; lo demás, precio × piezas. La canasta por pieza no suma. */
export function lineTotal(line: OrderLine): number {
  if (line.price === null || weighLater(line)) return 0
  return line.byKg ? line.price * lineKg(line) : line.price * line.quantity
}

// Pedido en memoria del sitio público. Los quesos se envían a la API; el ganado se cotiza aparte.
export function useOrder() {
  const lines = ref<OrderLine[]>([])
  // Precios vigentes del sistema por SKU; mientras no llegan, se usan los del catálogo de la página.
  const prices = ref<Record<string, number | null>>({})

  const itemCount = computed(() => lines.value.reduce((sum, line) => sum + (line.byKg && line.mode === 'kg' ? 1 : line.quantity), 0))
  const total = computed(() => lines.value.reduce((sum, line) => sum + lineTotal(line), 0))
  const totalKg = computed(() => Math.round(lines.value.reduce((sum, line) => sum + lineKg(line), 0) * 1000) / 1000)
  const hasQuotes = computed(() => lines.value.some((line) => line.price === null))
  /** Hay canasta por pieza: su precio se decide al pesarla. */
  const hasWeighLater = computed(() => lines.value.some(weighLater))

  function priceFor(sku: string, fallback: number | null): number | null {
    return sku in prices.value ? (prices.value[sku] ?? null) : fallback
  }

  function setPrices(map: Record<string, number | null>): void {
    prices.value = map
    for (const line of lines.value) if (line.price !== null) line.price = priceFor(line.sku, line.price)
  }

  function add(product: Product, presentation: Presentation): void {
    const key = `${product.id}:${presentation.id}`
    const existing = lines.value.find((line) => line.key === key)
    if (existing) {
      // Una cotización de ganado se solicita una sola vez; las cantidades se acuerdan con el rancho.
      if (existing.price !== null) increase(key)
      return
    }
    lines.value.push({
      key,
      sku: presentation.sku,
      kg: presentation.kg,
      byKg: presentation.byKg ?? false,
      mode: 'piece',
      productName: product.name,
      presentationLabel: presentation.label,
      price: presentation.price === null ? null : priceFor(presentation.sku, presentation.price),
      quantity: 1,
    })
  }

  function step(line: OrderLine): number {
    return line.byKg && line.mode === 'kg' ? KG_STEP : 1
  }

  function increase(key: string): void {
    const line = lines.value.find((item) => item.key === key)
    if (line && line.price !== null) line.quantity = Math.round((line.quantity + step(line)) * 10) / 10
  }

  function decrease(key: string): void {
    const line = lines.value.find((item) => item.key === key)
    if (!line) return
    if (line.quantity > step(line)) line.quantity = Math.round((line.quantity - step(line)) * 10) / 10
    else remove(key)
  }

  /** Canasta: cambiar entre piezas y kilos conservando más o menos lo mismo. */
  function setMode(key: string, mode: 'piece' | 'kg'): void {
    const line = lines.value.find((item) => item.key === key)
    if (!line || !line.byKg || line.mode === mode || line.kg === null) return
    line.quantity = mode === 'kg' ? line.quantity * line.kg : Math.max(1, Math.round(line.quantity / line.kg))
    line.mode = mode
  }

  function setKg(key: string, value: number): void {
    const line = lines.value.find((item) => item.key === key)
    if (line && line.mode === 'kg' && Number.isFinite(value) && value > 0) line.quantity = Math.min(300, Math.round(value * 10) / 10)
  }

  function remove(key: string): void {
    lines.value = lines.value.filter((line) => line.key !== key)
  }

  function clear(): void {
    lines.value = []
  }

  function describe(line: OrderLine): string {
    if (line.price === null) return line.presentationLabel
    if (line.byKg) {
      return line.mode === 'kg'
        ? `${line.quantity} kg de ${line.productName.toLowerCase()}`
        : `${line.quantity} ${line.quantity === 1 ? 'pieza' : 'piezas'} de ${line.productName.toLowerCase()} (peso por confirmar)`
    }
    return `${line.quantity} × ${line.productName}`
  }

  function summary(): string {
    const rows = lines.value.map((line) =>
      line.price === null ? `• ${line.presentationLabel}` : weighLater(line) ? `• ${describe(line)} — precio según el peso` : `• ${describe(line)} — ${formatPrice(lineTotal(line))}`,
    )
    const footer = [`Total estimado: ${formatPrice(total.value)}${hasWeighLater.value ? ' más la canasta por pieza, que se cobra según lo que pese' : ''}`]
    if (hasQuotes.value) footer.push('El ganado se cotiza por separado.')
    return ['Pedido para Rancho San Carlos y La Cremería San Carlos', ...rows, ...footer].join('\n')
  }

  return { lines, itemCount, total, totalKg, hasQuotes, hasWeighLater, add, increase, decrease, setMode, setKg, remove, clear, summary, setPrices, describe }
}
