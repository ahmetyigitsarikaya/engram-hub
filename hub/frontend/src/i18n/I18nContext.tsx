import React, { createContext, useCallback, useContext, useEffect, useMemo, useState } from "react";
import { en } from "./en";
import { HubTranslationKey, tr } from "./tr";
import type { Locale, TranslationParams } from "./types";

const STORAGE_KEY = "engram_hub_lang";
const DICTS: Record<Locale, Record<HubTranslationKey, string>> = { tr, en };

function detectInitialLocale(): Locale {
  try {
    const saved = window.localStorage.getItem(STORAGE_KEY);
    if (saved === "tr" || saved === "en") return saved;
  } catch {
    // ignore storage errors
  }
  if (typeof navigator !== "undefined" && navigator.language.toLowerCase().startsWith("tr")) {
    return "tr";
  }
  return "en";
}

function interpolate(template: string, params?: TranslationParams): string {
  if (!params) return template;
  return template.replace(/\{(\w+)\}/g, (_match, key: string) =>
    Object.prototype.hasOwnProperty.call(params, key) ? String(params[key]) : `{${key}}`,
  );
}

interface I18nContextValue {
  locale: Locale;
  intlTag: string;
  setLocale: (next: Locale) => void;
  t: (key: HubTranslationKey, params?: TranslationParams) => string;
  formatNumber: (value: number) => string;
  formatLimit: (value: unknown) => string;
}

const I18nContext = createContext<I18nContextValue | null>(null);

export function I18nProvider({ children }: { children: React.ReactNode }) {
  const [locale, setLocaleState] = useState<Locale>(detectInitialLocale);
  const intlTag = locale === "tr" ? "tr-TR" : "en-US";

  const setLocale = useCallback((next: Locale) => {
    setLocaleState(next);
    try {
      window.localStorage.setItem(STORAGE_KEY, next);
    } catch {
      // ignore storage errors
    }
  }, []);

  useEffect(() => {
    document.documentElement.lang = locale;
  }, [locale]);

  const t = useCallback(
    (key: HubTranslationKey, params?: TranslationParams): string => {
      const template = DICTS[locale][key] ?? DICTS.tr[key] ?? key;
      return interpolate(template, params);
    },
    [locale],
  );

  const formatNumber = useCallback(
    (value: number): string => new Intl.NumberFormat(intlTag).format(value),
    [intlTag],
  );

  const formatLimit = useCallback(
    (value: unknown): string => {
      if (typeof value === "number") {
        return value < 0 ? t("common.unlimited") : new Intl.NumberFormat(intlTag).format(value);
      }
      if (typeof value === "boolean") {
        return value ? t("common.enabled") : t("common.disabled");
      }
      return String(value ?? "-");
    },
    [intlTag, t],
  );

  const value = useMemo<I18nContextValue>(
    () => ({ locale, intlTag, setLocale, t, formatNumber, formatLimit }),
    [locale, intlTag, setLocale, t, formatNumber, formatLimit],
  );

  return <I18nContext.Provider value={value}>{children}</I18nContext.Provider>;
}

export function useI18n(): I18nContextValue {
  const ctx = useContext(I18nContext);
  if (!ctx) {
    throw new Error("useI18n must be used within I18nProvider");
  }
  return ctx;
}
