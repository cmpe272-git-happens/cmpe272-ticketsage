import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { type CSSProperties, useEffect, useId, useLayoutEffect, useRef, useState } from 'react'
import { Link } from 'react-router'

import { listNotifications, markNotificationRead, notificationKeys } from '../api/notifications'
import type { Notification } from '../api/types'
import { formatDateTime, timeAgo } from '../lib/labels'
import { Spinner } from './ui/Spinner'

/** The notification worker writes rows in the background, so check for new ones regularly. */
const POLL_MS = 10_000
const PANEL_WIDTH = 352
const SCREEN_MARGIN = 16

function BellIcon() {
  return (
    <svg aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" className="size-5">
      <path
        strokeLinecap="round"
        strokeLinejoin="round"
        d="M14.857 17.082a23.848 23.848 0 0 0 5.454-1.31A8.967 8.967 0 0 1 18 9.75V9A6 6 0 0 0 6 9v.75a8.967 8.967 0 0 1-2.312 6.022c1.733.64 3.56 1.085 5.455 1.31m5.714 0a24.255 24.255 0 0 1-5.714 0m5.714 0a3 3 0 1 1-5.714 0"
      />
    </svg>
  )
}

/** Header bell: unread count, and a panel listing the user's notifications. */
export function NotificationBell() {
  const queryClient = useQueryClient()
  const [open, setOpen] = useState(false)
  const panelId = useId()
  const containerRef = useRef<HTMLDivElement>(null)
  const buttonRef = useRef<HTMLButtonElement>(null)

  const query = useQuery({ queryKey: notificationKeys.all, queryFn: listNotifications, refetchInterval: POLL_MS })
  const notifications = query.data ?? []
  const unread = notifications.filter((notification) => !notification.read)

  const markRead = useMutation({
    mutationFn: (ids: number[]) => Promise.all(ids.map(markNotificationRead)),
    onMutate: (ids) => {
      // Clear the badge straight away; the refetch below confirms it.
      queryClient.setQueryData<Notification[]>(notificationKeys.all, (current) =>
        current?.map((notification) => (ids.includes(notification.id) ? { ...notification, read: true } : notification)),
      )
    },
    onSettled: () => queryClient.invalidateQueries({ queryKey: notificationKeys.all }),
  })

  // Line the panel up under the bell, but keep it on screen: on a phone the header wraps
  // and the bell sits at the left edge, so a right-aligned panel would hang off the screen.
  const [panelStyle, setPanelStyle] = useState<CSSProperties>()
  useLayoutEffect(() => {
    if (!open) return
    function place() {
      const anchor = containerRef.current!.getBoundingClientRect()
      const width = Math.min(PANEL_WIDTH, window.innerWidth - 2 * SCREEN_MARGIN)
      const left = Math.max(
        SCREEN_MARGIN,
        Math.min(anchor.right - width, window.innerWidth - SCREEN_MARGIN - width),
      )
      setPanelStyle({ width, left: left - anchor.left })
    }
    place()
    window.addEventListener('resize', place)
    return () => window.removeEventListener('resize', place)
  }, [open])

  // Close on Escape (focus returns to the bell) or on a click outside the panel.
  useEffect(() => {
    if (!open) return
    function onKeyDown(event: KeyboardEvent) {
      if (event.key === 'Escape') {
        setOpen(false)
        buttonRef.current?.focus()
      }
    }
    function onPointerDown(event: MouseEvent) {
      if (!containerRef.current?.contains(event.target as Node)) setOpen(false)
    }
    document.addEventListener('keydown', onKeyDown)
    document.addEventListener('mousedown', onPointerDown)
    return () => {
      document.removeEventListener('keydown', onKeyDown)
      document.removeEventListener('mousedown', onPointerDown)
    }
  }, [open])

  const label = unread.length ? `Notifications, ${unread.length} unread` : 'Notifications'

  return (
    <div ref={containerRef} className="relative">
      <button
        ref={buttonRef}
        type="button"
        aria-label={label}
        aria-expanded={open}
        aria-controls={panelId}
        onClick={() => setOpen((value) => !value)}
        className="relative rounded-full p-2 text-slate-600 transition-colors hover:bg-slate-100 hover:text-slate-900 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-indigo-600"
      >
        <BellIcon />
        {unread.length > 0 && (
          <span
            aria-hidden="true"
            className="absolute -right-0.5 -top-0.5 flex min-w-5 items-center justify-center rounded-full bg-indigo-600 px-1 text-[11px] font-semibold leading-5 text-white ring-2 ring-white"
          >
            {unread.length > 9 ? '9+' : unread.length}
          </span>
        )}
      </button>

      {open && (
        <section
          id={panelId}
          aria-label="Notifications"
          style={panelStyle}
          className="absolute z-20 mt-2 overflow-hidden rounded-xl border border-slate-200 bg-white shadow-lg"
        >
          <div className="flex items-center justify-between border-b border-slate-100 px-4 py-3">
            <h2 className="text-sm font-semibold text-slate-900">Notifications</h2>
            {unread.length > 0 && (
              <button
                type="button"
                onClick={() => markRead.mutate(unread.map((notification) => notification.id))}
                className="text-xs font-medium text-indigo-700 hover:underline"
              >
                Mark all as read
              </button>
            )}
          </div>

          {query.isPending && (
            <div className="px-4 py-6">
              <Spinner label="Loading notifications" />
            </div>
          )}
          {query.isError && (
            <p className="px-4 py-6 text-sm text-red-700">Could not load notifications. {query.error.message}</p>
          )}
          {query.isSuccess && notifications.length === 0 && (
            <p className="px-4 py-8 text-center text-sm text-slate-500">You're all caught up.</p>
          )}

          {notifications.length > 0 && (
            <ul className="max-h-96 divide-y divide-slate-100 overflow-y-auto">
              {notifications.map((notification) => {
                const body = (
                  <>
                    <span
                      aria-hidden="true"
                      className={`mt-1.5 size-2 shrink-0 rounded-full ${notification.read ? 'bg-transparent' : 'bg-indigo-600'}`}
                    />
                    <span className="min-w-0">
                      <span className={`block text-sm ${notification.read ? 'text-slate-600' : 'font-medium text-slate-900'}`}>
                        {notification.message}
                        {!notification.read && <span className="sr-only"> (unread)</span>}
                      </span>
                      <time
                        dateTime={notification.created_at}
                        title={formatDateTime(notification.created_at)}
                        className="mt-0.5 block text-xs text-slate-500"
                      >
                        {timeAgo(notification.created_at)}
                      </time>
                    </span>
                  </>
                )
                const onOpen = () => {
                  if (!notification.read) markRead.mutate([notification.id])
                  setOpen(false)
                }
                const rowClass = `flex w-full gap-3 px-4 py-3 text-left hover:bg-slate-50 ${notification.read ? '' : 'bg-indigo-50/40'}`
                return (
                  <li key={notification.id}>
                    {notification.ticket_id !== null ? (
                      <Link to={`/tickets/${notification.ticket_id}`} onClick={onOpen} className={rowClass}>
                        {body}
                      </Link>
                    ) : (
                      <button type="button" onClick={onOpen} className={rowClass}>
                        {body}
                      </button>
                    )}
                  </li>
                )
              })}
            </ul>
          )}
        </section>
      )}
    </div>
  )
}
