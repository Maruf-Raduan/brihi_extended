"use client";

import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from "react";
import { useRouter } from "next/navigation";

import * as api from "./endpoints";
import { useI18n } from "./i18n";
import { clearToken, getToken, setToken, UNAUTHORIZED_EVENT } from "./token";
import type { Lang, User } from "./types";

type Status = "loading" | "authed" | "anon";

interface AuthValue {
  user: User | null;
  status: Status;
  login: (phone: string, password: string) => Promise<void>;
  register: (input: { phone: string; full_name: string; password: string; language: Lang }) => Promise<void>;
  logout: () => void;
}

const AuthContext = createContext<AuthValue | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const router = useRouter();
  const { setLang } = useI18n();
  const [user, setUser] = useState<User | null>(null);
  const [status, setStatus] = useState<Status>("loading");

  // restore the session
  useEffect(() => {
    let cancelled = false;
    async function restore() {
      if (!getToken()) {
        setStatus("anon");
        return;
      }
      try {
        const u = await api.me();
        if (!cancelled) {
          setUser(u);
          setStatus("authed");
        }
      } catch {
        if (!cancelled) {
          clearToken();
          setStatus("anon");
        }
      }
    }
    void restore();
    return () => {
      cancelled = true;
    };
  }, []);

  // any private call that gets a 401 ends the session
  useEffect(() => {
    const onUnauthorized = () => {
      setUser(null);
      setStatus("anon");
      router.replace("/login");
    };
    window.addEventListener(UNAUTHORIZED_EVENT, onUnauthorized);
    return () => window.removeEventListener(UNAUTHORIZED_EVENT, onUnauthorized);
  }, [router]);

  const login = useCallback(
    async (phone: string, password: string) => {
      const res = await api.login({ phone, password });
      setToken(res.access_token);
      const u = await api.me();
      setUser(u);
      setStatus("authed");
      setLang(u.language);
    },
    [setLang],
  );

  const register = useCallback(
    async (input: { phone: string; full_name: string; password: string; language: Lang }) => {
      const res = await api.register(input);
      setToken(res.access_token);
      const u = res.user ?? (await api.me());
      setUser(u);
      setStatus("authed");
      setLang(u.language);
    },
    [setLang],
  );

  const logout = useCallback(() => {
    clearToken();
    setUser(null);
    setStatus("anon");
    router.replace("/login");
  }, [router]);

  const value = useMemo(() => ({ user, status, login, register, logout }), [user, status, login, register, logout]);
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthValue {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used inside AuthProvider");
  return ctx;
}
