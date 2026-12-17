import { useCallback, useEffect, useRef, useState } from "react";
import {
  Activity,
  BookOpen,
  Brain,
  CheckCircle2,
  Loader2,
  Menu,
  Search,
  Settings,
  ShieldCheck,
  Store,
  Terminal,
  X,
  XCircle,
} from "lucide-react";
import { apiFetch } from "./api";
import { CommandPalette } from "./components/CommandPalette";
import { AuditCenterView } from "./views/AuditCenterView";
import { BrainView } from "./views/BrainView";
import { OverviewView } from "./views/OverviewView";
import { SettingsView } from "./views/SettingsView";
import { SkillsView } from "./views/SkillsView";
import { StoreView } from "./views/StoreView";
import { StudioView } from "./views/StudioView";
import type {
  ActivityItem,
  CatalogResponse,
  DoctorReport,
  NavSection,
  OverviewData,
  ReleaseInfo,
  SkillSummary,
  WorkflowItem,
} from "./types";

const NAV_ITEMS: Array<{ id: NavSection; label: string; icon: typeof Activity }> = [
  { id: "overview", label: "Genel Bakış", icon: Activity },
  { id: "audit", label: "Audit & Profiller", icon: ShieldCheck },
  { id: "store", label: "Store", icon: Store },
  { id: "skills", label: "Skill & Workflow", icon: BookOpen },
  { id: "studio", label: "Tools & MCP Studio", icon: Terminal },
  { id: "brain", label: "Brain Hafıza", icon: Brain },
  { id: "settings", label: "Güncelleme & Ayarlar", icon: Settings },
];

export default function App() {
  const [section, setSection] = useState<NavSection>("overview");
  const [sectionPayload, setSectionPayload] = useState<string | undefined>(undefined);
  const [paletteOpen, setPaletteOpen] = useState(false);
  const [navOpen, setNavOpen] = useState(false);
  const mainRef = useRef<HTMLElement | null>(null);
  const firstRender = useRef(true);

  const [overview, setOverview] = useState<OverviewData | null>(null);
  const [doctor, setDoctor] = useState<DoctorReport | null>(null);
  const [release, setRelease] = useState<ReleaseInfo | null>(null);
  const [catalog, setCatalog] = useState<CatalogResponse | null>(null);
  const [skills, setSkills] = useState<SkillSummary[]>([]);
  const [workflows, setWorkflows] = useState<WorkflowItem[]>([]);
  const [busy, setBusy] = useState(false);
  const [activities, setActivities] = useState<ActivityItem[]>([]);

  const pushActivity = useCallback(async (title: string, fn: () => Promise<string | void>) => {
    const id = `${Date.now()}-${Math.random().toString(36).slice(2, 6)}`;
    const ts = new Date().toLocaleTimeString("tr-TR", { hour: "2-digit", minute: "2-digit", second: "2-digit" });
    setActivities((prev) => [{ id, title, status: "running" as const, timestamp: ts }, ...prev].slice(0, 6));
    try {
      const detail = await fn();
      setActivities((prev) =>
        prev.map((a) => (a.id === id ? { ...a, status: "success", detail: detail || "Tamamlandı." } : a)),
      );
    } catch (err) {
      const msg = err instanceof Error ? err.message : "İşlem başarısız";
      setActivities((prev) => prev.map((a) => (a.id === id ? { ...a, status: "error", detail: msg } : a)));
    }
  }, []);

  const refreshCore = useCallback(async () => {
    try {
      const [ov, cat, sk, wf] = await Promise.all([
        apiFetch<OverviewData>("/api/overview"),
        apiFetch<CatalogResponse>("/api/store/catalog"),
        apiFetch<SkillSummary[]>("/api/skills"),
        apiFetch<WorkflowItem[]>("/api/workflows"),
      ]);
      setOverview(ov);
      setCatalog(cat);
      setSkills(sk);
      setWorkflows(wf);
    } catch (err) {
      const msg = err instanceof Error ? err.message : "Sunucuya bağlanılamadı";
      setActivities((prev) => [
        { id: `init-${Date.now()}`, title: "Bağlantı hatası", detail: msg, status: "error" as const, timestamp: "" },
        ...prev,
      ]);
    }
  }, []);

  useEffect(() => {
    refreshCore();
  }, [refreshCore]);

  useEffect(() => {
    if (firstRender.current) {
      firstRender.current = false;
      return;
    }
    mainRef.current?.focus({ preventScroll: true });
    window.scrollTo({ top: 0 });
  }, [section]);

  useEffect(() => {
    function onKeyDown(e: KeyboardEvent) {
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        setPaletteOpen((v) => !v);
      }
      if (e.key === "Escape") setNavOpen(false);
    }
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, []);

  async function handleRunDoctor() {
    setBusy(true);
    await pushActivity("Doctor sağlık kontrolü çalıştırılıyor", async () => {
      const rep = await apiFetch<DoctorReport>("/api/actions/doctor", { method: "POST" });
      setDoctor(rep);
      return rep.ok ? "Tüm kontroller yeşil." : "Bazı kontrollerde uyarı var.";
    });
    setBusy(false);
  }

  async function handleRunSync() {
    setBusy(true);
    await pushActivity("Antigravity ile senkronize ediliyor", async () => {
      const res = await apiFetch<{ doctor: DoctorReport }>("/api/actions/sync", { method: "POST" });
      setDoctor(res.doctor);
      await refreshCore();
      return "Skill, workflow ve MCP ayarları eşitlendi.";
    });
    setBusy(false);
  }

  async function handleCheckUpdates() {
    setBusy(true);
    await pushActivity("GitHub sürümleri denetleniyor", async () => {
      const res = await apiFetch<{ release: ReleaseInfo }>("/api/updates/check");
      setRelease(res.release);
      return res.release.update_available
        ? `Yeni sürüm bulundu: v${res.release.latest_version}`
        : res.release.message || `Güncel (v${res.release.local_version})`;
    });
    setBusy(false);
  }

  function navigateTo(target: NavSection, payload?: string) {
    setSection(target);
    setSectionPayload(payload);
    setNavOpen(false);
  }

  const sectionLabel = NAV_ITEMS.find((n) => n.id === section)?.label ?? "";

  return (
    <div className="flex min-h-screen bg-canvas text-fg">
      <a href="#main" className="skip-link">
        İçeriğe geç
      </a>

      {/* Mobile top bar */}
      <header className="fixed inset-x-0 top-0 z-30 flex h-12 items-center gap-3 border-b border-hairline bg-sidebar px-3 lg:hidden">
        <button
          type="button"
          aria-label="Menüyü aç"
          aria-expanded={navOpen}
          aria-controls="primary-sidebar"
          onClick={() => setNavOpen(true)}
          className="inline-flex h-9 w-9 items-center justify-center rounded-lg border border-hairline text-fg-soft hover:bg-white/[0.05]"
        >
          <Menu className="h-4 w-4" strokeWidth={1.5} />
        </button>
        <span className="text-sm font-medium tracking-tight">engram-hub</span>
        <span className="truncate text-xs text-fg-2">{sectionLabel}</span>
        <button
          type="button"
          aria-label="Komut paletini aç"
          onClick={() => setPaletteOpen(true)}
          className="ml-auto inline-flex h-9 w-9 items-center justify-center rounded-lg border border-hairline text-fg-soft hover:bg-white/[0.05]"
        >
          <Search className="h-4 w-4" strokeWidth={1.5} />
        </button>
      </header>

      {navOpen && (
        <button
          type="button"
          aria-label="Menüyü kapat"
          tabIndex={-1}
          onClick={() => setNavOpen(false)}
          className="fixed inset-0 z-40 bg-black/60 lg:hidden"
        />
      )}

      {/* Quiet Chrome Sidebar: fixed rail on lg+, off-canvas drawer below */}
      <aside
        id="primary-sidebar"
        className={`fixed inset-y-0 left-0 z-50 flex w-60 shrink-0 flex-col border-r border-hairline bg-sidebar px-3 py-4 transition-transform duration-200 lg:sticky lg:top-0 lg:z-auto lg:h-screen lg:translate-x-0 ${
          navOpen ? "translate-x-0" : "-translate-x-full"
        }`}
      >
        <div className="flex items-center justify-between px-2 pb-4">
          <div className="flex items-center gap-2">
            <span className="inline-flex h-6 w-6 items-center justify-center rounded-md border border-strong bg-elevated font-mono text-xs font-medium text-fg">
              E
            </span>
            <span className="text-sm font-medium tracking-tight text-fg">engram-hub</span>
          </div>
          <span className="font-mono text-[10px] text-fg-muted tabular-nums">
            {overview ? `v${overview.version}` : "v…"}
          </span>
        </div>

        <button
          type="button"
          onClick={() => setPaletteOpen(true)}
          className="mb-4 flex w-full items-center justify-between rounded-lg border border-hairline bg-surface px-2.5 py-2 text-xs text-fg-2 hover:border-strong hover:text-fg transition-colors duration-150"
        >
          <span className="flex items-center gap-2">
            <Search className="h-3.5 w-3.5" strokeWidth={1.5} />
            Hızlı ara...
          </span>
          <kbd className="rounded border border-hairline bg-canvas px-1.5 py-0.5 font-mono text-[10px] text-fg-muted">
            Ctrl K
          </kbd>
        </button>

        <nav className="flex-1 space-y-1" aria-label="Ana menü">
          {NAV_ITEMS.map((item) => {
            const Icon = item.icon;
            const active = section === item.id;
            return (
              <button
                key={item.id}
                type="button"
                aria-current={active ? "page" : undefined}
                onClick={() => navigateTo(item.id)}
                className={`flex w-full items-center gap-2.5 rounded-lg px-2.5 py-2 text-left text-xs font-medium transition-colors duration-100 ${
                  active
                    ? "bg-elevated text-fg border border-hairline"
                    : "text-fg-2 border border-transparent hover:bg-white/[0.04] hover:text-fg"
                }`}
              >
                <Icon
                  className={`h-4 w-4 ${active ? "text-signal" : "text-fg-muted"}`}
                  strokeWidth={1.5}
                />
                <span>{item.label}</span>
              </button>
            );
          })}
        </nav>

        <div className="mt-4 border-t border-soft pt-3 px-2 text-[11px] text-fg-muted flex items-center justify-between">
          <span>127.0.0.1 yerel</span>
          <span className="inline-flex items-center gap-1.5 font-mono text-ok-fg">
            <span className="h-1.5 w-1.5 rounded-full bg-ok" />
            Kilitli
          </span>
        </div>
      </aside>

      {/* Main Content */}
      <main
        id="main"
        ref={mainRef}
        tabIndex={-1}
        className="min-w-0 flex-1 px-4 pb-8 pt-16 outline-none sm:px-6 lg:px-8 lg:pt-6"
      >
        <div className="mx-auto max-w-[1440px]">
          {section === "overview" && (
            <OverviewView
              overview={overview}
              doctor={doctor}
              release={release}
              busy={busy}
              onSync={handleRunSync}
              onDoctor={handleRunDoctor}
              onCheckUpdates={handleCheckUpdates}
              onNavigate={(s) => navigateTo(s)}
            />
          )}
          {section === "audit" && (
            <AuditCenterView
              repoRoot={overview?.repo_root || "."}
              onRefreshCore={refreshCore}
              onActivity={pushActivity}
            />
          )}
          {section === "store" && (
            <StoreView catalog={catalog} onRefresh={refreshCore} onActivity={pushActivity} />
          )}
          {section === "skills" && (
            <SkillsView
              skills={skills}
              workflows={workflows}
              initialSkillId={sectionPayload}
              onRefresh={refreshCore}
              onActivity={pushActivity}
            />
          )}
          {section === "studio" && (
            <StudioView repoRoot={overview?.repo_root || "."} onActivity={pushActivity} />
          )}
          {section === "brain" && (
            <BrainView
              initialQuery={sectionPayload || ""}
              onRefreshOverview={refreshCore}
              onActivity={pushActivity}
            />
          )}
          {section === "settings" && (
            <SettingsView skills={skills} onRefreshAll={refreshCore} onActivity={pushActivity} />
          )}
        </div>
      </main>

      {/* Global Ctrl+K Command Palette */}
      <CommandPalette
        open={paletteOpen}
        onClose={() => setPaletteOpen(false)}
        skills={skills}
        onNavigate={navigateTo}
        onRunDoctor={handleRunDoctor}
        onRunSync={handleRunSync}
      />

      {/* Bottom-Right Live Activity Drawer */}
      {activities.length > 0 && (
        <div
          className="fixed bottom-4 right-4 z-40 w-[calc(100vw-2rem)] max-w-80 space-y-2"
          aria-live="polite"
          aria-label="Canlı işlem bildirimleri"
        >
          {activities.slice(0, 3).map((act) => (
            <div
              key={act.id}
              className="flex items-start gap-2.5 rounded-xl border border-hairline bg-surface p-3 text-xs"
            >
              {act.status === "running" && (
                <Loader2 className="h-4 w-4 animate-spin text-signal shrink-0 mt-0.5" strokeWidth={1.5} />
              )}
              {act.status === "success" && (
                <CheckCircle2 className="h-4 w-4 text-ok shrink-0 mt-0.5" strokeWidth={1.5} />
              )}
              {act.status === "error" && (
                <XCircle className="h-4 w-4 text-danger shrink-0 mt-0.5" strokeWidth={1.5} />
              )}
              <div className="min-w-0 flex-1">
                <div className="flex items-center justify-between gap-2">
                  <span className="font-medium text-fg truncate">{act.title}</span>
                  <span className="font-mono text-[10px] text-fg-muted">{act.timestamp}</span>
                </div>
                {act.detail && <p className="mt-0.5 text-fg-2 break-words">{act.detail}</p>}
              </div>
              <button
                type="button"
                aria-label="Bildirimi kapat"
                onClick={() => setActivities((prev) => prev.filter((x) => x.id !== act.id))}
                className="text-fg-muted hover:text-fg"
              >
                <X className="h-3.5 w-3.5" strokeWidth={1.5} />
              </button>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
