import type { PaymentMethod, SaleUnit } from './sales'

export type WebOrderStatus = 'pending' | 'offered' | 'confirmed' | 'completed' | 'rejected' | 'cancelled'
/** split: lo que hay y el resto otro día · later: todo otro día · partial: solo lo que hay. */
export type WebOrderChoice = 'split' | 'later' | 'partial'

export interface WebOrderLine {
  productId: number
  sku: string
  productName: string
  saleUnit: SaleUnit
  quantity: number
  kg: number
  unitPrice: number | null
  total: number
  /** Canasta pedida por piezas: cuántas (kg es aproximado). */
  pieces: number | null
  /** Existencia actual (pedidos por atender). */
  available: number | null
  /** Lo que había al proponer opciones. */
  offeredQuantity: number | null
  /** Canasta por pieza sin pesar: quantity y total son el estimado de 5 kg por pieza. */
  pendingWeight: boolean
}

export interface WebOrder {
  id: number
  folio: string
  receivedAt: string
  customerName: string
  phone: string
  email: string | null
  deliveryType: 'pickup' | 'delivery'
  deliveryCity: string | null
  deliveryAddress: string | null
  requestedDate: string | null
  totalKg: number
  total: number
  status: WebOrderStatus
  scheduledDate: string | null
  shippingCost: number | null
  handoff: 'pickup' | 'shipped' | null
  customerNotes: string | null
  responseNotes: string | null
  customerId: number | null
  orderId: number | null
  lines: WebOrderLine[]
  offerDate: string | null
  offerChoice: WebOrderChoice | null
  originalKg: number | null
  parentFolio: string | null
  followUpFolio: string | null
  /** Por confirmar y no alcanza la existencia. */
  short: boolean
  /** Falta pesar la canasta por pieza (el total es aproximado). */
  pendingWeight: boolean
}

/** Peso real de la canasta por pieza de un renglón. */
export interface WebOrderWeight {
  productId: number
  kg: number
}

export interface WebOrdersSummary {
  pending: number
  confirmed: number
  dueToday: number
  offered: number
}

export interface OfferWebOrderInput {
  offerDate: string
  shippingCost: number | null
  responseNotes: string | null
}

export interface ConfirmWebOrderInput {
  scheduledDate: string | null
  shippingCost: number | null
  responseNotes: string | null
  weights?: WebOrderWeight[]
}

export interface CompleteWebOrderInput {
  handoff: 'pickup' | 'shipped'
  paymentMethod: PaymentMethod
  deliveredOn: string | null
  weights?: WebOrderWeight[]
}
