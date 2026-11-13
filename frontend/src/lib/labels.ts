/** Display text for API enum values, plus date formatting. */

import type { Role, TicketCategory, TicketPriority, TicketStatus, TicketType } from '../api/types'

export const ROLE_LABELS: Record<Role, string> = {
  employee: 'Employee',
  agent: 'Support agent',
  admin: 'Admin',
}

export const TYPE_LABELS: Record<TicketType, string> = {
  incident: 'Incident',
  request: 'Service request',
}

export const STATUS_LABELS: Record<TicketStatus, string> = {
  new: 'New',
  assigned: 'Assigned',
  in_progress: 'In progress',
  resolved: 'Resolved',
  closed: 'Closed',
  escalated: 'Escalated',
}

export const PRIORITY_LABELS: Record<TicketPriority, string> = {
  low: 'Low',
  medium: 'Medium',
  high: 'High',
  critical: 'Critical',
}

export const CATEGORY_LABELS: Record<TicketCategory, string> = {
  access: 'Account & access',
  software: 'Software & apps',
  hardware: 'Laptop & devices',
  network: 'Network & VPN',
  email: 'Email & calendar',
  cloud: 'Cloud resources',
  security: 'Security & lost devices',
  other: 'Other',
}

const dateFormat = new Intl.DateTimeFormat('en-US', { dateStyle: 'medium', timeStyle: 'short' })

export function formatDateTime(iso: string): string {
  return dateFormat.format(new Date(iso))
}
