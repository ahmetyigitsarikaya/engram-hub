import { useEffect, useMemo, useRef, useState } from "react";
import { Activity, BookOpen, Brain, RefreshCw, Search, Settings, Store, Terminal, X } from "lucide-react";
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
    const base: PaletteCommand[] = [
      { id: "nav-overview", label: "Genel Bakış & Doctor", hint: "Dashboard", group: "Gezinme", icon: Activity, action: () => onNavigate("overview") },
      { id: "nav-audit", label: "Audit Center & Profiller", hint: "SARIF / Hook", group: "Gezinme", icon: Activity, action: () => onNavigate("audit") },
      { id: "nav-store", label: "Store — Skill, Tool & MCP Mağazası", hint: "Paket kur", group: "Gezinme", icon: Store, action: () => onNavigate("store") },
      { id: "nav-skills", label: "Kurulu Skill & Workflow Yöneticisi", hint: "Editör", group: "Gezinme", icon: BookOpen, action: () => onNavigate("skills") },
      { id: "nav-studio", label: "Tools & MCP Studio Playground", hint: "Test et", group: "Gezinme", icon: Terminal, action: () => onNavigate("studio") },
      { id: "nav-brain", label: "Brain Hafıza Gezgini & Grafik", hint: "FTS5 ara", group: "Gezinme", icon: Brain, action: () => onNavigate("brain") },
      { id: "nav-settings", label: "Güncelleme, Paketleyici & Ayarlar", hint: "GitHub", group: "Gezinme", icon: Settings, action: () => onNavigate("settings") },
      { id: "act-sync", label: "Antigravity ile Senkronize Et", hint: "Anlık sync", group: "Hızlı Aksiyon", icon: RefreshCw, action: onRunSync },
      { id: "act-doctor", label: "Sistem Sağlığını Test Et (Doctor)", hint: "MCP + JSON", group: "Hızlı Aksiyon", icon: Activity, action: onRunDoctor },
    ];
    const skillCmds: PaletteCommand[] = skills.map((sk) => ({
      id: `sk-${sk.id}`,
      label: `Skill aç: ${sk.id}`,
      hint: sk.enabled ? "Aktif" : "Pasif",
      group: "Kurulu Skill'ler",
      icon: BookOpen,
      action: () => onNavigate("skills", sk.id),
    }));
    return [...base, ...skillCmds];
  }, [skills, onNavigate, onRunDoctor, onRunSync]);

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase();
    if (!q) return commands.slice(0, 12);
    return commands
      .filter((c) => c.label.toLowerCase().includes(q) || c.group.toLowerCase().includes(q) || c.hint.toLowerCase().includes(q))
      .slice(0, 14);
  }, [commands, query]);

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
        aria-label="Komut Paleti"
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
            aria-label="Komut ara"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Skill ara, hafızaya git veya aksiyon çalıştır..."
            className="w-full bg-transparent text-sm text-fg placeholder:text-fg-muted focus:outline-none"
          />
          <button
            type="button"
            onClick={onClose}
            aria-label="Kapat"
            className="rounded p-1 text-fg-muted hover:bg-white/[0.06] hover:text-fg transition-colors duration-150"
          >
            <X className="h-4 w-4" strokeWidth={1.5} />
          </button>
        </div>

        <div ref={listRef} id="palette-listbox" role="listbox" aria-label="Komutlar" className="max-h-80 overflow-y-auto p-2">
          {filtered.length === 0 ? (
            <div className="px-3 py-6 text-center text-xs text-fg-muted">
              Eşleşen komut bulunamadı.{" "}
              <button
                type="button"
                onClick={() => {
                  onClose();
                  onNavigate("brain", query);
                }}
                className="text-signal underline"
              >
                Brain hafızasında &ldquo;{query}&rdquo; ara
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
          <span>↑↓ gez · Enter çalıştır</span>
          <span className="font-mono">Esc kapat</span>
        </div>
      </div>
    </div>
  );
}
