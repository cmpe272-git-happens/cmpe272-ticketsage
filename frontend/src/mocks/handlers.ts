/**
 * Mock versions of the backend endpoints, used by `npm run dev` (in the browser) and by tests.
 * Each handler answers with the same shape and status codes the FastAPI backend will use.
 */

import { delay, http, HttpResponse } from 'msw'

import type { LoginRequest, TicketCreate, User } from '../api/types'
import { API_BASE_URL } from '../config'
import { db } from './db'

const TICKET_TYPES = ['incident', 'request']
const CATEGORIES = ['access', 'software', 'hardware', 'network', 'email', 'cloud', 'security', 'other']
const PRIORITIES = ['low', 'medium', 'high', 'critical']

function url(path: string): string {
  return `${API_BASE_URL}${path}`
}

function currentUser(request: Request): User | null {
  const header = request.headers.get('Authorization') ?? ''
  return header.startsWith('Bearer ') ? db.userForToken(header.slice('Bearer '.length)) : null
}

function notAuthenticated() {
  return HttpResponse.json({ detail: 'Not authenticated' }, { status: 401 })
}

/** Mirrors FastAPI's 422 body: {"detail": [{"loc": [...], "msg": "...", "type": "..."}]}. */
function validationError(field: string, msg: string) {
  return HttpResponse.json(
    { detail: [{ loc: ['body', field], msg, type: 'value_error' }] },
    { status: 422 },
  )
}

function validateTicket(body: Partial<TicketCreate>) {
  if (!body.type || !TICKET_TYPES.includes(body.type)) {
    return validationError('type', "Input should be 'incident' or 'request'")
  }
  if (typeof body.title !== 'string' || body.title.trim().length < 5) {
    return validationError('title', 'Title should have at least 5 characters')
  }
  if (typeof body.description !== 'string' || body.description.trim().length < 10) {
    return validationError('description', 'Description should have at least 10 characters')
  }
  if (body.category != null && !CATEGORIES.includes(body.category)) {
    return validationError('category', 'Unknown category')
  }
  if (body.priority != null && !PRIORITIES.includes(body.priority)) {
    return validationError('priority', 'Unknown priority')
  }
  return null
}

export const handlers = [
  http.post(url('/auth/login'), async ({ request }) => {
    await delay()
    const body = (await request.json().catch(() => ({}))) as Partial<LoginRequest>
    const user = db.authenticate(body.email, body.password)
    if (!user) {
      return HttpResponse.json({ detail: 'Incorrect email or password' }, { status: 401 })
    }
    return HttpResponse.json({ access_token: db.tokenFor(user), token_type: 'bearer', user })
  }),

  http.get(url('/auth/me'), async ({ request }) => {
    await delay()
    const user = currentUser(request)
    return user ? HttpResponse.json(user) : notAuthenticated()
  }),

  http.get(url('/tickets'), async ({ request }) => {
    await delay()
    const user = currentUser(request)
    if (!user) return notAuthenticated()
    const mine = new URL(request.url).searchParams.get('mine') === 'true'
    return HttpResponse.json(db.ticketsFor(user, { mine }))
  }),

  http.post(url('/tickets'), async ({ request }) => {
    await delay()
    const user = currentUser(request)
    if (!user) return notAuthenticated()
    const body = (await request.json().catch(() => ({}))) as Partial<TicketCreate>
    const invalid = validateTicket(body)
    if (invalid) return invalid
    const ticket = db.createTicket(
      {
        type: body.type!,
        title: body.title!.trim(),
        description: body.description!.trim(),
        category: body.category ?? null,
        priority: body.priority ?? null,
      },
      user,
    )
    return HttpResponse.json(ticket, { status: 201 })
  }),

  http.get(url('/tickets/:id'), async ({ request, params }) => {
    await delay()
    const user = currentUser(request)
    if (!user) return notAuthenticated()
    const ticket = db.findTicket(Number(params.id))
    if (!ticket || (user.role === 'employee' && ticket.requester_id !== user.id)) {
      return HttpResponse.json({ detail: 'Ticket not found' }, { status: 404 })
    }
    return HttpResponse.json(ticket)
  }),
]
