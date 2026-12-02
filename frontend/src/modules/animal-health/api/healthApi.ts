import { http } from '../../../shared/api/http'
import type {
  ActiveWithdrawal,
  CreateEventsInput,
  HealthCatalog,
  HealthEventItem,
  HealthEventPage,
  HealthEventQuery,
  MedicationInput,
  MedicationItem,
  SupplyMovement,
  SupplyMovementInput,
  Veterinarian,
  VeterinarianInput,
  VetVisitDetail,
  VetVisitInput,
  VetVisitSummary,
} from '../types/health'

const base = '/animal-health'

export async function getHealthCatalog(): Promise<HealthCatalog> {
  return (await http.get<HealthCatalog>(`${base}/catalog`)).data
}

export async function createMedication(input: MedicationInput): Promise<MedicationItem> {
  return (await http.post<MedicationItem>(`${base}/medications`, input)).data
}

export async function updateMedication(id: number, input: MedicationInput): Promise<MedicationItem> {
  return (await http.put<MedicationItem>(`${base}/medications/${id}`, input)).data
}

/** Movimientos del almacén de medicamentos (envases). */
export async function listStorageMovements(medicationId?: number): Promise<SupplyMovement[]> {
  return (await http.get<SupplyMovement[]>(`${base}/storage-movements`, { params: { medicationId } })).data
}

export async function createStorageMovement(medicationId: number, input: SupplyMovementInput): Promise<SupplyMovement> {
  return (await http.post<SupplyMovement>(`${base}/medications/${medicationId}/movements`, input)).data
}

export async function deleteStorageMovement(id: number): Promise<void> {
  await http.delete(`${base}/storage-movements/${id}`)
}

export async function listVisits(range: { from?: string; to?: string } = {}): Promise<VetVisitSummary[]> {
  return (await http.get<VetVisitSummary[]>(`${base}/visits`, { params: range })).data
}

export async function getVisit(id: number): Promise<VetVisitDetail> {
  return (await http.get<VetVisitDetail>(`${base}/visits/${id}`)).data
}

export async function createVisit(input: VetVisitInput): Promise<VetVisitDetail> {
  return (await http.post<VetVisitDetail>(`${base}/visits`, input)).data
}

export async function updateVisit(id: number, input: VetVisitInput): Promise<VetVisitDetail> {
  return (await http.put<VetVisitDetail>(`${base}/visits/${id}`, input)).data
}

export async function listEvents(query: HealthEventQuery): Promise<HealthEventPage> {
  return (await http.get<HealthEventPage>(`${base}/events`, { params: query })).data
}

export async function createEvents(input: CreateEventsInput): Promise<{ created: number; events: HealthEventItem[] }> {
  return (await http.post<{ created: number; events: HealthEventItem[] }>(`${base}/events`, input)).data
}

export async function deleteEvent(id: number): Promise<void> {
  await http.delete(`${base}/events/${id}`)
}

export async function listWithdrawals(): Promise<ActiveWithdrawal[]> {
  return (await http.get<ActiveWithdrawal[]>(`${base}/withdrawals`)).data
}


export async function listVeterinarians(all = false): Promise<Veterinarian[]> {
  return (await http.get<Veterinarian[]>(`${base}/veterinarians`, { params: { all: all || undefined } })).data
}

export async function createVeterinarian(input: VeterinarianInput): Promise<Veterinarian> {
  return (await http.post<Veterinarian>(`${base}/veterinarians`, input)).data
}

export async function updateVeterinarian(id: number, input: VeterinarianInput): Promise<Veterinarian> {
  return (await http.put<Veterinarian>(`${base}/veterinarians/${id}`, input)).data
}
