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
  before: string | null
  after: string | null
}

export interface AuditItem {
  id: number
  changedAt: string
  table: string
  tableLabel: string
  recordId: number | null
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
  page?: number
}
