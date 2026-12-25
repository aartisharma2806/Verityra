import { createContext, useCallback, useContext, useEffect, useState } from 'react';

import { getCurrentUser, login as loginApi, logout as logoutApi, refreshSession, register as registerApi } from '../features/auth/api';
import type { AuthUser, LoginRequest, RegisterRequest } from '../features/auth/types';
import {
  setAccessToken,
  setSessionExpiredSuppressed,
  subscribeSessionExpired,
} from '../lib/session';

interface AuthContextValue {
  user: AuthUser | null;
  loading: boolean;
  sessionExpired: boolean;
  login: (request: LoginRequest) => Promise<AuthUser>;
  register: (request: RegisterRequest) => Promise<AuthUser>;
  logout: () => Promise<void>;
  refreshUser: () => Promise<void>;
}

const AuthContext = createContext<AuthContextValue | undefined>(undefined);

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<AuthUser | null>(null);
  const [loading, setLoading] = useState(true);
  const [sessionExpired, setSessionExpired] = useState(false);

  const refreshUser = useCallback(async () => {
    try {
      const next = await getCurrentUser();
      setUser(next);
    } catch {
      setUser(null);
    }
  }, []);

  useEffect(() => {
    return subscribeSessionExpired(() => {
      setAccessToken(null);
      setUser(null);
      setLoading(false);
      setSessionExpired(true);
    });
  }, []);

  useEffect(() => {
    let active = true;
    (async () => {
      try {
        const refreshed = await refreshSession();
        if (!active) return;
        setAccessToken(refreshed.access_token);
        setUser(refreshed.user);
      } catch {
        if (!active) return;
        setAccessToken(null);
        setUser(null);
      } finally {
        if (active) setLoading(false);
      }
    })();
    return () => {
      active = false;
    };
  }, []);

  const login = useCallback(async (request: LoginRequest) => {
    const response = await loginApi(request);
    setAccessToken(response.access_token);
    setSessionExpiredSuppressed(false);
    setSessionExpired(false);
    setUser(response.user);
    return response.user;
  }, []);

  const register = useCallback(async (request: RegisterRequest) => {
    const response = await registerApi(request);
    setAccessToken(response.access_token);
    setSessionExpiredSuppressed(false);
    setSessionExpired(false);
    setUser(response.user);
    return response.user;
  }, []);

  const logout = useCallback(async () => {
    setSessionExpiredSuppressed(true);
    try {
      await logoutApi();
    } catch {
      // Clear local state even if the server call fails.
    }
    setAccessToken(null);
    setSessionExpired(false);
    setUser(null);
  }, []);

  return (
    <AuthContext.Provider
      value={{ user, loading, sessionExpired, login, register, logout, refreshUser }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth(): AuthContextValue {
  const value = useContext(AuthContext);
  if (!value) throw new Error('useAuth must be used inside AuthProvider.');
  return value;
}
