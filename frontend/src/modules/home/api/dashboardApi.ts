import { http } from '../../../shared/api/http'
import type { ChartGroup, DashboardCharts, DashboardSummary } from '../types/dashboard'

export async function getDashboard(): Promise<DashboardSummary> {
  return (await http.get<DashboardSummary>('/dashboard')).data
}

/** only: 'births', 'milking' o 'cheese' (separadas por coma) para pedir solo esas gráficas. */
export async function getCharts(group: ChartGroup, only?: string): Promise<DashboardCharts> {
  return (await http.get<DashboardCharts>('/dashboard/charts', { params: { group, only } })).data
}
