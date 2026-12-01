export interface OffspringItem {
  animalId: number
  visualTag: string
  sex: 'M' | 'F'
  birthWeightKg: number | null
}

export interface BirthItem {
  id: number
  damId: number
  damTag: string
  speciesId: 1 | 2
  sireId: number | null
  sireTag: string | null
  sireName: string | null
  birthDate: string
  offspringCount: number
  stillbornCount: number
  complications: string | null
  offspring: OffspringItem[]
}

export interface OffspringInput {
  visualTag: string
  officialTag: string | null
  sex: 'M' | 'F'
  birthWeightKg: number | null
  breedId: number | null
  lotId: number | null
}
