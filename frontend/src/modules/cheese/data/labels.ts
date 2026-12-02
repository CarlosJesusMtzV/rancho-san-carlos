import type { AdjustmentReason, SaleUnit } from '../types/cheese'

export const reasonLabels: Record<AdjustmentReason, string> = {
  waste: 'Merma',
  own_use: 'Consumo propio',
  gift: 'Regalo',
}

export const reasonOptions = (Object.keys(reasonLabels) as AdjustmentReason[]).map((value) => ({ value, label: reasonLabels[value] }))

const kgFormat = new Intl.NumberFormat('es-MX', { maximumFractionDigits: 3 })

/** «9.5 kg», «1 pieza», «12 piezas». */
export function formatQuantity(value: number, unit: SaleUnit): string {
  if (unit === 'kg') return `${kgFormat.format(value)} kg`
  return `${kgFormat.format(value)} ${value === 1 ? 'pieza' : 'piezas'}`
}

export const unitLabel = (unit: SaleUnit) => (unit === 'kg' ? 'kg' : 'piezas')
