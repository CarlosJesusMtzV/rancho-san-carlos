import { http } from '../../../shared/api/http'
import type {
  AnimalDetail,
  AnimalInput,
  AnimalPage,
  AnimalQuery,
  BreedItem,
  CalfSaleCandidate,
  KidSaleCandidate,
  CreateAnimalInput,
  HerdCatalog,
  LotItem,
  ManualExitStatus,
  SpeciesId,
  WeightItem,
  AnimalAttendanceItem,
  AttendanceDetail,
  AttendancePage,
  MissingAnimal,
  SaveAttendanceInput,
} from '../types/herd'

const base = '/herd'

export async function getCatalog(): Promise<HerdCatalog> {
  return (await http.get<HerdCatalog>(`${base}/catalog`)).data
}

export async function createBreed(input: { speciesId: SpeciesId; name: string; purpose: string | null }): Promise<BreedItem> {
  return (await http.post<BreedItem>(`${base}/breeds`, input)).data
}

export async function createLot(input: { speciesId: SpeciesId; code: string; description: string | null }): Promise<LotItem> {
  return (await http.post<LotItem>(`${base}/lots`, input)).data
}

export async function listAnimals(query: AnimalQuery): Promise<AnimalPage> {
  return (await http.get<AnimalPage>(`${base}/animals`, { params: query })).data
}

export async function getAnimal(id: number): Promise<AnimalDetail> {
  return (await http.get<AnimalDetail>(`${base}/animals/${id}`)).data
}

export async function createAnimal(input: CreateAnimalInput): Promise<AnimalDetail> {
  return (await http.post<AnimalDetail>(`${base}/animals`, input)).data
}

export async function updateAnimal(id: number, input: AnimalInput): Promise<AnimalDetail> {
  return (await http.put<AnimalDetail>(`${base}/animals/${id}`, input)).data
}

export async function registerExit(id: number, input: { status: ManualExitStatus; exitDate: string }): Promise<AnimalDetail> {
  return (await http.post<AnimalDetail>(`${base}/animals/${id}/exit`, input)).data
}

export async function addWeight(id: number, input: { weighedOn: string; weightKg: number; notes: string | null }): Promise<WeightItem> {
  return (await http.post<WeightItem>(`${base}/animals/${id}/weights`, input)).data
}

export async function deleteWeight(id: number, weightId: number): Promise<void> {
  await http.delete(`${base}/animals/${id}/weights/${weightId}`)
}

/** Cabritos machos hacia la venta en pie (40 días u 8 kg). */
export async function getKidSaleCandidates(): Promise<KidSaleCandidate[]> {
  return (await http.get<KidSaleCandidate[]>(`${base}/kid-sale-candidates`)).data
}

export async function getCalfSaleCandidates(): Promise<CalfSaleCandidate[]> {
  return (await http.get<CalfSaleCandidate[]>(`${base}/calf-sale-candidates`)).data
}

// ------------------------------------------------------------------ Asistencia (solo bovinos)
export async function listAttendance(page = 1): Promise<AttendancePage> {
  return (await http.get<AttendancePage>('/herd/attendance', { params: { page } })).data
}

export async function getAttendance(id: number): Promise<AttendanceDetail> {
  return (await http.get<AttendanceDetail>(`/herd/attendance/${id}`)).data
}

export async function listMissing(): Promise<MissingAnimal[]> {
  return (await http.get<MissingAnimal[]>('/herd/attendance/missing')).data
}

export async function createAttendance(input: SaveAttendanceInput): Promise<AttendanceDetail> {
  return (await http.post<AttendanceDetail>('/herd/attendance', input)).data
}

export async function updateAttendance(id: number, input: SaveAttendanceInput): Promise<AttendanceDetail> {
  return (await http.put<AttendanceDetail>(`/herd/attendance/${id}`, input)).data
}

export async function deleteAttendance(id: number): Promise<void> {
  await http.delete(`/herd/attendance/${id}`)
}

export async function getAnimalAttendance(id: number): Promise<AnimalAttendanceItem[]> {
  return (await http.get<AnimalAttendanceItem[]>(`/herd/animals/${id}/attendance`)).data
}
