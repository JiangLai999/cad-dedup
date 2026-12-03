import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from 'react';
import { getMe } from '../api/auth';
import { queryClient } from '../api/queryClient';
import { clearTokens, getAccessToken, hasSession, saveTokens } from './token';
import type { AuthUser, TokenPair } from '../types';

interface AuthContextValue {
  /** 当前登录用户；未登录为 null */
  user: AuthUser | null;
  /** 是否正在恢复登录态（首次加载 /auth/me） */
  initializing: boolean;
  isAdmin: boolean;
  signIn: (tokens: TokenPair) => Promise<AuthUser>;
  signOut: () => void;
  reloadUser: () => Promise<void>;
}

const AuthContext = createContext<AuthContextValue | undefined>(undefined);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<AuthUser | null>(null);
  const [initializing, setInitializing] = useState<boolean>(() => hasSession());

  useEffect(() => {
    if (!getAccessToken()) {
      setInitializing(false);
      return;
    }
    let cancelled = false;
    getMe()
      .then((me) => {
        if (!cancelled) setUser(me);
      })
      .catch(() => {
        if (!cancelled) {
          clearTokens();
          setUser(null);
        }
      })
      .finally(() => {
        if (!cancelled) setInitializing(false);
      });
    return () => {
      cancelled = true;
    };
  }, []);

  const signIn = useCallback(async (tokens: TokenPair) => {
    saveTokens(tokens);
    try {
      const me = await getMe();
      setUser(me);
      setInitializing(false);
      return me;
    } catch (error) {
      clearTokens();
      throw error;
    }
  }, []);

  const signOut = useCallback(() => {
    clearTokens();
    setUser(null);
    queryClient.clear();
  }, []);

  const reloadUser = useCallback(async () => {
    const me = await getMe();
    setUser(me);
  }, []);

  const value = useMemo<AuthContextValue>(
    () => ({
      user,
      initializing,
      isAdmin: user?.role === 'admin',
      signIn,
      signOut,
      reloadUser,
    }),
    [user, initializing, signIn, signOut, reloadUser],
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthContextValue {
  const context = useContext(AuthContext);
  if (!context) throw new Error('useAuth 必须在 AuthProvider 内使用');
  return context;
}
