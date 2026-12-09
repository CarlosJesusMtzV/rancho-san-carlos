import type { RouteRecordRaw } from 'vue-router'

// Rutas hijas de /panel.
export const herdRoutes: RouteRecordRaw[] = [
  { path: 'hato', name: 'herd', component: () => import('./views/HerdListView.vue'), meta: { title: 'Hato' } },
  { path: 'hato/nuevo', name: 'herd-new', component: () => import('./views/AnimalFormView.vue'), meta: { title: 'Registrar animal' } },
  { path: 'hato/catalogos', name: 'herd-catalog', component: () => import('./views/HerdCatalogView.vue'), meta: { title: 'Razas y situaciones' } },
  { path: 'hato/cabritos', name: 'herd-kids', component: () => import('./views/KidSaleView.vue'), meta: { title: 'Cabritos para venta' } },
  { path: 'hato/asistencia', name: 'herd-attendance', component: () => import('./views/AttendanceListView.vue'), meta: { title: 'Asistencia' } },
  {
    path: 'hato/asistencia/nueva',
    name: 'herd-attendance-new',
    component: () => import('./views/AttendanceFormView.vue'),
    meta: { title: 'Pasar lista' },
  },
  {
    path: 'hato/asistencia/:id(\\d+)',
    name: 'herd-attendance-check',
    component: () => import('./views/AttendanceFormView.vue'),
    meta: { title: 'Pase de lista' },
  },
  { path: 'hato/becerros', name: 'herd-calves', component: () => import('./views/CalfSaleView.vue'), meta: { title: 'Becerros para venta' } },
  { path: 'hato/:id(\\d+)', name: 'herd-animal', component: () => import('./views/AnimalDetailView.vue'), meta: { title: 'Ficha del animal' } },
  {
    path: 'hato/:id(\\d+)/editar',
    name: 'herd-edit',
    component: () => import('./views/AnimalFormView.vue'),
    meta: { title: 'Editar animal' },
  },
]
