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
  damName: string | null
  damBreedName: string | null
}

/** Filtros de la lista de partos: madre exacta, búsqueda por arete o nombre de la madre, especie, raza y fechas. */
export interface BirthQuery {
  damId?: number
  q?: string
  speciesId?: 1 | 2
  breedId?: number
  from?: string
  to?: string
}

export interface OffspringInput {
  visualTag: string
  officialTag: string | null
  sex: 'M' | 'F'
  birthWeightKg: number | null
  breedId: number | null
  lotId: number | null
}
