import { ref } from 'vue'

import { createHub } from './hub'

/** Aviso del servidor sobre un pedido de la página (panel, permiso sales.cheese). */
export interface WebOrderEvent {
  id: number
  folio: string
  status: string
  customerName: string
  totalKg: number
  kind: 'created' | 'changed'
}

/** Último aviso recibido: las vistas de pedidos lo vigilan para recargarse solas. */
export const lastWebOrderEvent = ref<WebOrderEvent | null>(null)

let hub: ReturnType<typeof createHub> | null = null

/** Conecta el panel a los avisos de pedidos (después de iniciar sesión). */
export async function startPanelWebOrders(): Promise<boolean> {
  if (!hub) {
    hub = createHub()
    hub.connection.on('webOrderCreated', (event: Omit<WebOrderEvent, 'kind'>) => (lastWebOrderEvent.value = { ...event, kind: 'created' }))
    hub.connection.on('webOrderChanged', (event: Omit<WebOrderEvent, 'kind'>) => (lastWebOrderEvent.value = { ...event, kind: 'changed' }))
  }
  return hub.start()
}

/** Al cerrar sesión: la conexión siguiente se abre con la cuenta nueva. */
export async function stopPanelWebOrders(): Promise<void> {
  const current = hub
  hub = null
  await current?.stop()
}
