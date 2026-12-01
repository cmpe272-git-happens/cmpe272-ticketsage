import { useMutation, useQueryClient } from '@tanstack/react-query'
import { type FormEvent, useState } from 'react'

import { sendAIFeedback } from '../../api/ai'
import { ticketKeys } from '../../api/tickets'
import type { AISuggestion, FeedbackRating, FeedbackRequest } from '../../api/types'
import { Button } from '../ui/Button'
import { TextField } from '../ui/fields'

const COMMENT_MAX = 500

function Thumb({ down = false }: { down?: boolean }) {
  return (
    <svg aria-hidden="true" viewBox="0 0 20 20" className={`size-3.5 ${down ? 'rotate-180' : ''}`} fill="currentColor">
      <path d="M2 9.5A1.5 1.5 0 0 1 3.5 8H5v9H3.5A1.5 1.5 0 0 1 2 15.5v-6ZM7 17V8.4l3.3-5.6A1.6 1.6 0 0 1 13.2 4l-.7 3h3.8a2 2 0 0 1 2 2.4l-1.1 6A2 2 0 0 1 15.2 17H7Z" />
    </svg>
  )
}

const pill =
  'inline-flex items-center gap-1.5 rounded-full border px-3 py-1 text-xs font-medium disabled:opacity-60 ' +
  'focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-indigo-600'

/**
 * Thumbs up / down on an AI suggestion (#73, #75). One vote per agent; voting again changes it.
 * After "Not helpful", the agent can say what was wrong, which is kept with the vote.
 */
export function AIFeedback({ suggestion }: { suggestion: AISuggestion }) {
  const queryClient = useQueryClient()
  const [comment, setComment] = useState('')
  const [askWhy, setAskWhy] = useState(false)
  const [commentSaved, setCommentSaved] = useState(false)
  const feedback = suggestion.feedback ?? { up: 0, down: 0, mine: null }

  const mutation = useMutation({
    mutationFn: (request: FeedbackRequest) => sendAIFeedback(suggestion.ticket_id, request),
    onSuccess: (updated, request) => {
      queryClient.setQueryData(ticketKeys.ai(suggestion.ticket_id), updated)
      if (request.comment) {
        setCommentSaved(true)
        setAskWhy(false)
      }
    },
  })

  function vote(rating: FeedbackRating) {
    setAskWhy(rating === 'down')
    setCommentSaved(false)
    mutation.mutate({ suggestion_id: suggestion.id, rating })
  }

  function sendComment(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const text = comment.trim()
    if (text) mutation.mutate({ suggestion_id: suggestion.id, rating: 'down', comment: text })
  }

  const style = (rating: FeedbackRating) =>
    feedback.mine === rating
      ? `${pill} border-indigo-500 bg-indigo-50 text-indigo-700`
      : `${pill} border-slate-300 bg-white text-slate-700 hover:bg-slate-50`

  return (
    <div className="space-y-2">
      <fieldset className="flex flex-wrap items-center gap-2">
        <legend className="sr-only">Rate this suggestion</legend>
        <span className="text-xs text-slate-500">Was this suggestion helpful?</span>
        <button type="button" aria-pressed={feedback.mine === 'up'} className={style('up')} disabled={mutation.isPending} onClick={() => vote('up')}>
          <Thumb /> Helpful <span className="tabular-nums">{feedback.up}</span>
        </button>
        <button type="button" aria-pressed={feedback.mine === 'down'} className={style('down')} disabled={mutation.isPending} onClick={() => vote('down')}>
          <Thumb down /> Not helpful <span className="tabular-nums">{feedback.down}</span>
        </button>
      </fieldset>
      {mutation.isError && (
        <p role="alert" className="text-xs text-red-700">
          Could not save your rating. {mutation.error.message}
        </p>
      )}
      {askWhy && feedback.mine === 'down' && (
        <form onSubmit={sendComment} aria-label="What was wrong with the suggestion" className="flex flex-wrap items-end gap-2">
          <div className="min-w-56 flex-1">
            <TextField
              label="What was wrong? (optional)"
              maxLength={COMMENT_MAX}
              value={comment}
              onChange={(event) => setComment(event.target.value)}
            />
          </div>
          <Button type="submit" variant="secondary" disabled={mutation.isPending || !comment.trim()}>
            Send
          </Button>
        </form>
      )}
      {commentSaved && <p className="text-xs text-slate-500">Thanks. Your note was saved with the rating.</p>}
    </div>
  )
}
