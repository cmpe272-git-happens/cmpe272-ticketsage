/** What each role sees: its home page and its menu. */

import type { Role } from '../api/types'

export interface NavItem {
  to: string
  label: string
}

const myTickets: NavItem = { to: '/tickets', label: 'My tickets' }
const newTicket: NavItem = { to: '/tickets/new', label: 'New ticket' }
const queue: NavItem = { to: '/queue', label: 'Queue' }
const dashboard: NavItem = { to: '/dashboard', label: 'Dashboard' }
const auditLog: NavItem = { to: '/audit', label: 'Audit log' }
const approvals: NavItem = { to: '/approvals', label: 'Approvals' }

export const NAV_ITEMS: Record<Role, NavItem[]> = {
  employee: [myTickets, newTicket],
  agent: [queue, myTickets, newTicket],
  admin: [dashboard, approvals, queue, auditLog, myTickets, newTicket],
}

export function homePath(role: Role): string {
  return NAV_ITEMS[role][0].to
}
