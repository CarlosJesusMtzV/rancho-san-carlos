<script setup lang="ts">
import { ref, useId, watch } from 'vue'

/**
 * Tarjeta que se abre y se cierra. Con `storageKey` recuerda en este navegador si quedó abierta.
 * El encabezado muestra el título, un resumen corto (visible aun cerrada) y una flecha.
 */
const props = withDefaults(defineProps<{ title: string; summary?: string; defaultOpen?: boolean; storageKey?: string; tone?: 'default' | 'cheese' | 'goat' | 'cattle' }>(), {
  defaultOpen: true,
  tone: 'default',
})

const id = useId()

function initial(): boolean {
  if (!props.storageKey) return props.defaultOpen
  try {
    const saved = localStorage.getItem(`rsc-abierto:${props.storageKey}`)
    return saved === null ? props.defaultOpen : saved === '1'
  } catch {
    return props.defaultOpen
  }
}

const open = ref(initial())
watch(open, (value) => {
  if (!props.storageKey) return
  try {
    localStorage.setItem(`rsc-abierto:${props.storageKey}`, value ? '1' : '0')
  } catch {
    // Sin almacenamiento: solo dura mientras la página está abierta.
  }
})
</script>

<template>
  <section class="ui-collapse" :class="[`ui-collapse--${tone}`, { 'is-open': open }]">
    <header class="ui-collapse-head">
      <button type="button" class="ui-collapse-toggle" :aria-expanded="open" :aria-controls="id" @click="open = !open">
        <span class="ui-collapse-titles">
          <span class="ui-collapse-title">{{ title }}</span>
          <span v-if="summary" class="ui-collapse-summary">{{ summary }}</span>
        </span>
        <svg class="ui-collapse-chevron" viewBox="0 0 20 20" width="20" height="20" aria-hidden="true">
          <path d="M5 7.5 10 12.5 15 7.5" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" />
        </svg>
      </button>
      <div v-if="$slots.actions" class="ui-collapse-actions"><slot name="actions" /></div>
    </header>
    <div v-show="open" :id="id" class="ui-collapse-body"><slot /></div>
  </section>
</template>

<style scoped>
.ui-collapse {
  background: var(--color-surface-white);
  border: 1px solid var(--color-border);
  border-radius: 14px;
  box-shadow: 0 1px 2px rgb(0 0 0 / 0.04);
  overflow: hidden;
  min-width: 0;
}
.ui-collapse--cheese { border-top: 3px solid var(--brand-ocre); }
.ui-collapse--goat { border-top: 3px solid var(--brand-mezquite); }
.ui-collapse--cattle { border-top: 3px solid var(--brand-terracota); }
.ui-collapse-head { display: flex; align-items: center; gap: 8px; padding-right: 12px; }
.ui-collapse-toggle {
  flex: 1;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  min-height: 56px;
  padding: 14px 18px;
  border: 0;
  background: transparent;
  color: var(--color-text-primary);
  text-align: left;
  font: inherit;
  cursor: pointer;
}
.ui-collapse-toggle:focus-visible { outline: 2px solid var(--color-border-focus); outline-offset: -4px; border-radius: 12px; }
.ui-collapse-titles { display: grid; gap: 2px; min-width: 0; }
.ui-collapse-title { font-weight: 700; font-size: 1.02rem; }
.ui-collapse-summary { font-size: 0.86rem; color: var(--color-text-secondary); }
.ui-collapse-chevron { flex: none; color: var(--color-text-secondary); transition: transform 0.2s ease; transform: rotate(-90deg); }
.is-open .ui-collapse-chevron { transform: rotate(0deg); }
.ui-collapse-actions { display: flex; flex-wrap: wrap; gap: 6px; }
.ui-collapse-body { padding: 0 18px 18px; }
@media (prefers-reduced-motion: reduce) { .ui-collapse-chevron { transition: none; } }
</style>
