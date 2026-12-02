<script setup lang="ts">
import { computed } from 'vue'

import { UiField } from '../../../shared/components'
import type { Veterinarian } from '../types/health'

/**
 * Quién vino a la visita: uno de la lista o «Otro», que pide el nombre y se agrega a la lista al guardar.
 * `choice` es el id como texto, 'other' o ''.
 */
const props = defineProps<{ vets: Veterinarian[]; currentId?: number | null }>()
const choice = defineModel<string>('choice', { default: '' })
const otherName = defineModel<string>('otherName', { default: '' })

// Los de baja no se ofrecen, salvo el que ya tiene la visita.
const options = computed(() => [
  { value: '', label: 'Elige quién vino' },
  ...props.vets
    .filter((vet) => vet.active || vet.id === props.currentId)
    .map((vet) => ({ value: String(vet.id), label: vet.active ? vet.fullName : `${vet.fullName} (de baja)` })),
  { value: 'other', label: 'Otro (escribir nombre)' },
])
const selected = computed(() => props.vets.find((vet) => String(vet.id) === choice.value))
const hint = computed(() => (selected.value?.phone ? `Tel. ${selected.value.phone}` : undefined))
</script>

<template>
  <UiField v-model="choice" as="select" label="Veterinario *" :options="options" :hint="hint" required />
  <UiField
    v-if="choice === 'other'"
    v-model="otherName"
    label="Nombre del veterinario *"
    maxlength="120"
    placeholder="Ej. MVZ Juan Pérez"
    hint="Queda en la lista para la próxima visita."
    required
  />
</template>
