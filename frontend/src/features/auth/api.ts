import { apiRequest } from '../../features/organizations/api';
import type {
  AuthTokenResponse,
  AuthUser,
  LoginRequest,
  MessageResponse,
  RegisterRequest,
} from './types';

export function register(request: RegisterRequest): Promise<AuthTokenResponse> {
  return apiRequest<AuthTokenResponse>('/auth/register', { method: 'POST', body: request });
}

export function login(request: LoginRequest): Promise<AuthTokenResponse> {
  return apiRequest<AuthTokenResponse>('/auth/login', { method: 'POST', body: request });
}

export function refreshSession(): Promise<AuthTokenResponse> {
  return apiRequest<AuthTokenResponse>('/auth/refresh', { method: 'POST' });
}

export function logout(): Promise<MessageResponse> {
  return apiRequest<MessageResponse>('/auth/logout', { method: 'POST' });
}

export function getCurrentUser(): Promise<AuthUser> {
  return apiRequest<AuthUser>('/auth/me');
}

export function verifyEmail(token: string): Promise<MessageResponse> {
  return apiRequest<MessageResponse>('/auth/verify-email', { method: 'POST', body: { token } });
}

export function resendVerification(): Promise<MessageResponse> {
  return apiRequest<MessageResponse>('/auth/resend-verification', { method: 'POST' });
}

export function requestPasswordReset(email: string): Promise<MessageResponse> {
  return apiRequest<MessageResponse>('/auth/password-reset', { method: 'POST', body: { email } });
}

export function confirmPasswordReset(token: string, newPassword: string): Promise<MessageResponse> {
  return apiRequest<MessageResponse>('/auth/password-reset/confirm', {
    method: 'POST',
    body: { token, new_password: newPassword },
  });
}
