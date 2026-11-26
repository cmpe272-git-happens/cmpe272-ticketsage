/** Audit log endpoints for admins (backend/app/api/audit.py). */

import { apiRequest } from './client'
import type { AuditFilters, AuditPage, User } from './types'

export const auditKeys = {
  all: ['audit'] as const,
  list: (filters: AuditFilters) => ['audit', 'list', filters] as const,
  actors: ['audit', 'actors'] as const,
}

export function listAudit(filters: AuditFilters): Promise<AuditPage> {
  const params = new URLSearchParams()
  for (const [key, value] of Object.entries(filters)) {
    if (value !== undefined && value !== '') params.set(key, String(value))
  }
  const query = params.toString()
  return apiRequest<AuditPage>(`/audit${query ? `?${query}` : ''}`)
}

/** People who appear in the audit log, for the "person" filter. */
export function listAuditActors(): Promise<User[]> {
  return apiRequest<User[]>('/audit/actors')
}
