export type HealthEventType = 'vaccination' | 'deworming' | 'vitamins' | 'illness' | 'injury' | 'checkup' | 'other'

export interface SupplyTypeItem {
  id: number
  name: string
  category: string
}

export interface MedicationItem {
  id: number
  supplyTypeId: number
  supplyTypeName: string
  commercialName: string
  activeIngredient: string | null
  defaultMilkWithdrawalDays: number
  defaultMeatWithdrawalDays: number
  /** Cómo viene el envase, ej. «Frasco de 500 ml». */
  packageDescription: string | null
  /** Envases guardados en el almacén y abiertos en el lugar de trabajo. */
  inStorage: number
  inUse: number
}

export type SupplyMovementType = 'purchase' | 'take_out' | 'finished' | 'adjust_in' | 'adjust_out'

export interface SupplyMovement {
  id: number
  supplyId: number
  medicationName: string
  movementDate: string
  movementType: SupplyMovementType
  quantity: number
  unitCost: number | null
  notes: string | null
}

export interface SupplyMovementInput {
  movementDate: string
  movementType: SupplyMovementType
  quantity: number
  unitCost?: number | null
  notes?: string | null
}

export interface HealthCatalog {
  supplyTypes: SupplyTypeItem[]
  medications: MedicationItem[]
}

export interface TreatmentItem {
  id: number
  supplyId: number
  medicationName: string
  dose: string
  milkWithdrawalDays: number
  meatWithdrawalDays: number
}

export interface HealthEventItem {
  id: number
  animalId: number
  visualTag: string
  speciesId: 1 | 2
  eventDate: string
  eventType: HealthEventType
  diagnosis: string | null
  vetVisitId: number | null
  vetName: string | null
  treatments: TreatmentItem[]
  milkAllowedFrom: string | null
  meatAllowedFrom: string | null
}

export interface HealthEventPage {
  items: HealthEventItem[]
  total: number
  page: number
  pageSize: number
}

export interface VetVisitSummary {
  veterinarianId: number
  id: number
  visitDate: string
  vetName: string
  /** Importes: null si el usuario no tiene payments.view. */
  serviceFee: number | null
  medicationCost: number | null
  total: number | null
  notes: string | null
  eventCount: number
  animalCount: number
}

export interface VetVisitDetail extends VetVisitSummary {
  events: HealthEventItem[]
}

export interface ActiveWithdrawal {
  animalId: number
  visualTag: string
  speciesId: 1 | 2
  lotCode: string | null
  milkAllowedFrom: string | null
  meatAllowedFrom: string | null
}

export interface MedicationInput {
  supplyTypeId: number
  commercialName: string
  activeIngredient: string | null
  defaultMilkWithdrawalDays: number
  defaultMeatWithdrawalDays: number
  packageDescription?: string | null
}

export interface VisitAttentionInput {
  animalIds?: number[]
  allActive?: boolean
  speciesId?: 1 | 2
  eventType: HealthEventType
  diagnosis: string | null
  treatments: TreatmentInput[]
}

export interface Veterinarian {
  id: number
  fullName: string
  phone: string | null
  notes: string | null
  active: boolean
  visitCount: number
  lastVisit: string | null
}

export interface VeterinarianInput {
  fullName: string
  phone: string | null
  notes: string | null
  active: boolean
}

/** Quién vino: uno de la lista (veterinarianId) u «Otro» por nombre (vetName), que se agrega a la lista. */
export interface VetVisitInput {
  visitDate: string
  veterinarianId?: number
  vetName?: string
  serviceFee: number
  medicationCost: number
  notes: string | null
  attention?: VisitAttentionInput
}

export interface TreatmentInput {
  supplyId: number
  dose: string
  milkWithdrawalDays: number
  meatWithdrawalDays: number
}

export interface CreateEventsInput {
  animalIds?: number[]
  lotId?: number
  allActive?: boolean
  speciesId?: 1 | 2
  eventDate: string
  eventType: HealthEventType
  diagnosis: string | null
  vetVisitId: number | null
  treatments: TreatmentInput[]
}

export interface HealthEventQuery {
  animalId?: number
  lotId?: number
  visitId?: number
  type?: HealthEventType
  from?: string
  to?: string
  page?: number
  pageSize?: number
}
