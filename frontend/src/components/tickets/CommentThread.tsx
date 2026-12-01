import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { type FormEvent, useState } from 'react'

import { addComment, listComments, ticketKeys } from '../../api/tickets'
import type { Comment, Ticket, User } from '../../api/types'
import { formatDateTime } from '../../lib/labels'
import { isSupportStaff } from '../../lib/lifecycle'
import { Alert } from '../ui/Alert'
import { Button } from '../ui/Button'
import { TextAreaField } from '../ui/fields'
import { Spinner } from '../ui/Spinner'

/** "You", or the author's name (#187); the requester's comments are marked as theirs. */
function authorLabel(comment: Comment, ticket: Ticket, viewer: User): string {
  if (comment.author_id === viewer.id) return 'You'
  if (comment.author_id === ticket.requester_id) {
    return comment.author_name ? `${comment.author_name} (requester)` : 'Requester'
  }
  if (comment.author_name) return isSupportStaff(viewer.role) ? comment.author_name : `${comment.author_name} (support team)`
  return isSupportStaff(viewer.role) ? `Agent #${comment.author_id}` : 'Support team'
}

export function CommentThread({ ticket, user }: { ticket: Ticket; user: User }) {
  const staff = isSupportStaff(user.role)
  const queryClient = useQueryClient()
  const [body, setBody] = useState('')
  const [internal, setInternal] = useState(false)
  const [error, setError] = useState<string>()

  const comments = useQuery({ queryKey: ticketKeys.comments(ticket.id), queryFn: () => listComments(ticket.id) })
  const add = useMutation({
    mutationFn: () => addComment(ticket.id, { body: body.trim(), is_internal: staff && internal }),
    onSuccess: () => {
      setBody('')
      setInternal(false)
      void queryClient.invalidateQueries({ queryKey: ticketKeys.comments(ticket.id) })
    },
  })

  // The API already leaves internal notes out for employees (#211); this is a second check.
  const visible = (comments.data ?? []).filter((comment) => staff || !comment.is_internal)

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!body.trim()) {
      setError('Write a comment first.')
      return
    }
    add.mutate()
  }

  return (
    <section aria-labelledby="comments-heading" className="space-y-4">
      <h2 id="comments-heading" className="text-base font-semibold text-slate-900">
        Comments
      </h2>

      {comments.isPending && <Spinner label="Loading comments" />}
      {comments.isError && <Alert tone="error">Could not load comments. {comments.error.message}</Alert>}
      {comments.isSuccess && visible.length === 0 && (
        <p className="text-sm text-slate-500">No comments yet.</p>
      )}

      {visible.length > 0 && (
        <ol className="space-y-3">
          {visible.map((comment) => (
            <li
              key={comment.id}
              className={`rounded-lg border p-4 ${
                comment.is_internal ? 'border-amber-200 bg-amber-50' : 'border-slate-200 bg-white'
              }`}
            >
              <div className="flex flex-wrap items-center gap-x-2 gap-y-1 text-xs text-slate-500">
                <span className="font-semibold text-slate-800">{authorLabel(comment, ticket, user)}</span>
                <time dateTime={comment.created_at}>{formatDateTime(comment.created_at)}</time>
                {comment.is_internal && (
                  <span className="rounded-full bg-amber-200/70 px-2 py-0.5 font-medium text-amber-900">
                    Internal note
                  </span>
                )}
              </div>
              <p className="mt-2 whitespace-pre-wrap text-sm text-slate-800">{comment.body}</p>
            </li>
          ))}
        </ol>
      )}

      <form noValidate onSubmit={handleSubmit} className="space-y-3 rounded-lg border border-slate-200 bg-white p-4">
        {add.isError && <Alert tone="error">Could not add your comment. {add.error.message}</Alert>}
        <TextAreaField
          label="Add a comment"
          rows={3}
          value={body}
          hint={staff ? undefined : 'The support team will see this and reply here.'}
          error={error}
          onChange={(event) => {
            setBody(event.target.value)
            setError(undefined)
          }}
        />
        <div className="flex flex-wrap items-center justify-between gap-3">
          {staff ? (
            <label className="flex items-center gap-2 text-sm text-slate-700">
              <input
                type="checkbox"
                checked={internal}
                onChange={(event) => setInternal(event.target.checked)}
                className="size-4 accent-amber-600"
              />
              Internal note (hidden from the requester)
            </label>
          ) : (
            <span />
          )}
          <Button type="submit" disabled={add.isPending}>
            {add.isPending ? 'Posting…' : internal ? 'Add internal note' : 'Add comment'}
          </Button>
        </div>
      </form>
    </section>
  )
}
