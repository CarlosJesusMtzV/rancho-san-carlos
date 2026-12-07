<script setup lang="ts">
import { computed } from 'vue'

import UiButton from './UiButton.vue'

/** Paginado de una tabla: «Anterior · Página X de Y · Siguiente» y qué resultados se ven. Se oculta con una sola página. */
const props = withDefaults(defineProps<{ total: number; pageSize?: number; label?: string }>(), { pageSize: 20, label: 'Páginas' })
const page = defineModel<number>({ default: 1 })

const pages = computed(() => Math.max(1, Math.ceil(props.total / props.pageSize)))
const first = computed(() => (props.total === 0 ? 0 : (page.value - 1) * props.pageSize + 1))
const last = computed(() => Math.min(props.total, page.value * props.pageSize))
const number = (value: number) => value.toLocaleString('es-MX')
</script>

<template>
  <nav v-if="pages > 1" class="panel-pager" :aria-label="label">
    <UiButton variant="secondary" :disabled="page <= 1" @click="page = page - 1">Anterior</UiButton>
    <span>Página {{ page }} de {{ pages }} <span class="ui-pager-range">· {{ number(first) }}–{{ number(last) }} de {{ number(total) }}</span></span>
    <UiButton variant="secondary" :disabled="page >= pages" @click="page = page + 1">Siguiente</UiButton>
  </nav>
</template>

<style scoped>
.ui-pager-range { color: var(--color-text-secondary); font-size: 0.9em; }
</style>
