import { isAxiosError } from 'axios'

import { http } from './http'

/**
 * Descarga un archivo de la API (Excel o PDF) y lo guarda con el nombre que manda el servidor.
 * Si la API responde con error, el cuerpo llega como Blob: se convierte a JSON para que getApiErrorMessage lo lea.
 */
export async function downloadFile(path: string, params: Record<string, unknown> = {}, fallbackName = 'archivo'): Promise<void> {
  try {
    const response = await http.get<Blob>(path, { params, responseType: 'blob', headers: { Accept: '*/*' } })
    const url = URL.createObjectURL(response.data)
    const link = document.createElement('a')
    link.href = url
    link.download = fileName(response.headers['content-disposition'] as string | undefined) ?? fallbackName
    document.body.append(link)
    link.click()
    link.remove()
    setTimeout(() => URL.revokeObjectURL(url), 1000)
  } catch (cause) {
    if (isAxiosError(cause) && cause.response?.data instanceof Blob) {
      try {
        cause.response.data = JSON.parse(await cause.response.data.text())
      } catch {
        // Sin cuerpo JSON: queda el mensaje genérico.
      }
    }

    throw cause
  }
}

function fileName(disposition: string | undefined): string | null {
  if (!disposition) return null
  const encoded = /filename\*=UTF-8''([^;]+)/i.exec(disposition)
  if (encoded?.[1]) return decodeURIComponent(encoded[1])
  const plain = /filename="?([^";]+)"?/i.exec(disposition)
  return plain?.[1] ?? null
}
