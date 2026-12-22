import { useEffect, useMemo, useRef, useState } from "react";
import { Activity, BookOpen, Brain, Cloud, RefreshCw, Search, Settings, Store, Terminal, X } from "lucide-react";
import { useI18n } from "../i18n/I18nContext";
import type { NavSection, SkillSummary } from "../types";

interface Props {
  open: boolean;
  onClose: () => void;
  skills: SkillSummary[];
  onNavigate: (section: NavSection, payload?: string) => void;
  onRunDoctor: () => void;
  onRunSync: () => void;
}

interface PaletteCommand {
  id: string;
  label: string;
  hint: string;
  group: string;
  icon: typeof Search;
  action: () => void;
}

export function CommandPalette({ open, onClose, skills, onNavigate, onRunDoctor, onRunSync }: Props) {
  const { t, locale } = useI18n();
  const [query, setQuery] = useState("");
  const [cursor, setCursor] = useState(0);
  const triggerRef = useRef<HTMLElement | null>(null);
  const dialogRef = useRef<HTMLDivElement | null>(null);
  const listRef = useRef<HTMLDivElement | null>(null);
  const wasOpen = useRef(false);

  useEffect(() => {
    function onFocusIn(e: FocusEvent) {
      const t = e.target as HTMLElement | null;
      if (t && !dialogRef.current?.contains(t)) triggerRef.current = t;
    }
    document.addEventListener("focusin", onFocusIn);
    return () => document.removeEventListener("focusin", onFocusIn);
  }, []);

  useEffect(() => {
    if (open) {
      wasOpen.current = true;
      setQuery("");
      setCursor(0);
      return;
    }
    if (wasOpen.current) {
      wasOpen.current = false;
      triggerRef.current?.focus?.();
    }
  }, [open]);

  const commands = useMemo<PaletteCommand[]>(() => {
    const groupNav = t("palette.groupNav");
    const groupQuick = t("palette.groupQuick");
    const groupSkills = t("palette.groupSkills");
    const base: PaletteCommand[] = [
      { id: "nav-overview", label: t("palette.overview"), hint: "Dashboard", group: groupNav, icon: Activity, action: () => onNavigate("overview") },
      { id: "nav-audit", label: t("palette.audit"), hint: "SARIF / Hook", group: groupNav, icon: Activity, action: () => onNavigate("audit") },
      { id: "nav-store", label: t("palette.store"), hint: "Store", group: groupNav, icon: Store, action: () => onNavigate("store") },
      { id: "nav-skills", label: t("palette.skills"), hint: "Skills", group: groupNav, icon: BookOpen, action: () => onNavigate("skills") },
      { id: "nav-studio", label: t("palette.studio"), hint: "MCP", group: groupNav, icon: Terminal, action: () => onNavigate("studio") },
      { id: "nav-brain", label: t("palette.brain"), hint: "FTS5", group: groupNav, icon: Brain, action: () => onNavigate("brain") },
      { id: "nav-cloud", label: t("palette.cloud"), hint: "Cloud / Local", group: groupNav, icon: Cloud, action: () => onNavigate("cloud") },
      { id: "nav-settings", label: t("palette.settings"), hint: "GitHub", group: groupNav, icon: Settings, action: () => onNavigate("settings") },
      { id: "act-sync", label: t("palette.sync"), hint: "Sync", group: groupQuick, icon: RefreshCw, action: onRunSync },
      { id: "act-doctor", label: t("palette.doctor"), hint: "MCP + JSON", group: groupQuick, icon: Activity, action: onRunDoctor },
    ];
    const skillCmds: PaletteCommand[] = skills.map((sk) => ({
      id: `sk-${sk.id}`,
      label: t("palette.openSkill", { id: sk.id }),
      hint: sk.enabled ? t("palette.hintActive") : t("palette.hintPassive"),
      group: groupSkills,
      icon: BookOpen,
      action: () => onNavigate("skills", sk.id),
    }));
    return [...base, ...skillCmds];
  }, [skills, onNavigate, onRunDoctor, onRunSync, t]);

  const filtered = useMemo(() => {
    const tag = locale === "tr" ? "tr-TR" : "en-US";
    const q = query.trim().toLocaleLowerCase(tag);
    if (!q) return commands.slice(0, 12);
    return commands
      .filter(
        (c) =>
          c.label.toLocaleLowerCase(tag).includes(q) ||
          c.group.toLocaleLowerCase(tag).includes(q) ||
          c.hint.toLocaleLowerCase(tag).includes(q),
      )
      .slice(0, 14);
  }, [commands, query, locale]);

  useEffect(() => {
    setCursor(0);
  }, [query]);

  useEffect(() => {
    listRef.current?.querySelector<HTMLElement>(`[data-index="${cursor}"]`)?.scrollIntoView({ block: "nearest" });
  }, [cursor]);

  if (!open) return null;

  function run(cmd: PaletteCommand | undefined) {
    if (!cmd) return;
    onClose();
    cmd.action();
  }

  function onKeyDown(e: React.KeyboardEvent) {
    if (e.key === "Escape") {
      e.preventDefault();
      onClose();
    } else if (e.key === "ArrowDown") {
      e.preventDefault();
      setCursor((c) => (filtered.length ? (c + 1) % filtered.length : 0));
    } else if (e.key === "ArrowUp") {
      e.preventDefault();
      setCursor((c) => (filtered.length ? (c - 1 + filtered.length) % filtered.length : 0));
    } else if (e.key === "Enter") {
      e.preventDefault();
      run(filtered[cursor]);
    } else if (e.key === "Tab") {
      e.preventDefault();
    }
  }

  const activeId = filtered[cursor] ? `palette-opt-${filtered[cursor].id}` : undefined;

  return (
    <div
      className="fixed inset-0 z-50 flex items-start justify-center bg-black/70 px-4 pt-[12vh]"
      role="presentation"
      onMouseDown={(e) => {
        if (e.target === e.currentTarget) onClose();
      }}
    >
      <div
        ref={dialogRef}
        role="dialog"
        aria-modal="true"
        aria-label={t("palette.dialogAria")}
        onKeyDown={onKeyDown}
        className="w-full max-w-xl overflow-hidden rounded-xl border border-strong bg-surface"
      >
        <div className="flex items-center gap-2 border-b border-hairline px-4 py-3">
          <Search className="h-4 w-4 text-fg-muted" strokeWidth={1.5} aria-hidden="true" />
          <input
            autoFocus
            role="combobox"
            aria-expanded="true"
            aria-controls="palette-listbox"
            aria-activedescendant={activeId}
            aria-label={t("palette.searchAria")}
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder={t("palette.searchPlaceholder")}
            className="w-full bg-transparent text-sm text-fg placeholder:text-fg-muted focus:outline-none"
          />
          <button
            type="button"
            onClick={onClose}
            aria-label={t("common.closeDialog")}
            className="rounded p-1 text-fg-muted hover:bg-white/[0.06] hover:text-fg transition-colors duration-150"
          >
            <X className="h-4 w-4" strokeWidth={1.5} />
          </button>
        </div>

        <div ref={listRef} id="palette-listbox" role="listbox" aria-label={t("palette.commandsAria")} className="max-h-80 overflow-y-auto p-2">
          {filtered.length === 0 ? (
            <div className="px-3 py-6 text-center text-xs text-fg-muted">
              {t("palette.empty")}{" "}
              <button
                type="button"
                onClick={() => {
                  onClose();
                  onNavigate("brain", query);
                }}
                className="text-signal underline"
              >
                {t("palette.searchInBrain", { query })}
              </button>
            </div>
          ) : (
            filtered.map((cmd, i) => {
              const Icon = cmd.icon;
              const selected = i === cursor;
              return (
                <div
                  key={cmd.id}
                  id={`palette-opt-${cmd.id}`}
                  data-index={i}
                  role="option"
                  aria-selected={selected}
                  onMouseMove={() => setCursor(i)}
                  onClick={() => run(cmd)}
                  className={`flex w-full cursor-pointer items-center justify-between rounded-lg px-3 py-2 text-left text-sm transition-colors duration-100 ${
                    selected ? "bg-white/[0.07] text-fg" : "text-fg-soft"
                  }`}
                >
                  <span className="flex min-w-0 items-center gap-2.5">
                    <Icon className="h-4 w-4 shrink-0 text-fg-muted" strokeWidth={1.5} aria-hidden="true" />
                    <span className="truncate">{cmd.label}</span>
                  </span>
                  <span className="ml-3 shrink-0 font-mono text-[11px] text-fg-muted">{cmd.hint}</span>
                </div>
              );
            })
          )}
        </div>

        <div className="flex items-center justify-between border-t border-hairline bg-sidebar px-4 py-2 text-[11px] text-fg-muted">
          <span>{t("palette.footerNav")}</span>
          <span className="font-mono">{t("palette.footerClose")}</span>
        </div>
      </div>
    </div>
  );
}
