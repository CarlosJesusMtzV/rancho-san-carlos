import { http } from '../../../shared/api/http'
import type { BirthItem, OffspringInput } from '../types/reproduction'

const base = '/reproduction'

export async function listBirths(query: { damId?: number } = {}): Promise<BirthItem[]> {
  return (await http.get<BirthItem[]>(`${base}/births`, { params: query })).data
}

export async function createBirth(input: {
  damId: number
  sireId: number | null
  birthDate: string
  stillbornCount: number
  complications: string | null
  offspring: OffspringInput[]
}): Promise<BirthItem> {
  return (await http.post<BirthItem>(`${base}/births`, input)).data
}
