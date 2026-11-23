import { apiRequest } from './client'
import type { Notification } from './types'

export const notificationKeys = {
  all: ['notifications'] as const,
}

/** The signed-in user's notifications, newest first. */
export function listNotifications(): Promise<Notification[]> {
  return apiRequest<Notification[]>('/notifications')
}

export function markNotificationRead(id: number): Promise<Notification> {
  return apiRequest<Notification>(`/notifications/${id}/read`, { method: 'PATCH' })
}
