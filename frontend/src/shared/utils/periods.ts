// Periodos para las gráficas: por día, semana (lunes a domingo), mes o año, dentro de un rango «desde – hasta».
// Es la misma regla que usa la API del tablero (DashboardService.MakeBuckets) para las gráficas que se arman aquí.

export type PeriodGroup = 'day' | 'week' | 'month' | 'year'

export interface Period {
  start: string
  end: string
  label: string
}

export interface PeriodRange {
  periods: Period[]
  from: string
  to: string
  partialFirst: boolean
  partialLast: boolean
}

const MAX: Record<PeriodGroup, number> = { day: 400, week: 260, month: 120, year: 50 }
const MONTHS = ['Ene', 'Feb', 'Mar', 'Abr', 'May', 'Jun', 'Jul', 'Ago', 'Sep', 'Oct', 'Nov', 'Dic']

export const todayIsoLocal = (): string => toIso(new Date())

function toIso(date: Date): string {
  return `${date.getFullYear()}-${String(date.getMonth() + 1).padStart(2, '0')}-${String(date.getDate()).padStart(2, '0')}`
}

function parse(iso: string): Date {
  return new Date(`${iso}T12:00:00`)
}

function align(group: PeriodGroup, iso: string): Date {
  const date = parse(iso)
  if (group === 'week') date.setDate(date.getDate() - ((date.getDay() + 6) % 7))
  if (group === 'month') date.setDate(1)
  if (group === 'year') date.setMonth(0, 1)
  return date
}

function next(group: PeriodGroup, date: Date): Date {
  const copy = new Date(date)
  if (group === 'day') copy.setDate(copy.getDate() + 1)
  else if (group === 'week') copy.setDate(copy.getDate() + 7)
  else if (group === 'month') copy.setMonth(copy.getMonth() + 1)
  else copy.setFullYear(copy.getFullYear() + 1)
  return copy
}

function label(group: PeriodGroup, date: Date): string {
  if (group === 'year') return String(date.getFullYear())
  if (group === 'month') return `${MONTHS[date.getMonth()]} ${String(date.getFullYear()).slice(2)}`
  return `${String(date.getDate()).padStart(2, '0')}/${String(date.getMonth() + 1).padStart(2, '0')}`
}

/** Rango de siempre: los últimos 30 días, 12 semanas, 12 meses o 5 años hasta «to». */
export function defaultFrom(group: PeriodGroup, to: string): string {
  if (group === 'day') {
    const date = parse(to)
    date.setDate(date.getDate() - 29)
    return toIso(date)
  }
  const start = align(group, to)
  if (group === 'week') start.setDate(start.getDate() - 77)
  else if (group === 'month') start.setMonth(start.getMonth() - 11)
  else start.setFullYear(start.getFullYear() - 4)
  return toIso(start)
}

/** Periodos del rango; lanza un Error con el mensaje para el usuario si el rango no sirve. */
export function makePeriods(group: PeriodGroup, from?: string | null, to?: string | null): PeriodRange {
  const today = todayIsoLocal()
  const end = to && to < today ? to : today
  const start = from || defaultFrom(group, end)
  if (start > end) throw new Error('La fecha «desde» debe ir antes de «hasta».')
  const periods: Period[] = []
  for (let date = align(group, start); toIso(date) <= end; date = next(group, date)) {
    if (periods.length === MAX[group]) {
      throw new Error(group === 'day' ? `Por día se ven hasta ${MAX.day} días; agrupa por semana o por mes.` : 'El rango es muy largo para agrupar así.')
    }
    const after = next(group, date)
    after.setDate(after.getDate() - 1)
    periods.push({ start: toIso(date), end: toIso(after), label: label(group, date) })
  }
  const last = periods[periods.length - 1]
  return { periods, from: start, to: end, partialFirst: (periods[0]?.start ?? start) < start, partialLast: last ? last.end > end : false }
}

/** Índice del periodo que contiene la fecha (AAAA-MM-DD), o -1 si queda fuera del rango. */
export function periodIndex(range: PeriodRange, date: string): number {
  if (date < range.from || date > range.to) return -1
  for (let i = range.periods.length - 1; i >= 0; i--) if (date >= range.periods[i]!.start) return i
  return -1
}

export const periodWords: Record<PeriodGroup, string> = { day: 'día', week: 'semana', month: 'mes', year: 'año' }
export const periodResets: Record<PeriodGroup, string> = {
  day: 'Últimos 30 días',
  week: 'Últimas 12 semanas',
  month: 'Últimos 12 meses',
  year: 'Últimos 5 años',
}
