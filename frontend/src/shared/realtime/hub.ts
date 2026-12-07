import { HubConnectionBuilder, HubConnectionState, LogLevel, type HubConnection } from '@microsoft/signalr'

/** Ruta del hub de pedidos de la página en la API (mismo origen: la cookie de sesión viaja sola). */
export const WEB_ORDERS_HUB = '/api/hubs/web-orders'

/**
 * Conexión SignalR con reconexión automática. Si el servidor no responde, la página sigue funcionando:
 * solo se pierden los avisos en vivo hasta que vuelva.
 */
export function createHub(onReconnected?: () => void): { connection: HubConnection; start: () => Promise<boolean>; stop: () => Promise<void> } {
  const connection = new HubConnectionBuilder()
    .withUrl(WEB_ORDERS_HUB, { withCredentials: true })
    .withAutomaticReconnect([0, 2000, 5000, 10000, 30000])
    .configureLogging(LogLevel.None)
    .build()
  if (onReconnected) connection.onreconnected(() => onReconnected())

  async function start(): Promise<boolean> {
    if (connection.state !== HubConnectionState.Disconnected) return connection.state === HubConnectionState.Connected
    try {
      await connection.start()
      return true
    } catch {
      return false
    }
  }

  async function stop(): Promise<void> {
    try {
      await connection.stop()
    } catch {
      // Ya estaba cerrada.
    }
  }

  return { connection, start, stop }
}
