import { http } from '../../../shared/api/http'
import type { OrderChoice, PublicOrderInput, PublicOrderRules, PublicOrderStatus } from '../types/catalog'

const base = '/public/cheese-orders'

export async function getOrderRules(): Promise<PublicOrderRules> {
  return (await http.get<PublicOrderRules>(`${base}/rules`)).data
}

export async function sendOrder(input: PublicOrderInput): Promise<PublicOrderStatus> {
  return (await http.post<PublicOrderStatus>(base, input)).data
}

export async function lookupOrder(folio: string, phone: string): Promise<PublicOrderStatus> {
  return (await http.get<PublicOrderStatus>(`${base}/${encodeURIComponent(folio.trim())}`, { params: { phone } })).data
}

export async function chooseOrder(folio: string, phone: string, choice: OrderChoice): Promise<PublicOrderStatus> {
  return (await http.post<PublicOrderStatus>(`${base}/${encodeURIComponent(folio.trim())}/choice`, { phone, choice })).data
}
