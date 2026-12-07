import { http } from '../../../shared/api/http'
import type { CompleteWebOrderInput, ConfirmWebOrderInput, OfferWebOrderInput, WebOrder, WebOrderChoice, WebOrdersSummary, WebOrderStatus, WebOrderWeight } from '../types/webOrders'

const base = '/web-orders'

export async function listWebOrders(status?: WebOrderStatus): Promise<WebOrder[]> {
  return (await http.get<WebOrder[]>(base, { params: { status } })).data
}

export async function getWebOrdersSummary(): Promise<WebOrdersSummary> {
  return (await http.get<WebOrdersSummary>(`${base}/summary`)).data
}

export async function confirmWebOrder(id: number, input: ConfirmWebOrderInput): Promise<WebOrder> {
  return (await http.post<WebOrder>(`${base}/${id}/confirm`, input)).data
}

export async function completeWebOrder(id: number, input: CompleteWebOrderInput): Promise<WebOrder> {
  return (await http.post<WebOrder>(`${base}/${id}/complete`, input)).data
}

export async function rejectWebOrder(id: number, responseNotes: string): Promise<WebOrder> {
  return (await http.post<WebOrder>(`${base}/${id}/reject`, { responseNotes })).data
}

export async function cancelWebOrder(id: number, responseNotes: string | null): Promise<WebOrder> {
  return (await http.post<WebOrder>(`${base}/${id}/cancel`, { responseNotes })).data
}

export async function offerWebOrder(id: number, input: OfferWebOrderInput): Promise<WebOrder> {
  return (await http.post<WebOrder>(`${base}/${id}/offer`, input)).data
}

export async function chooseWebOrder(id: number, choice: WebOrderChoice): Promise<WebOrder> {
  return (await http.post<WebOrder>(`${base}/${id}/choice`, { choice })).data
}

export async function weighWebOrder(id: number, weights: WebOrderWeight[]): Promise<WebOrder> {
  return (await http.post<WebOrder>(`${base}/${id}/weights`, { weights })).data
}
