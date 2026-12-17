import { useCallback, useEffect, useState } from "react";
import {
  Activity,
  BookOpen,
  Brain,
  CheckCircle2,
  Loader2,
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
    function onKeyDown(e: KeyboardEvent) {
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        setPaletteOpen((v) => !v);
      }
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
  }

  return (
    <div className="flex min-h-screen bg-[#08090B] text-[#F4F5F7]">
      {/* Quiet Chrome Fixed Sidebar */}
      <aside className="sticky top-0 flex h-screen w-60 shrink-0 flex-col border-r border-white/[0.08] bg-[#0B0C0F] px-3 py-4">
        <div className="flex items-center justify-between px-2 pb-4">
          <div className="flex items-center gap-2">
            <span className="inline-flex h-6 w-6 items-center justify-center rounded-md border border-white/[0.14] bg-[#171A20] font-mono text-xs font-medium text-[#F4F5F7]">
              E
            </span>
            <span className="text-sm font-medium tracking-tight text-[#F4F5F7]">engram-hub</span>
          </div>
          <span className="font-mono text-[10px] text-[#6B7280] tabular-nums">
            v{overview?.version ?? "1.0.0"}
          </span>
        </div>

        <button
          type="button"
          onClick={() => setPaletteOpen(true)}
          className="mb-4 flex w-full items-center justify-between rounded-lg border border-white/[0.08] bg-[#101216] px-2.5 py-2 text-xs text-[#9CA3AF] hover:border-white/[0.16] hover:text-[#F4F5F7] transition-colors duration-150"
        >
          <span className="flex items-center gap-2">
            <Search className="h-3.5 w-3.5" strokeWidth={1.5} />
            Hızlı ara...
          </span>
          <kbd className="rounded border border-white/[0.1] bg-[#08090B] px-1.5 py-0.5 font-mono text-[10px] text-[#6B7280]">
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
                onClick={() => navigateTo(item.id)}
                className={`flex w-full items-center gap-2.5 rounded-lg px-2.5 py-2 text-left text-xs font-medium transition-colors duration-100 ${
                  active
                    ? "bg-[#171A20] text-[#F4F5F7] border border-white/[0.08]"
                    : "text-[#9CA3AF] border border-transparent hover:bg-white/[0.04] hover:text-[#F4F5F7]"
                }`}
              >
                <Icon
                  className={`h-4 w-4 ${active ? "text-[#38BDF8]" : "text-[#6B7280]"}`}
                  strokeWidth={1.5}
                />
                <span>{item.label}</span>
              </button>
            );
          })}
        </nav>

        <div className="mt-4 border-t border-white/[0.06] pt-3 px-2 text-[11px] text-[#6B7280] flex items-center justify-between">
          <span>127.0.0.1 yerel</span>
          <span className="inline-flex items-center gap-1.5 font-mono text-[#4ADE80]">
            <span className="h-1.5 w-1.5 rounded-full bg-[#22C55E]" />
            Kilitli
          </span>
        </div>
      </aside>

      {/* Main Content */}
      <main className="flex-1 overflow-y-auto px-6 py-6 lg:px-8">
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
          className="fixed bottom-4 right-4 z-40 w-80 space-y-2"
          aria-live="polite"
          aria-label="Canlı işlem bildirimleri"
        >
          {activities.slice(0, 3).map((act) => (
            <div
              key={act.id}
              className="flex items-start gap-2.5 rounded-xl border border-white/[0.1] bg-[#101216] p-3 text-xs"
            >
              {act.status === "running" && (
                <Loader2 className="h-4 w-4 animate-spin text-[#38BDF8] shrink-0 mt-0.5" strokeWidth={1.5} />
              )}
              {act.status === "success" && (
                <CheckCircle2 className="h-4 w-4 text-[#22C55E] shrink-0 mt-0.5" strokeWidth={1.5} />
              )}
              {act.status === "error" && (
                <XCircle className="h-4 w-4 text-[#EF4444] shrink-0 mt-0.5" strokeWidth={1.5} />
              )}
              <div className="min-w-0 flex-1">
                <div className="flex items-center justify-between gap-2">
                  <span className="font-medium text-[#F4F5F7] truncate">{act.title}</span>
                  <span className="font-mono text-[10px] text-[#6B7280]">{act.timestamp}</span>
                </div>
                {act.detail && <p className="mt-0.5 text-[#9CA3AF] break-words">{act.detail}</p>}
              </div>
              <button
                type="button"
                aria-label="Bildirimi kapat"
                onClick={() => setActivities((prev) => prev.filter((x) => x.id !== act.id))}
                className="text-[#6B7280] hover:text-[#F4F5F7]"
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
