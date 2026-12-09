export type SpeciesId = 1 | 2
export type Sex = 'M' | 'F'
export type LifecycleStatus = 'active' | 'sold' | 'slaughtered' | 'dead' | 'culled'
export type ManualExitStatus = 'sold' | 'dead' | 'culled'
export type Origin = 'born_on_ranch' | 'purchased'
export type StatusFilter = 'active' | 'inactive' | 'all'

export interface SpeciesItem {
  id: SpeciesId
  name: string
  productionPurpose: string
}

export interface BreedItem {
  id: number
  speciesId: SpeciesId
  name: string
  purpose: string | null
}

export interface LotItem {
  id: number
  speciesId: SpeciesId
  code: string
  description: string | null
  activeAnimals: number
}

export interface HerdCatalog {
  species: SpeciesItem[]
  breeds: BreedItem[]
  lots: LotItem[]
}

export interface AnimalSummary {
  id: number
  visualTag: string
  officialTag: string | null
  name: string | null
  speciesId: SpeciesId
  speciesName: string
  breedName: string
  lotId: number | null
  lotCode: string | null
  sex: Sex
  isSire: boolean
  birthDate: string | null
  ageMonths: number | null
  productionStage: string | null
  lifecycleStatus: LifecycleStatus
  lastWeightKg: number | null
  lastWeighedOn: string | null
}

export interface AnimalPage {
  items: AnimalSummary[]
  total: number
  page: number
  pageSize: number
}

export interface AnimalRef {
  id: number
  visualTag: string
}

export interface WeightItem {
  id: number
  weighedOn: string
  weightKg: number
  notes: string | null
}

export interface AnimalDetail extends AnimalSummary {
  markings: string | null
  breedId: number
  origin: Origin
  birthWeightKg: number | null
  exitDate: string | null
  geneticsNotes: string | null
  sire: AnimalRef | null
  dam: AnimalRef | null
  weights: WeightItem[]
}

export interface CalfSaleCandidate {
  animalId: number
  visualTag: string
  officialTag: string | null
  sex: Sex
  lotCode: string | null
  birthDate: string
  ageMonths: number
  lastWeightKg: number | null
  lastWeighedOn: string | null
  meatAllowedFrom: string | null
  reachedSaleTarget: boolean
}

export interface AnimalQuery {
  speciesId?: SpeciesId
  lotId?: number
  sex?: Sex
  status?: StatusFilter
  search?: string
  sire?: boolean
  page?: number
  pageSize?: number
}

export interface AnimalInput {
  visualTag: string
  officialTag: string | null
  name: string | null
  markings: string | null
  isSire: boolean
  breedId: number
  lotId: number | null
  sex: Sex
  birthDate: string | null
  productionStage: string | null
  origin: Origin
  birthWeightKg: number | null
  sireId: number | null
  damId: number | null
  geneticsNotes: string | null
}

export interface CreateAnimalInput extends AnimalInput {
  speciesId: SpeciesId
}

/** Cabrito macho hacia la venta en pie. lastWeightKg es el último pesaje o el peso al nacer. */
export interface KidSaleCandidate {
  animalId: number
  visualTag: string
  name: string | null
  breedName: string
  damTag: string | null
  birthDate: string
  ageDays: number
  lastWeightKg: number | null
  lastWeighedOn: string | null
  meatAllowedFrom: string | null
  reachedSaleTarget: boolean
}

// ------------------------------------------------------------------ Asistencia (solo bovinos)
export interface AttendanceSummary {
  id: number
  checkDate: string
  feed: string | null
  notes: string | null
  present: number
  absent: number
}

export interface AttendancePage {
  total: number
  page: number
  pageSize: number
  items: AttendanceSummary[]
}

export interface AttendanceAnimal {
  animalId: number
  visualTag: string
  name: string | null
  markings: string | null
  present: boolean
  /** Sigue en el hato (activo). */
  active: boolean
}

export interface AttendanceDetail extends AttendanceSummary {
  animals: AttendanceAnimal[]
}

export interface MissingAnimal {
  animalId: number
  visualTag: string
  name: string | null
  /** Pases de lista seguidos en los que ha faltado. */
  absences: number
  lastSeen: string | null
}

export interface AnimalAttendanceItem {
  checkId: number
  checkDate: string
  present: boolean
}

export interface SaveAttendanceInput {
  checkDate: string
  feed: string | null
  notes: string | null
  animals: { animalId: number; present: boolean }[]
}
