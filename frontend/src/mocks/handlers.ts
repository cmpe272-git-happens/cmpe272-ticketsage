/**
 * Mock versions of the backend endpoints, used by `npm run dev` (in the browser) and by tests.
 * Each handler answers with the same shape and status codes as the FastAPI backend
 * (docs/api.md, docs/ai-api.md).
 */

import { delay, http, HttpResponse } from 'msw'

import type {
  ApprovalRequest,
  AuditActorType,
  CommentCreate,
  LoginRequest,
  OverrideRequest,
  TicketCreate,
  TicketUpdate,
  User,
} from '../api/types'
import { API_BASE_URL } from '../config'
import { db, MockApiError, withAuthor, withNames } from './db'
import { selfServiceAnswer } from './kb'

const TICKET_TYPES = ['incident', 'request']
const CATEGORIES = ['access', 'software', 'hardware', 'network', 'email', 'cloud', 'security', 'other']
const PRIORITIES = ['low', 'medium', 'high', 'critical']
const STATUSES = ['new', 'assigned', 'in_progress', 'resolved', 'closed', 'escalated']

function url(path: string): string {
  return `${API_BASE_URL}${path}`
}

function currentUser(request: Request): User | null {
  const header = request.headers.get('Authorization') ?? ''
  return header.startsWith('Bearer ') ? db.userForToken(header.slice('Bearer '.length)) : null
}

/** Mirrors FastAPI's 422 body: {"detail": [{"loc": [...], "msg": "...", "type": "..."}]}. */
function validationError(field: string, msg: string) {
  return HttpResponse.json({ detail: [{ loc: ['body', field], msg, type: 'value_error' }] }, { status: 422 })
}

interface AuthedInfo {
  request: Request
  params: Record<string, string | readonly string[] | undefined>
  user: User
}

/** Adds latency, requires a bearer token and turns MockApiError into {"detail": "..."}. */
function authed(handler: (info: AuthedInfo) => Response | Promise<Response>) {
  return async ({ request, params }: { request: Request; params: AuthedInfo['params'] }) => {
    await delay()
    const user = currentUser(request)
    if (!user) return HttpResponse.json({ detail: 'Not authenticated' }, { status: 401 })
    try {
      return await handler({ request, params, user })
    } catch (error) {
      if (error instanceof MockApiError) {
        return HttpResponse.json({ detail: error.message }, { status: error.status })
      }
      throw error
    }
  }
}

async function jsonBody<T>(request: Request): Promise<Partial<T>> {
  return (await request.json().catch(() => ({}))) as Partial<T>
}

function validateTicket(body: Partial<TicketCreate>) {
  if (!body.type || !TICKET_TYPES.includes(body.type)) {
    return validationError('type', "Input should be 'incident' or 'request'")
  }
  if (typeof body.title !== 'string' || body.title.trim().length < 3) {
    return validationError('title', 'String should have at least 3 characters')
  }
  if (typeof body.description !== 'string' || body.description.trim().length < 3) {
    return validationError('description', 'String should have at least 3 characters')
  }
  return validateValues(body)
}

function validateValues(body: Partial<TicketUpdate>) {
  if (body.category != null && !CATEGORIES.includes(body.category)) {
    return validationError('category', 'Unknown category')
  }
  if (body.priority != null && !PRIORITIES.includes(body.priority)) {
    return validationError('priority', 'Unknown priority')
  }
  if (body.status != null && !STATUSES.includes(body.status)) {
    return validationError('status', 'Unknown status')
  }
  return null
}

const ticketId = (params: AuthedInfo['params']) => Number(params.id)

export const handlers = [
  http.post(url('/auth/login'), async ({ request }) => {
    await delay()
    const body = await jsonBody<LoginRequest>(request)
    const user = db.authenticate(body.email, body.password)
    if (!user) return HttpResponse.json({ detail: 'Invalid email or password' }, { status: 401 })
    return HttpResponse.json({ access_token: db.tokenFor(user), token_type: 'bearer', user })
  }),

  http.get(url('/auth/me'), authed(({ user }) => HttpResponse.json(user))),

  http.get(url('/notifications'), authed(({ user }) => HttpResponse.json(db.notificationsFor(user)))),

  http.patch(
    url('/notifications/:id/read'),
    authed(({ params, user }) => HttpResponse.json(db.markNotificationRead(Number(params.id), user))),
  ),

  http.get(url('/audit/actors'), authed(({ user }) => HttpResponse.json(db.auditActors(user)))),

  http.get(
    url('/audit'),
    authed(({ request, user }) => {
      const query = new URL(request.url).searchParams
      const number = (name: string) => (query.has(name) ? Number(query.get(name)) : undefined)
      const actorType = query.get('actor_type') ?? undefined
      if (actorType !== undefined && actorType !== 'human' && actorType !== 'system') {
        return validationError('actor_type', "Input should be 'human' or 'system'")
      }
      const limit = number('limit') ?? 50
      if (!Number.isInteger(limit) || limit < 1 || limit > 200) {
        return validationError('limit', 'Input should be between 1 and 200')
      }
      return HttpResponse.json(
        db.auditLog(
          {
            ticket_number: query.get('ticket_number') ?? undefined,
            actor_id: number('actor_id'),
            actor_type: actorType as AuditActorType | undefined,
            limit,
            offset: number('offset') ?? 0,
          },
          user,
        ),
      )
    }),
  ),

  // Fixed paths first, so they are not taken for a ticket id.
  http.get(url('/tickets/groups'), authed(() => HttpResponse.json(db.groups()))),

  http.get(
    url('/tickets/queues/:groupId'),
    authed(({ params, user }) => HttpResponse.json(db.queue(Number(params.groupId), user).map(withNames))),
  ),

  http.get(url('/tickets/triage-hints'), authed(({ user }) => HttpResponse.json(db.triageHints(user)))),

  http.get(url('/tickets/stats'), authed(({ user }) => HttpResponse.json(db.stats(user)))),

  http.get(
    url('/tickets'),
    authed(({ request, user }) => {
      const mine = new URL(request.url).searchParams.get('mine') === 'true'
      return HttpResponse.json(db.ticketsFor(user, { mine }).map(withNames))
    }),
  ),

  http.post(
    url('/tickets'),
    authed(async ({ request, user }) => {
      const body = await jsonBody<TicketCreate>(request)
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
      return HttpResponse.json(withNames(ticket), { status: 201 })
    }),
  ),

  http.post(
    url('/tickets/:id/approval'),
    authed(async ({ request, params, user }) => {
      const body = await jsonBody<ApprovalRequest>(request)
      if (body.decision !== 'approve' && body.decision !== 'reject') {
        return validationError('decision', "String should match pattern '^(approve|reject)$'")
      }
      const note = typeof body.note === 'string' ? body.note : ''
      if (note.length < 1 || note.length > 2000) return validationError('note', 'Note must be 1 to 2000 characters')
      return HttpResponse.json(withNames(db.decideApproval(ticketId(params), { decision: body.decision, note }, user)))
    }),
  ),

  http.get(
    url('/tickets/:id/comments'),
    authed(({ params, user }) => HttpResponse.json(db.comments(ticketId(params), user).map(withAuthor))),
  ),

  http.post(
    url('/tickets/:id/comments'),
    authed(async ({ request, params, user }) => {
      const body = await jsonBody<CommentCreate>(request)
      const text = typeof body.body === 'string' ? body.body.trim() : ''
      if (!text || text.length > 5000) return validationError('body', 'Comment must be 1 to 5000 characters')
      const comment = db.addComment(ticketId(params), text, body.is_internal === true, user)
      return HttpResponse.json(withAuthor(comment), { status: 201 })
    }),
  ),

  http.get(
    url('/tickets/:id/ai-suggestion'),
    authed(({ params, user }) => HttpResponse.json(db.aiSuggestion(ticketId(params), user))),
  ),

  http.post(
    url('/tickets/:id/ai-suggestion/accept'),
    authed(async ({ request, params, user }) => {
      const body = await jsonBody<{ suggestion_id: number }>(request)
      return HttpResponse.json(db.acceptSuggestion(ticketId(params), Number(body.suggestion_id), user))
    }),
  ),

  http.post(
    url('/tickets/:id/ai-suggestion/override'),
    authed(async ({ request, params, user }) => {
      const body = await jsonBody<OverrideRequest>(request)
      const invalid = validateValues(body)
      if (invalid) return invalid
      if (!body.category || !body.priority) return validationError('category', 'Category and priority are required')
      if (body.note && body.note.length > 500) return validationError('note', 'Note must be at most 500 characters')
      return HttpResponse.json(db.overrideSuggestion(ticketId(params), body as OverrideRequest, user))
    }),
  ),

  http.get(
    url('/tickets/:id'),
    authed(({ params, user }) => HttpResponse.json(withNames(db.getTicket(ticketId(params), user)))),
  ),

  http.post(
    url('/kb/suggest'),
    authed(async ({ request }) => {
      const body = await jsonBody<{ text: string }>(request)
      const text = typeof body.text === 'string' ? body.text : ''
      if (text.length < 10 || text.length > 2000) {
        return validationError('text', 'Text must be 10 to 2000 characters')
      }
      const answer = selfServiceAnswer(text)
      if (answer.answer) db.recordSelfService('shown')
      return HttpResponse.json(answer)
    }),
  ),

  http.post(
    url('/kb/suggest/solved'),
    authed(() => {
      db.recordSelfService('solved')
      return new HttpResponse(null, { status: 204 })
    }),
  ),

  http.patch(
    url('/tickets/:id'),
    authed(async ({ request, params, user }) => {
      const body = await jsonBody<TicketUpdate>(request)
      const invalid = validateValues(body)
      if (invalid) return invalid
      return HttpResponse.json(withNames(db.updateTicket(ticketId(params), body, user)))
    }),
  ),

  http.post(
    url('/tickets/similar'),
    authed(async ({ request, user }) => {
      const body = await jsonBody<{ title: string; description: string }>(request)
      const title = typeof body.title === 'string' ? body.title : ''
      if (title.length < 3 || title.length > 200) return validationError('title', 'Title must be 3 to 200 characters')
      const description = typeof body.description === 'string' ? body.description : ''
      return HttpResponse.json(db.similarToDraft(title, description, user))
    }),
  ),

  http.get(
    url('/tickets/:id/similar'),
    authed(({ params, user }) => HttpResponse.json(db.similarToTicket(ticketId(params), user))),
  ),

  http.post(
    url('/tickets/:id/ai-suggestion/feedback'),
    authed(async ({ request, params, user }) => {
      const body = await jsonBody<{ suggestion_id: number; rating: string; comment?: string }>(request)
      if (body.rating !== 'up' && body.rating !== 'down') return validationError('rating', "Input should be 'up' or 'down'")
      if (typeof body.comment === 'string' && body.comment.length > 500) {
        return validationError('comment', 'Comment must be at most 500 characters')
      }
      return HttpResponse.json(
        db.rateSuggestion(
          ticketId(params),
          { suggestion_id: Number(body.suggestion_id), rating: body.rating, comment: body.comment },
          user,
        ),
      )
    }),
  ),
]
