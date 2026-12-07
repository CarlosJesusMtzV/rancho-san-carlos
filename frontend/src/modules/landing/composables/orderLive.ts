import { ref } from 'vue'

import { createHub } from '../../../shared/realtime/hub'
import type { PublicOrderStatus } from '../types/catalog'

/**
 * Respuestas del rancho en vivo para el cliente: cada pedido que este navegador conoce (folio y teléfono)
 * se sigue en el hub; cuando el rancho confirma, propone o entrega, llega aquí sin recargar la página.
 */
export const liveOrderStatus = ref<PublicOrderStatus | null>(null)

const watched = new Map<string, string>()
let hub: ReturnType<typeof createHub> | null = null

async function watchAll(): Promise<void> {
  if (!hub) return
  for (const [folio, phone] of watched) {
    try {
      await hub.connection.invoke('WatchOrder', folio, phone)
    } catch {
      // Sin conexión: se vuelve a intentar al reconectar.
    }
  }
}

/** Sigue un pedido; abre la conexión la primera vez. */
export async function watchOrderLive(folio: string, phone: string): Promise<void> {
  const key = folio.trim().toUpperCase()
  if (!key || phone.replace(/\D/g, '').length < 10) return
  const isNew = watched.get(key) !== phone
  watched.set(key, phone)
  if (!hub) {
    hub = createHub(() => void watchAll())
    hub.connection.on('orderStatus', (status: PublicOrderStatus) => (liveOrderStatus.value = status))
    if (await hub.start()) await watchAll()
    return
  }
  if (isNew && (await hub.start())) {
    try {
      await hub.connection.invoke('WatchOrder', key, phone)
    } catch {
      // Sin conexión: se vuelve a intentar al reconectar.
    }
  }
}
