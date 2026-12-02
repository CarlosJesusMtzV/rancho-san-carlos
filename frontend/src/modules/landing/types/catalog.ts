export type Division = 'cheese' | 'goat' | 'cattle'

export interface Presentation {
  id: string
  /** SKU del catálogo `products` en database.sql. */
  sku: string
  label: string
  /** Precio en MXN; null cuando el producto se cotiza. */
  price: number | null
  /** Kilos de una unidad; null para el ganado, que se cotiza aparte. */
  kg: number | null
}

export interface Product {
  id: string
  division: Division
  badge: string
  subtitle: string
  name: string
  description: string
  specLabel: string
  spec: string
  priceLabel: string
  image: string
  imageAlt: string
  presentations: Presentation[]
}

export interface OrderLine {
  key: string
  sku: string
  kg: number | null
  productName: string
  presentationLabel: string
  price: number | null
  quantity: number
}

export interface TraceRecord {
  code: string
  division: Division
  sampleLabel: string
  badge: string
  title: string
  fields: { label: string; value: string }[]
}

/** Reglas que publica la API para los pedidos de queso. */
export interface PublicOrderRules {
  immediateMaxKg: number
  dateMaxKg: number
  maxDaysAhead: number
  deliveryMinKg: number
  deliveryCities: string[]
}

export interface PublicOrderInput {
  customerName: string
  phone: string
  email: string | null
  deliveryType: 'pickup' | 'delivery'
  deliveryCity: string | null
  deliveryAddress: string | null
  requestedDate: string | null
  notes: string | null
  items: { sku: string; quantity: number }[]
  website: string
}

export interface PublicOrderStatus {
  folio: string
  status: 'pending' | 'confirmed' | 'completed' | 'rejected' | 'cancelled'
  statusLabel: string
  totalKg: number
  deliveryType: 'pickup' | 'delivery'
  deliveryCity: string | null
  requestedDate: string | null
  scheduledDate: string | null
  shippingCost: number | null
  responseNotes: string | null
  message: string
}
