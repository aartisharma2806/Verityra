// In-memory access token storage. The refresh token stays in an HttpOnly cookie.
let accessToken: string | null = null;
const listeners = new Set<(token: string | null) => void>();
const expiredListeners = new Set<() => void>();
let sessionExpiredSuppressed = false;

export function getAccessToken(): string | null {
  return accessToken;
}

export function setAccessToken(token: string | null): void {
  accessToken = token;
  listeners.forEach((listener) => listener(token));
}

export function subscribeAccessToken(listener: (token: string | null) => void): () => void {
  listeners.add(listener);
  return () => listeners.delete(listener);
}

export function subscribeSessionExpired(listener: () => void): () => void {
  expiredListeners.add(listener);
  return () => expiredListeners.delete(listener);
}

export function setSessionExpiredSuppressed(value: boolean): void {
  sessionExpiredSuppressed = value;
}

export function notifySessionExpired(): void {
  setAccessToken(null);
  if (sessionExpiredSuppressed) return;
  expiredListeners.forEach((listener) => listener());
}
