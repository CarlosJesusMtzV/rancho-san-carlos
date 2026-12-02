import { http } from '../../../shared/api/http'
import type { ChartGroup, DashboardCharts, DashboardSummary } from '../types/dashboard'

export async function getDashboard(): Promise<DashboardSummary> {
  return (await http.get<DashboardSummary>('/dashboard')).data
}

export async function getCharts(group: ChartGroup): Promise<DashboardCharts> {
  return (await http.get<DashboardCharts>('/dashboard/charts', { params: { group } })).data
}
