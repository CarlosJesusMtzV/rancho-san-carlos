// Pedidos que este navegador envió (folio y teléfono), para mostrarle al cliente la respuesta del rancho.
// Solo es una comodidad: si el navegador no guarda nada, el cliente consulta con su folio.
const KEY = 'rsc-mis-pedidos'
const MAX = 5

export interface SavedOrder {
  folio: string
  phone: string
}

export function loadSavedOrders(): SavedOrder[] {
  try {
    const raw = JSON.parse(localStorage.getItem(KEY) ?? '[]') as unknown
    return Array.isArray(raw) ? raw.filter((item): item is SavedOrder => typeof item?.folio === 'string' && typeof item?.phone === 'string').slice(0, MAX) : []
  } catch {
    return []
  }
}

function write(list: SavedOrder[]): void {
  try {
    localStorage.setItem(KEY, JSON.stringify(list.slice(0, MAX)))
  } catch {
    // Sin almacenamiento disponible: no pasa nada.
  }
}

export function saveOrder(order: SavedOrder): void {
  write([order, ...loadSavedOrders().filter((item) => item.folio !== order.folio)])
}

export function forgetOrder(folio: string): void {
  write(loadSavedOrders().filter((item) => item.folio !== folio))
}
