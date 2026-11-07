import { apiRequest } from './client'
import type { LoginRequest, LoginResponse, User } from './types'

export function login(credentials: LoginRequest): Promise<LoginResponse> {
  return apiRequest<LoginResponse>('/auth/login', { method: 'POST', body: credentials })
}

export function getCurrentUser(): Promise<User> {
  return apiRequest<User>('/auth/me')
}
