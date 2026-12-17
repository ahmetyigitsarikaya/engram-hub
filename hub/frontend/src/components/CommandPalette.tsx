import { useEffect, useMemo, useState } from "react";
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

  useEffect(() => {
    if (open) setQuery("");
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

  if (!open) return null;

  return (
    <div
      className="fixed inset-0 z-50 flex items-start justify-center bg-black/70 pt-20 px-4"
      role="dialog"
      aria-modal="true"
      aria-label="Komut Paleti"
    >
      <div className="w-full max-w-xl overflow-hidden rounded-xl border border-white/[0.12] bg-[#101216]">
        <div className="flex items-center gap-2 border-b border-white/[0.08] px-4 py-3">
          <Search className="h-4 w-4 text-[#6B7280]" strokeWidth={1.5} />
          <input
            autoFocus
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === "Escape") onClose();
              if (e.key === "Enter" && filtered[0]) {
                filtered[0].action();
                onClose();
              }
            }}
            placeholder="Skill ara, hafızaya git veya aksiyon çalıştır..."
            className="w-full bg-transparent text-sm text-[#F4F5F7] placeholder-[#6B7280] focus:outline-none"
          />
          <button
            type="button"
            onClick={onClose}
            aria-label="Kapat"
            className="rounded p-1 text-[#6B7280] hover:bg-white/[0.06] hover:text-[#F4F5F7] transition-colors duration-150"
          >
            <X className="h-4 w-4" strokeWidth={1.5} />
          </button>
        </div>

        <div className="max-h-80 overflow-y-auto p-2">
          {filtered.length === 0 ? (
            <div className="px-3 py-6 text-center text-xs text-[#6B7280]">
              Eşleşen komut bulunamadı.{" "}
              <button
                type="button"
                onClick={() => {
                  onNavigate("brain", query);
                  onClose();
                }}
                className="text-[#38BDF8] underline"
              >
                Brain hafızasında &ldquo;{query}&rdquo; ara
              </button>
            </div>
          ) : (
            filtered.map((cmd) => {
              const Icon = cmd.icon;
              return (
                <button
                  key={cmd.id}
                  type="button"
                  onClick={() => {
                    cmd.action();
                    onClose();
                  }}
                  className="flex w-full items-center justify-between rounded-lg px-3 py-2 text-left text-sm text-[#D1D5DB] hover:bg-white/[0.06] hover:text-[#F4F5F7] transition-colors duration-100"
                >
                  <span className="flex items-center gap-2.5">
                    <Icon className="h-4 w-4 text-[#6B7280]" strokeWidth={1.5} />
                    <span>{cmd.label}</span>
                  </span>
                  <span className="font-mono text-[11px] text-[#6B7280]">{cmd.hint}</span>
                </button>
              );
            })
          )}
        </div>

        <div className="flex items-center justify-between border-t border-white/[0.08] bg-[#0B0C0F] px-4 py-2 text-[11px] text-[#6B7280]">
          <span>Enter ile çalıştır</span>
          <span className="font-mono">Esc kapat</span>
        </div>
      </div>
    </div>
  );
}
