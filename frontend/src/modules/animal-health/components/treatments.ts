import type { TreatmentInput } from '../types/health'

export interface TreatmentRow {
  key: number
  supplyId: string
  dose: string
  milkDays: string
  meatDays: string
}

let nextKey = 1

export function newTreatmentRow(): TreatmentRow {
  return { key: nextKey++, supplyId: '', dose: '', milkDays: '0', meatDays: '0' }
}

/** Mensaje de error de los medicamentos capturados, o cadena vacía si están bien. */
export function treatmentError(rows: TreatmentRow[], required: boolean, typeLabel: string): string {
  const filled = rows.filter((row) => row.supplyId)
  if (required && filled.length === 0) return `Una ${typeLabel.toLowerCase()} necesita al menos un medicamento.`
  if (filled.some((row) => !row.dose.trim())) return 'Escribe la dosis de cada medicamento.'
  const days = filled.flatMap((row) => [Number(row.milkDays), Number(row.meatDays)])
  if (days.some((value) => !Number.isInteger(value) || value < 0 || value > 365)) return 'Los días de retiro van de 0 a 365.'
  return ''
}

export function toTreatmentInputs(rows: TreatmentRow[]): TreatmentInput[] {
  return rows
    .filter((row) => row.supplyId)
    .map((row) => ({
      supplyId: Number(row.supplyId),
      dose: row.dose.trim(),
      milkWithdrawalDays: Number(row.milkDays),
      meatWithdrawalDays: Number(row.meatDays),
    }))
}
