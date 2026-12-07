import { http } from '../../../shared/api/http'
import type { ChartGroup, DashboardCharts, DashboardSummary } from '../types/dashboard'

export async function getDashboard(): Promise<DashboardSummary> {
  return (await http.get<DashboardSummary>('/dashboard')).data
}

/** only: qué datos traer (births, milking, milkPurchases, batches, sold o cheese). from/to: rango opcional (AAAA-MM-DD). */
export async function getCharts(group: ChartGroup, only?: string, from?: string | null, to?: string | null): Promise<DashboardCharts> {
  return (await http.get<DashboardCharts>('/dashboard/charts', { params: { group, only, from: from || undefined, to: to || undefined } })).data
}
