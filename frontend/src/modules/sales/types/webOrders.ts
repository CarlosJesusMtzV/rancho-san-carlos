import type { PaymentMethod, SaleUnit } from './sales'

export type WebOrderStatus = 'pending' | 'confirmed' | 'completed' | 'rejected' | 'cancelled'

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
  rule: string
  scheduledDate: string | null
  shippingCost: number | null
  handoff: 'pickup' | 'shipped' | null
  customerNotes: string | null
  responseNotes: string | null
  customerId: number | null
  orderId: number | null
  lines: WebOrderLine[]
}

export interface WebOrdersSummary {
  pending: number
  confirmed: number
  dueToday: number
}

export interface ConfirmWebOrderInput {
  scheduledDate: string | null
  shippingCost: number | null
  responseNotes: string | null
}

export interface CompleteWebOrderInput {
  handoff: 'pickup' | 'shipped'
  paymentMethod: PaymentMethod
  deliveredOn: string | null
}
