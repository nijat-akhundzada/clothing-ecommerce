"use client";

import { usePathname, useRouter } from "next/navigation";
import {
  createContext, useCallback, useContext, useEffect, useMemo, useRef, useState, type ReactNode,
} from "react";

import { ApiError, json, request, type Credentials, type Tokens, type User } from "@/lib/api";

type AuthState = {
  user: User | null;
  signIn: (credentials: Credentials) => Promise<void>;
  signOut: () => void;
  api: <T>(path: string, options?: RequestInit) => Promise<T>;
};

const AuthContext = createContext<AuthState | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const session = useRef<Tokens | null>(null);
  const pendingRefresh = useRef<{ token: string; result: Promise<string> } | null>(null);
  const [user, setUser] = useState<User | null>(null);

  const signOut = useCallback(() => {
    session.current = null;
    setUser(null);
  }, []);

  const signIn = useCallback(async (credentials: Credentials) => {
    const tokens = await request<Tokens>("/auth/token/", json("POST", credentials));
    const account = await request<User>("/auth/me/", {}, tokens.access);
    session.current = tokens;
    setUser(account);
  }, []);

  const refresh = useCallback((token: string) => {
    if (pendingRefresh.current?.token === token) return pendingRefresh.current.result;
    const result = request<{ access: string }>("/auth/token/refresh/", json("POST", { refresh: token }))
      .then(({ access }) => {
        if (session.current?.refresh !== token) {
          throw new ApiError(401, "not_authenticated", "Please sign in again.");
        }
        session.current.access = access;
        return access;
      })
      .catch((error: unknown) => {
        if (error instanceof ApiError && error.status === 401 && session.current?.refresh === token) signOut();
        throw error;
      })
      .finally(() => {
        if (pendingRefresh.current?.token === token) pendingRefresh.current = null;
      });
    pendingRefresh.current = { token, result };
    return result;
  }, [signOut]);

  const api = useCallback(async <T,>(path: string, options?: RequestInit) => {
    const tokens = session.current;
    if (!tokens) throw new ApiError(401, "not_authenticated", "Please sign in.");
    const access = tokens.access;
    try {
      return await request<T>(path, options, access);
    } catch (error) {
      if (!(error instanceof ApiError) || error.status !== 401 || error.code !== "invalid_token") throw error;
      if (session.current !== tokens) throw error;
      const renewed = access === tokens.access ? await refresh(tokens.refresh) : tokens.access;
      return request<T>(path, options, renewed);
    }
  }, [refresh]);

  const value = useMemo(() => ({ user, signIn, signOut, api }), [user, signIn, signOut, api]);
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth() {
  const context = useContext(AuthContext);
  if (!context) throw new Error("AuthProvider is required.");
  return context;
}

export function loginPath(destination: string) {
  return `/login?next=${encodeURIComponent(destination)}`;
}

export function RequireAuth({ children }: { children: ReactNode }) {
  const { user } = useAuth();
  const pathname = usePathname();
  const router = useRouter();
  useEffect(() => {
    if (!user) router.replace(loginPath(pathname));
  }, [user, router, pathname]);
  return user ? children : <p role="status">Opening sign-in…</p>;
}
