import { useI18n } from "./I18nContext";
import type { Locale } from "./types";

export function LanguageSwitcher({ className = "" }: { className?: string }) {
  const { locale, setLocale, t } = useI18n();
  const options: Locale[] = ["tr", "en"];

  return (
    <div
      role="group"
      aria-label={t("common.langSwitchLabel")}
      className={`inline-flex items-center rounded-md border border-hairline bg-recess p-0.5 font-mono text-[11px] ${className}`}
    >
      {options.map((lang) => {
        const active = locale === lang;
        return (
          <button
            key={lang}
            type="button"
            aria-pressed={active}
            onClick={() => setLocale(lang)}
            className={`rounded px-2 py-0.5 uppercase transition-colors focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-signal ${
              active ? "bg-elevated text-fg" : "text-fg-muted hover:text-fg"
            }`}
          >
            {lang}
          </button>
        );
      })}
    </div>
  );
}
