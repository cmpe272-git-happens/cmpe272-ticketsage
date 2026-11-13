/**
 * Request and response shapes for the TicketSage REST API.
 *
 * Field names follow the table design in docs/PLAN.md (snake_case, as FastAPI returns them).
 * Keep this file in sync with docs/api.md once the backend contract is published.
 */

export type Role = 'employee' | 'agent' | 'admin'

export interface User {
  id: number
  name: string
  email: string
  role: Role
  group_id: number | null
}

export interface LoginRequest {
  email: string
  password: string
}

export interface LoginResponse {
  access_token: string
  token_type: 'bearer'
  user: User
}

export type TicketType = 'incident' | 'request'

export type TicketStatus = 'new' | 'assigned' | 'in_progress' | 'resolved' | 'closed' | 'escalated'

export type TicketPriority = 'low' | 'medium' | 'high' | 'critical'

export type TicketCategory =
  | 'access'
  | 'software'
  | 'hardware'
  | 'network'
  | 'email'
  | 'cloud'
  | 'security'
  | 'other'

export interface Ticket {
  id: number
  number: string
  type: TicketType
  title: string
  description: string
  /** null until the requester picks one or AI triage fills it in. */
  category: TicketCategory | null
  /** null until the requester picks one or AI triage fills it in. */
  priority: TicketPriority | null
  status: TicketStatus
  requester_id: number
  assignee_id: number | null
  group_id: number | null
  sla_due_at: string | null
  created_at: string
  resolved_at: string | null
  closed_at: string | null
}

export interface TicketCreate {
  type: TicketType
  title: string
  description: string
  category: TicketCategory | null
  priority: TicketPriority | null
}
