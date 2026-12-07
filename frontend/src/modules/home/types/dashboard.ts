export interface HerdGroup { label: string; count: number }

export interface DashboardSummary {
  today: string
  herd: {
    cattleTotal: number
    cattle: HerdGroup[]
    goatsTotal: number
    goats: HerdGroup[]
    calvesForSale: number
    calvesReady: number
    kidsForSale: number
    kidsReady: number
  } | null
  cheese: {
    products: { sku: string; name: string; saleUnit: 'kg' | 'piece'; available: number; piecesLeft: number | null }[]
    lastBatchOn: string | null
  } | null
  sales: { pendingOrders: number; dueSoon: number; webPending: number; webConfirmed: number; monthTotal: number | null } | null
  health: {
    milkWithdrawals: number
    meatWithdrawals: number
    animals: { animalId: number; visualTag: string; species: string; milkAllowedFrom: string | null; meatAllowedFrom: string | null }[]
  } | null
  milking: { lastDay: string | null; lastDayLiters: number; lastDayGoats: number; purchasedLastDay: number; weekAverage: number } | null
}

export type ChartGroup = 'day' | 'week' | 'month' | 'year'

export interface ChartSeries { key: string; label: string; values: number[] }

export interface StoreConsumption {
  customerId: number
  name: string
  deliveries: number
  pieces: number
  kg: number
  avgKgPerPiece: number | null
  kgByPeriod: number[]
}

export interface DashboardCharts {
  group: ChartGroup
  periods: string[]
  labels: string[]
  births: ChartSeries[] | null
  milking: ChartSeries[] | null
  milkPurchases: ChartSeries[] | null
  batches: ChartSeries[] | null
  cheeseSold: ChartSeries[] | null
  asadero: ChartSeries[] | null
  stores: StoreConsumption[] | null
  /** Piezas producidas: canasta (anotadas) y panela (1 kg cada una). */
  batchPieces: ChartSeries[] | null
  /** Rango que cubren los datos (sin pasar de hoy). */
  from: string
  to: string
  /** El primer o el último periodo no está completo dentro del rango. */
  partialFirst: boolean
  partialLast: boolean
}

/** Grupo de datos que pide cada gráfica (el panel pide solo lo que dibuja). */
export type ChartSource = 'births' | 'milking' | 'milkPurchases' | 'batches' | 'sold' | 'cheese'
