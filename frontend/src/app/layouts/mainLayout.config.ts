import type { BrandOptions, NavigationItem } from '../../shared/components/navigation'

// Cambiar estas opciones por aplicación. Header y sidebar son independientes.
export const mainLayoutConfig = {
  showHeader: false,
  showSidebar: true,
  header: { title: 'San Carlos', subtitle: 'Ganadería y quesería', showTitle: true, showLogo: true } satisfies BrandOptions,
  sidebar: { title: 'San Carlos', subtitle: 'Ganadería y quesería', showTitle: true, showLogo: true } satisfies BrandOptions,
}

// Agregar aquí cada módulo cuando su ruta exista; no enlazar vistas pendientes.
export const headerNavigation: NavigationItem[] = [
  { label: 'Panel', to: '/panel' },
  { label: 'Hato', to: '/panel/hato' },
  { label: 'Sanidad', to: '/panel/sanidad' },
  { label: 'Reproducción', to: '/panel/reproduccion' },
  { label: 'Ordeña', to: '/panel/ordena' },
  { label: 'Quesería', to: '/panel/queseria' },
  { label: 'Matanza', to: '/panel/matanza' },
  { label: 'Ventas', to: '/panel/ventas' },
  { label: 'Sitio público', to: '/' },
]

export const sidebarNavigation: NavigationItem[] = [
  { label: 'Panel', to: '/panel' },
  {
    label: 'Hato',
    children: [
      { label: 'Animales', to: '/panel/hato' },
      { label: 'Asistencia', to: '/panel/hato/asistencia' },
      { label: 'Becerros para venta', to: '/panel/hato/becerros' },
      { label: 'Cabritos para venta', to: '/panel/hato/cabritos' },
      { label: 'Razas y situaciones', to: '/panel/hato/catalogos' },
    ],
  },
  {
    label: 'Sanidad',
    children: [
      { label: 'Resumen y retiros', to: '/panel/sanidad' },
      { label: 'Registrar evento', to: '/panel/sanidad/eventos/nuevo' },
      { label: 'Registrar visita', to: '/panel/sanidad/visitas/nueva' },
      { label: 'Visitas del veterinario', to: '/panel/sanidad/visitas' },
      { label: 'Veterinarios', to: '/panel/sanidad/veterinarios' },
      { label: 'Historial', to: '/panel/sanidad/historial' },
      { label: 'Medicamentos y almacén', to: '/panel/sanidad/medicamentos' },
    ],
  },
  {
    label: 'Reproducción',
    children: [
      { label: 'Partos', to: '/panel/reproduccion' },
      { label: 'Registrar parto', to: '/panel/reproduccion/partos/nuevo' },
    ],
  },
  { label: 'Ordeña', to: '/panel/ordena' },
  {
    label: 'Quesería',
    children: [
      { label: 'Existencias', to: '/panel/queseria' },
      { label: 'Registrar tanda', to: '/panel/queseria/tandas/nueva' },
      { label: 'Compras de leche', to: '/panel/queseria/leche' },
      { label: 'Comprar asadero', to: '/panel/queseria/compras/nueva' },
      { label: 'Historial', to: '/panel/queseria/historial' },
    ],
  },
  { label: 'Matanza de cabritos', to: '/panel/matanza' },
  {
    label: 'Ventas',
    children: [
      { label: 'Pedidos', to: '/panel/ventas' },
      { label: 'Pedidos de la página', to: '/panel/ventas/pedidos-web' },
      { label: 'Nueva venta', to: '/panel/ventas/nueva' },
      { label: 'Clientes', to: '/panel/ventas/clientes' },
    ],
  },
  { label: 'Usuarios', to: '/panel/usuarios' },
  { label: 'Bitácora', to: '/panel/usuarios/bitacora' },
  { label: 'Sitio público', to: '/' },
]
