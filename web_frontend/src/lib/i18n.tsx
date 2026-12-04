"use client";

import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from "react";

import { bn } from "./i18n-bn";
import { en, type TKey } from "./i18n-en";
import type { Lang } from "./types";

const STORAGE_KEY = "brihi.lang";
const DICTS: Record<Lang, Record<TKey, string>> = { bn, en };

type Vars = Record<string, string | number>;

interface I18nValue {
  lang: Lang;
  setLang: (l: Lang) => void;
  /** Translate a key; `{name}` placeholders are filled from `vars`. */
  t: (key: TKey, vars?: Vars) => string;
  /** Translate a dynamic key that may not exist (e.g. a value coming from the API); falls back to `fallback`. */
  tx: (key: string, fallback?: string) => string;
  /** Locale-aware number (Bangla digits in Bangla). */
  n: (value: number | string | null | undefined, digits?: number) => string;
  /** Locale-aware date from an ISO date or timestamp. */
  d: (value: string | Date | null | undefined, withTime?: boolean) => string;
}

const I18nContext = createContext<I18nValue | null>(null);

function readStoredLang(): Lang | null {
  try {
    const v = window.localStorage.getItem(STORAGE_KEY);
    return v === "bn" || v === "en" ? v : null;
  } catch {
    return null;
  }
}

export function I18nProvider({ children }: { children: ReactNode }) {
  const [lang, setLangState] = useState<Lang>("bn");

  useEffect(() => {
    const stored = readStoredLang();
    // eslint-disable-next-line react-hooks/set-state-in-effect -- localStorage is only readable after mount
    if (stored) setLangState(stored);
  }, []);

  useEffect(() => {
    document.documentElement.lang = lang;
  }, [lang]);

  const setLang = useCallback((l: Lang) => {
    setLangState(l);
    try {
      window.localStorage.setItem(STORAGE_KEY, l);
    } catch {
      /* not persisted */
    }
  }, []);

  const value = useMemo<I18nValue>(() => {
    const dict = DICTS[lang];
    const locale = lang === "bn" ? "bn-BD" : "en-GB";
    const t = (key: TKey, vars?: Vars) => {
      let s = dict[key] ?? en[key] ?? key;
      if (vars) for (const [k, v] of Object.entries(vars)) s = s.replaceAll(`{${k}}`, String(v));
      return s;
    };
    const tx = (key: string, fallback?: string) => (key in dict ? dict[key as TKey] : (fallback ?? key));
    const n = (value: number | string | null | undefined, digits = 1) => {
      if (value === null || value === undefined || value === "") return "—";
      const num = Number(value);
      if (!Number.isFinite(num)) return "—";
      return new Intl.NumberFormat(locale, { maximumFractionDigits: digits }).format(num);
    };
    const d = (value: string | Date | null | undefined, withTime = false) => {
      if (!value) return "—";
      const date = typeof value === "string" ? new Date(/^\d{4}-\d{2}-\d{2}$/.test(value) ? `${value}T00:00:00` : value) : value;
      if (Number.isNaN(date.getTime())) return String(value);
      return new Intl.DateTimeFormat(locale, withTime ? { dateStyle: "medium", timeStyle: "short" } : { dateStyle: "medium" }).format(date);
    };
    return { lang, setLang, t, tx, n, d };
  }, [lang, setLang]);

  return <I18nContext.Provider value={value}>{children}</I18nContext.Provider>;
}

export function useI18n(): I18nValue {
  const ctx = useContext(I18nContext);
  if (!ctx) throw new Error("useI18n must be used inside I18nProvider");
  return ctx;
}
