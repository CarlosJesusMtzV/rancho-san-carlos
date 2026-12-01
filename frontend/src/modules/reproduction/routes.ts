import type { RouteRecordRaw } from 'vue-router'

// Rutas hijas de /panel. Sin empadre ni diagnóstico de preñez: Reproducción son los partos.
export const reproductionRoutes: RouteRecordRaw[] = [
  { path: 'reproduccion', name: 'reproduction', component: () => import('./views/ReproductionHistoryView.vue'), meta: { title: 'Partos' } },
  { path: 'reproduccion/partos/nuevo', name: 'birth-new', component: () => import('./views/BirthFormView.vue'), meta: { title: 'Registrar parto' } },
  { path: 'reproduccion/historial', redirect: (to) => ({ name: 'reproduction', query: to.query }) },
]
