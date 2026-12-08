import type { SessionRole } from '../../../shared/auth/session'

export interface UserItem {
  id: number
  username: string
  fullName: string
  email: string | null
  roles: SessionRole[]
  active: boolean
  mustChangePassword: boolean
  lastLoginAt: string | null
  lockedUntil: string | null
}

export interface UserInput {
  username?: string
  fullName: string
  email: string | null
  roleCodes: string[]
  active?: boolean
  password?: string
}

/** Bitácora de cambios (audit_log). */
export type AuditAction = 'insert' | 'update' | 'delete' | 'restore'

export interface AuditChange {
  field: string
  /** Nombre del campo en español. */
  label: string
  /** Valores ya formateados: unidad, fecha legible o el nombre del registro al que apunta. */
  before: string | null
  after: string | null
}

export interface AuditItem {
  id: number
  changedAt: string
  table: string
  tableLabel: string
  recordId: number | null
  /** Nombre del registro (arete, folio, producto…) o sus referencias principales. */
  description: string | null
  /** Frase para movimientos de la cuenta (entrar, contraseña equivocada); entonces no trae campos. */
  summary: string | null
  action: AuditAction
  userId: number | null
  userName: string
  changes: AuditChange[]
}

export interface AuditPage {
  total: number
  page: number
  pageSize: number
  items: AuditItem[]
  tables: { name: string; label: string }[]
}

export interface AuditFilter {
  table?: string
  action?: string
  userId?: number
  recordId?: number
  from?: string
  to?: string
  /** Incluir las entradas al sistema (por omisión se ocultan). */
  logins?: boolean
  page?: number
}
