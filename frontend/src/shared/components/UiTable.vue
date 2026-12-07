<script setup lang="ts" generic="T extends { id: string | number }">
import { computed, ref, watch } from 'vue'

import UiPager from './UiPager.vue'

/**
 * Tabla de datos con paginado de 20 en 20 (pageSize; 0 = sin paginado, para listas que ya vienen paginadas del servidor).
 * Al cambiar la cantidad de renglones (por un filtro) vuelve a la primera página.
 */
const props = withDefaults(
  defineProps<{ label: string; columns: { key: keyof T & string; label: string }[]; rows: T[]; selected?: string | number; pageSize?: number }>(),
  { selected: undefined, pageSize: 20 },
)

const page = ref(1)
const paged = computed(() => (props.pageSize > 0 ? props.rows.slice((page.value - 1) * props.pageSize, page.value * props.pageSize) : props.rows))
watch(
  () => props.rows.length,
  () => (page.value = 1),
)
</script>
<template>
  <div class="ui-table">
  <div class="table-wrap" tabindex="0" role="region" :aria-label="label">
    <table><thead><tr><th v-for="column in columns" :key="column.key" scope="col">{{ column.label }}</th></tr></thead>
      <tbody><tr v-for="row in paged" :key="row.id" :class="{ selected: row.id === selected }"><td v-for="column in columns" :key="column.key"><slot :name="`cell-${column.key}`" :row="row" :value="row[column.key]">{{ row[column.key] }}</slot></td></tr></tbody>
    </table>
  </div>
  <UiPager v-if="pageSize > 0" v-model="page" :total="rows.length" :page-size="pageSize" :label="`Páginas de ${label}`" />
  </div>
</template>
