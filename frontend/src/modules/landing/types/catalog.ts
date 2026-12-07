export type Division = 'cheese' | 'goat' | 'cattle'

export interface Presentation {
  id: string
  /** SKU del catálogo `products` en database.sql. */
  sku: string
  label: string
  /** Precio en MXN; null cuando el producto se cotiza. */
  price: number | null
  /** Kilos de una pieza (en la canasta, aproximados); null para el ganado, que se cotiza aparte. */
  kg: number | null
  /** Se vende por kilo (canasta): el precio es por kg y se puede pedir en piezas o en kilos. */
  byKg?: boolean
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
  byKg: boolean
  /** Solo para lo que se vende por kilo: pedir piezas o kilos. */
  mode: 'piece' | 'kg'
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
  maxDaysAhead: number
  deliveryMinKg: number
  deliveryCities: string[]
  products: { sku: string; name: string; saleUnit: 'kg' | 'piece'; unitPrice: number | null; pieceWeightKg: number | null; approxPieceKg: number | null }[]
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
  items: { sku: string; quantity?: number; pieces?: number }[]
  website: string
}

/** split: lo que hay y el resto otro día · later: todo otro día · partial: solo lo que hay. */
export type OrderChoice = 'split' | 'later' | 'partial'

export interface PublicOrderLineStatus {
  productName: string
  saleUnit: 'kg' | 'piece'
  quantity: number
  kg: number
  pieces: number | null
  /** Lo que había cuando el rancho propuso opciones. */
  available: number | null
  availableKg: number | null
  unitPrice: number | null
  /** Importe del renglón; null mientras la canasta por pieza no se pesa. */
  total: number | null
  /** Canasta por pieza sin pesar: precio según el peso. */
  pendingWeight: boolean
}

export interface PublicOrderStatus {
  folio: string
  status: 'pending' | 'offered' | 'confirmed' | 'completed' | 'rejected' | 'cancelled'
  statusLabel: string
  totalKg: number
  deliveryType: 'pickup' | 'delivery'
  deliveryCity: string | null
  requestedDate: string | null
  scheduledDate: string | null
  shippingCost: number | null
  responseNotes: string | null
  message: string
  lines: PublicOrderLineStatus[]
  offerDate: string | null
  availableKg: number | null
  offerChoice: OrderChoice | null
  originalKg: number | null
  followUpFolio: string | null
  parentFolio: string | null
  /** Total con envío; null mientras falta pesar la canasta por pieza. */
  total: number | null
  pendingWeight: boolean
}
