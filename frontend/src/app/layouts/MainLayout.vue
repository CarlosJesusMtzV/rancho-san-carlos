<script setup lang="ts">
import { computed, onBeforeUnmount, ref, watch } from 'vue'
import { RouterLink, RouterView, useRouter } from 'vue-router'

import { can, logout, session } from '../../shared/auth/session'
import { UiButton, UiHeader, UiShell, UiSidebar, UiToggle } from '../../shared/components'
import type { NavigationItem } from '../../shared/components/navigation'
import { useTheme } from '../../shared/composables/useTheme'
import { lastWebOrderEvent, startPanelWebOrders, stopPanelWebOrders, type WebOrderEvent } from '../../shared/realtime/panelWebOrders'
import { canVisit } from '../access'
import { headerNavigation, mainLayoutConfig, sidebarNavigation } from './mainLayout.config'

const { dark } = useTheme()
const router = useRouter()

// El menú solo muestra lo que el rol permite abrir; un grupo sin enlaces desaparece.
function allowed(items: NavigationItem[]): NavigationItem[] {
  return items.flatMap<NavigationItem>((item) => {
    if ('children' in item) {
      const children = item.children.filter((child) => typeof child.to === 'string' && canVisit(child.to))
      return children.length ? [{ ...item, children }] : []
    }
    return typeof item.to === 'string' && canVisit(item.to) ? [item] : []
  })
}
const sidebarItems = computed(() => allowed(sidebarNavigation))
const headerItems = computed(() => allowed(headerNavigation))
const roleNames = computed(() => session.value?.roles.map((role) => role.name).join(', ') ?? '')

// Pedidos de la página en vivo: quien vende queso ve un aviso al llegar uno nuevo, esté en la pantalla que esté.
watch(
  () => session.value?.id,
  () => {
    if (session.value && can('sales.cheese')) void startPanelWebOrders()
    else void stopPanelWebOrders()
  },
  { immediate: true },
)
const notice = ref<WebOrderEvent | null>(null)
let noticeTimer: ReturnType<typeof setTimeout> | undefined
watch(lastWebOrderEvent, (event) => {
  if (event?.kind !== 'created') return
  notice.value = event
  clearTimeout(noticeTimer)
  noticeTimer = setTimeout(() => (notice.value = null), 20000)
})
onBeforeUnmount(() => clearTimeout(noticeTimer))
const kg = (value: number) => `${value.toLocaleString('es-MX', { maximumFractionDigits: 3 })} kg`

async function signOut(): Promise<void> {
  await stopPanelWebOrders()
  await logout()
  await router.push({ name: 'login' })
}
</script>

<template>
  <UiShell :show-header="mainLayoutConfig.showHeader" :show-sidebar="mainLayoutConfig.showSidebar">
    <template #header>
      <UiHeader v-bind="mainLayoutConfig.header" :items="headerItems">
        <UiToggle v-model="dark" type="switch" label="Modo oscuro" class="theme" />
      </UiHeader>
    </template>
    <template #sidebar>
      <UiSidebar v-bind="mainLayoutConfig.sidebar" :items="sidebarItems">
        <div v-if="session" class="session-box">
          <p class="session-name"><strong>{{ session.fullName }}</strong></p>
          <p class="session-roles">{{ roleNames }}</p>
          <RouterLink class="panel-link" :to="{ name: 'account' }">Mi cuenta</RouterLink>
          <UiButton variant="secondary" @click="signOut">Cerrar sesión</UiButton>
        </div>
        <UiToggle v-if="!mainLayoutConfig.showHeader" v-model="dark" type="switch" label="Modo oscuro" />
      </UiSidebar>
    </template>
    <RouterView />
    <div v-if="notice" class="live-notice" role="status" aria-live="polite">
      <p><strong>Nuevo pedido de la página</strong><br />{{ notice.folio }} · {{ notice.customerName }} · {{ kg(notice.totalKg) }}</p>
      <div class="live-notice-actions">
        <RouterLink class="btn" :to="{ name: 'web-orders' }" @click="notice = null">Ver pedidos</RouterLink>
        <button type="button" class="live-notice-close" aria-label="Cerrar aviso" @click="notice = null">×</button>
      </div>
    </div>
    <template #footer>
      <span>Rancho San Carlos y La Cremería San Carlos · Castaños, Coahuila</span>
      <span>Proyecto académico TecNM Campus Monclova</span>
    </template>
  </UiShell>
</template>

<style scoped>
.session-box { display: grid; gap: 6px; justify-items: start; padding: 12px 0; margin-top: 12px; border-top: 1px solid var(--color-border-light); min-width: 0; }
.session-name, .session-roles { margin: 0; overflow-wrap: anywhere; }
.session-roles { font-size: 14px; opacity: 0.8; }
.live-notice {
  position: fixed; right: 16px; bottom: 16px; z-index: 50; display: grid; gap: 10px; max-width: min(360px, calc(100vw - 32px));
  padding: 14px 16px; border-radius: 14px; border: 1px solid var(--color-border); border-left: 5px solid var(--brand-ocre);
  background: var(--color-surface-white); color: var(--color-text-primary); box-shadow: 0 8px 24px rgb(0 0 0 / 0.18);
}
.live-notice p { margin: 0; overflow-wrap: anywhere; }
.live-notice-actions { display: flex; align-items: center; justify-content: space-between; gap: 8px; }
.live-notice-close { border: 0; background: transparent; color: inherit; font-size: 1.4rem; line-height: 1; cursor: pointer; padding: 4px 8px; }
</style>
