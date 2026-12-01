import type { HealthEventType } from '../types/health'

export const eventTypeLabels: Record<HealthEventType, string> = {
  vaccination: 'Vacunación',
  deworming: 'Desparasitación o baño',
  vitamins: 'Vitaminas',
  illness: 'Enfermedad',
  injury: 'Lesión',
  checkup: 'Revisión',
  other: 'Otro',
}

export const eventTypeOptions = Object.entries(eventTypeLabels).map(([value, label]) => ({ value, label }))

/** Tipos que exigen al menos un medicamento (igual que la regla S5 del backend). */
export const typesRequiringTreatment: HealthEventType[] = ['vaccination', 'deworming', 'vitamins']
