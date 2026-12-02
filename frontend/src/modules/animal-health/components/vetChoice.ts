/** Convierte la elección del VetPicker en lo que pide la API, o un mensaje si falta. */
export function vetPayload(choice: string, otherName: string): { veterinarianId: number } | { vetName: string } | string {
  if (choice === 'other') return otherName.trim() ? { vetName: otherName.trim() } : 'Escribe el nombre del veterinario que vino.'
  return choice ? { veterinarianId: Number(choice) } : 'Elige el veterinario que vino.'
}
