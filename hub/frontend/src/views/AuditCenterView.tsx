import { useEffect, useMemo, useState } from "react";
import { Download, GitBranch, Layers, Play, ShieldAlert, Sparkles } from "lucide-react";
import { apiFetch } from "../api";

interface AuditFinding {
  id: string;
  severity: "critical" | "high" | "medium" | "low" | "info";
  category: string;
  file: string;
  line: number;
  rule: string;
  message: string;
  suggestion: string;
  snippet: string;
}

interface AuditReport {
  tool: string;
  version: string;
  target: string;
  project_name?: string;
  score: number;
  summary: Record<string, number>;
  auditors_run?: string[];
  sub_scores?: Record<string, number>;
  findings: AuditFinding[];
}

interface AuditRunRecord {
  id: number;
  project_name: string;
  mode: string;
  score: number;
  summary: Record<string, number>;
  created_at: string;
}

interface ProfileDef {
  name: string;
  title: string;
  description: string;
  skills: string[];
  auditors: string[];
}

interface RecommendResult {
  project_name: string;
  detected_stack: string[];
  recommended_profile: string;
  profile_title: string;
  recommended_skills: string[];
  recommended_auditors: string[];
}

interface Props {
  repoRoot: string;
  onRefreshCore: () => void;
  onActivity: (title: string, fn: () => Promise<string | void>) => Promise<void>;
}

export function AuditCenterView({ repoRoot, onRefreshCore, onActivity }: Props) {
  const [targetPath, setTargetPath] = useState(repoRoot || ".");
  const [mode, setMode] = useState<"quick" | "full">("quick");
  const [availableAuditors, setAvailableAuditors] = useState<string[]>([]);
  const [selectedAuditors, setSelectedAuditors] = useState<string[]>([]);
  const [report, setReport] = useState<AuditReport | null>(null);
  const [history, setHistory] = useState<AuditRunRecord[]>([]);
  const [sevFilter, setSevFilter] = useState("all");
  const [catFilter, setCatFilter] = useState("all");
  const [busy, setBusy] = useState(false);

  // Profiles, Recommender, IDE Export & Hooks
  const [activeProfile, setActiveProfile] = useState("all");
  const [profiles, setProfiles] = useState<Record<string, ProfileDef>>({});
  const [recommendation, setRecommendation] = useState<RecommendResult | null>(null);
  const [exportIde, setExportIde] = useState<"cursor" | "claude" | "agents">("cursor");
  const [exportDir, setExportDir] = useState("");

  useEffect(() => {
    if (repoRoot && targetPath === ".") setTargetPath(repoRoot);
  }, [repoRoot, targetPath]);

  async function loadMeta() {
    const [aud, hist, prof] = await Promise.all([
      apiFetch<{ auditors: string[] }>("/api/audit/auditors"),
      apiFetch<AuditRunRecord[]>("/api/audit/history?limit=12"),
      apiFetch<{ active_profile: string; profiles: Record<string, ProfileDef> }>("/api/profiles"),
    ]);
    setAvailableAuditors(aud.auditors || []);
    setHistory(hist || []);
    setActiveProfile(prof.active_profile || "all");
    setProfiles(prof.profiles || {});
  }

  useEffect(() => {
    loadMeta();
  }, []);

  async function runAuditNow() {
    setBusy(true);
    await onActivity(`Denetim çalıştırılıyor (${selectedAuditors.length ? "özel" : mode})`, async () => {
      const res = await apiFetch<{ report: AuditReport }>("/api/audit/run", {
        method: "POST",
        body: JSON.stringify({
          target_path: targetPath,
          mode,
          only: selectedAuditors.length ? selectedAuditors : null,
          record: true,
          export_format: "json",
        }),
      });
      setReport(res.report);
      await loadMeta();
      return `Skor: ${res.report.score}/100 (${res.report.findings.length} bulgu)`;
    });
    setBusy(false);
  }

  async function exportReport(fmt: "json" | "markdown" | "sarif") {
    const res = await apiFetch<{ report: AuditReport; exported_text: string }>("/api/audit/run", {
      method: "POST",
      body: JSON.stringify({
        target_path: targetPath,
        mode,
        only: selectedAuditors.length ? selectedAuditors : null,
        record: false,
        export_format: fmt,
      }),
    });
    const text = fmt === "json" ? JSON.stringify(res.report, null, 2) : res.exported_text;
    const ext = fmt === "markdown" ? "md" : fmt === "sarif" ? "sarif.json" : "json";
    const blob = new Blob([text], { type: "text/plain;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `engram-audit.${ext}`;
    a.click();
    URL.revokeObjectURL(url);
  }

  async function handleRecommend() {
    await onActivity("Yığın & profil önerisi hesaplanıyor", async () => {
      const res = await apiFetch<RecommendResult>("/api/recommend", {
        method: "POST",
        body: JSON.stringify({ target_path: targetPath }),
      });
      setRecommendation(res);
      return `Önerilen profil: ${res.recommended_profile}`;
    });
  }

  async function handleActivateProfile(name: string) {
    await onActivity(`Profil aktif ediliyor: ${name}`, async () => {
      await apiFetch("/api/profiles/activate", {
        method: "POST",
        body: JSON.stringify({ profile: name }),
      });
      setActiveProfile(name);
      onRefreshCore();
      return `${name} profili Antigravity ile eşitlendi.`;
    });
  }

  async function handleIdeExport() {
    const dest = exportDir.trim() || targetPath;
    await onActivity(`${exportIde} için kurallar dışa aktarılıyor`, async () => {
      const res = await apiFetch<{ skills_exported: number; files_written: number }>("/api/ide/export", {
        method: "POST",
        body: JSON.stringify({ target_path: dest, ide: exportIde, profile: activeProfile }),
      });
      return `${res.skills_exported} skill (${res.files_written} dosya) üretildi.`;
    });
  }

  async function handleHook(action: "install" | "uninstall") {
    await onActivity(`Git pre-commit hook (${action})`, async () => {
      await apiFetch("/api/hooks/manage", {
        method: "POST",
        body: JSON.stringify({ target_path: targetPath, action }),
      });
      return action === "install" ? "Pre-commit güvenlik kancası kuruldu." : "Pre-commit kancası kaldırıldı.";
    });
  }

  const filteredFindings = useMemo(() => {
    if (!report) return [];
    return report.findings.filter((f) => {
      if (sevFilter !== "all" && f.severity !== sevFilter) return false;
      if (catFilter !== "all" && f.category !== catFilter) return false;
      return true;
    });
  }, [report, sevFilter, catFilter]);

  const toggleAuditor = (name: string) => {
    setSelectedAuditors((prev) => (prev.includes(name) ? prev.filter((x) => x !== name) : [...prev, name]));
  };

  return (
    <div className="space-y-6">
      <div className="border-b border-white/[0.08] pb-5">
        <h1 className="text-2xl font-medium tracking-tight text-[#F4F5F7]">Audit Center & Profiller</h1>
        <p className="mt-1 text-sm text-[#9CA3AF]">
          Çok dilli statik denetleyiciler (JSON / Markdown / SARIF), akıllı profil önerici, IDE dışa aktarım ve Git kancaları
        </p>
      </div>

      {/* Runner Controls */}
      <div className="rounded-xl border border-white/[0.08] bg-[#101216] p-5 space-y-4">
        <div className="flex flex-wrap gap-2">
          <input
            value={targetPath}
            onChange={(e) => setTargetPath(e.target.value)}
            placeholder="Denetlenecek proje klasörü yolu"
            className="flex-1 min-w-[260px] rounded-lg border border-white/[0.08] bg-[#0B0C0F] px-3 py-2 font-mono text-xs text-[#F4F5F7]"
          />
          <select
            aria-label="Denetim modu"
            value={mode}
            onChange={(e) => setMode(e.target.value as "quick" | "full")}
            className="rounded-lg border border-white/[0.08] bg-[#0B0C0F] px-3 py-2 text-xs text-[#F4F5F7]"
          >
            <option value="quick">Hızlı (Quick)</option>
            <option value="full">Tam (Full)</option>
          </select>
          <button
            type="button"
            disabled={busy}
            onClick={runAuditNow}
            className="inline-flex items-center gap-1.5 rounded-lg bg-[#F4F5F7] px-4 py-2 text-xs font-medium text-[#090A0C] hover:bg-white disabled:opacity-50"
          >
            <Play className="h-3.5 w-3.5" strokeWidth={1.5} />
            Denetimi Başlat
          </button>
          <button
            type="button"
            onClick={handleRecommend}
            className="inline-flex items-center gap-1.5 rounded-lg border border-white/[0.12] bg-[#171A20] px-3.5 py-2 text-xs font-medium text-[#38BDF8] hover:bg-white/[0.1]"
          >
            <Sparkles className="h-3.5 w-3.5" strokeWidth={1.5} />
            Yığın & Profil Öner
          </button>
        </div>

        <div className="flex flex-wrap gap-1.5">
          {availableAuditors.map((aud) => {
            const active = selectedAuditors.includes(aud);
            return (
              <button
                key={aud}
                type="button"
                onClick={() => toggleAuditor(aud)}
                className={`rounded-md border px-2 py-1 font-mono text-[11px] transition-colors duration-100 ${
                  active
                    ? "border-[#38BDF8]/50 bg-[#38BDF8]/15 text-[#38BDF8]"
                    : "border-white/[0.08] bg-[#0B0C0F] text-[#9CA3AF] hover:text-[#F4F5F7]"
                }`}
              >
                {aud}
              </button>
            );
          })}
        </div>

        {recommendation && (
          <div className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-[#38BDF8]/30 bg-[#38BDF8]/10 p-3 text-xs">
            <div>
              <span className="font-medium text-[#F4F5F7]">
                Önerilen Profil: <span className="font-mono text-[#38BDF8]">{recommendation.recommended_profile}</span>
              </span>
              <span className="ml-2 text-[#D1D5DB]">
                ({recommendation.detected_stack.join(", ") || "Genel"}) · {recommendation.recommended_skills.length} skill
              </span>
            </div>
            <button
              type="button"
              onClick={() => handleActivateProfile(recommendation.recommended_profile)}
              className="rounded-md bg-[#F4F5F7] px-3 py-1.5 text-xs font-medium text-[#090A0C]"
            >
              Tek Tıkla Aktif Et
            </button>
          </div>
        )}
      </div>

      {/* Results & History */}
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-12">
        <div className="rounded-xl border border-white/[0.08] bg-[#101216] p-5 space-y-4 lg:col-span-8">
          <div className="flex flex-wrap items-center justify-between gap-3 border-b border-white/[0.06] pb-3">
            <div className="flex items-center gap-2">
              <ShieldAlert className="h-4 w-4 text-[#9CA3AF]" strokeWidth={1.5} />
              <h2 className="text-sm font-medium text-[#F4F5F7]">Denetim Bulguları</h2>
              {report && (
                <span className="rounded border border-white/[0.1] bg-[#171A20] px-2 py-0.5 font-mono text-xs text-[#F4F5F7] tabular-nums">
                  {report.score}/100
                </span>
              )}
            </div>
            {report && (
              <div className="flex items-center gap-1.5">
                {(["json", "markdown", "sarif"] as const).map((fmt) => (
                  <button
                    key={fmt}
                    type="button"
                    onClick={() => exportReport(fmt)}
                    className="inline-flex items-center gap-1 rounded border border-white/[0.1] bg-[#0B0C0F] px-2 py-1 font-mono text-[11px] uppercase text-[#D1D5DB] hover:bg-white/[0.08]"
                  >
                    <Download className="h-3 w-3" strokeWidth={1.5} />
                    {fmt}
                  </button>
                ))}
              </div>
            )}
          </div>

          {report && (
            <div className="flex flex-wrap items-center gap-2 text-xs">
              <select
                aria-label="Önem filtresi"
                value={sevFilter}
                onChange={(e) => setSevFilter(e.target.value)}
                className="rounded border border-white/[0.08] bg-[#0B0C0F] px-2.5 py-1 text-xs text-[#D1D5DB]"
              >
                <option value="all">Tüm önemler ({report.findings.length})</option>
                <option value="critical">critical ({report.summary.critical || 0})</option>
                <option value="high">high ({report.summary.high || 0})</option>
                <option value="medium">medium ({report.summary.medium || 0})</option>
                <option value="low">low ({report.summary.low || 0})</option>
                <option value="info">info ({report.summary.info || 0})</option>
              </select>
              <select
                aria-label="Kategori filtresi"
                value={catFilter}
                onChange={(e) => setCatFilter(e.target.value)}
                className="rounded border border-white/[0.08] bg-[#0B0C0F] px-2.5 py-1 text-xs text-[#D1D5DB]"
              >
                <option value="all">Tüm kategoriler</option>
                {Array.from(new Set(report.findings.map((f) => f.category))).map((c) => (
                  <option key={c} value={c}>
                    {c}
                  </option>
                ))}
              </select>
            </div>
          )}

          {!report ? (
            <p className="py-10 text-center text-xs text-[#6B7280]">
              Bir klasör seçip Denetimi Başlat butonuna basın.
            </p>
          ) : filteredFindings.length === 0 ? (
            <p className="py-6 text-center text-xs text-[#4ADE80]">Seçili filtrede bulgu yok.</p>
          ) : (
            <div className="max-h-96 overflow-y-auto space-y-2 pr-1">
              {filteredFindings.slice(0, 80).map((f, idx) => (
                <div key={`${f.id}-${idx}`} className="rounded-lg border border-white/[0.08] bg-[#0B0C0F] p-3 text-xs space-y-1">
                  <div className="flex items-center justify-between gap-2 font-mono text-[11px]">
                    <span className="text-[#F4F5F7]">
                      {f.rule} · {f.file}:{f.line}
                    </span>
                    <span
                      className={`uppercase ${
                        f.severity === "critical" || f.severity === "high"
                          ? "text-[#F87171]"
                          : f.severity === "medium"
                            ? "text-[#FBBF24]"
                            : "text-[#9CA3AF]"
                      }`}
                    >
                      {f.severity}
                    </span>
                  </div>
                  <p className="text-[#D1D5DB]">{f.message}</p>
                  {f.suggestion && <p className="text-[11px] text-[#6B7280]">{f.suggestion}</p>}
                </div>
              ))}
            </div>
          )}
        </div>

        {/* Right column: Audit Score History + Profiles + IDE Export / Hooks */}
        <div className="space-y-4 lg:col-span-4">
          <div className="rounded-xl border border-white/[0.08] bg-[#101216] p-4 space-y-3">
            <h2 className="text-sm font-medium text-[#F4F5F7]">Geçmiş Denetim Puanları</h2>
            {history.length === 0 ? (
              <p className="text-xs text-[#6B7280]">Henüz kayıtlı denetim yok.</p>
            ) : (
              <div className="space-y-2">
                {history.slice(0, 6).map((h) => (
                  <div key={h.id} className="space-y-1 text-xs">
                    <div className="flex justify-between font-mono text-[11px] tabular-nums">
                      <span className="truncate text-[#D1D5DB]">{h.project_name} ({h.mode})</span>
                      <span className="text-[#38BDF8]">{h.score}/100</span>
                    </div>
                    <div className="h-1.5 w-full rounded bg-[#0B0C0F]">
                      <div
                        className="h-1.5 rounded bg-[#38BDF8]"
                        style={{ width: `${Math.max(4, h.score)}%` }}
                      />
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>

          <div className="rounded-xl border border-white/[0.08] bg-[#101216] p-4 space-y-3">
            <div className="flex items-center gap-2">
              <Layers className="h-4 w-4 text-[#9CA3AF]" strokeWidth={1.5} />
              <h2 className="text-sm font-medium text-[#F4F5F7]">Aktif Profil: {activeProfile}</h2>
            </div>
            <div className="flex flex-wrap gap-1.5">
              {Object.keys(profiles).map((pname) => (
                <button
                  key={pname}
                  type="button"
                  onClick={() => handleActivateProfile(pname)}
                  className={`rounded-md border px-2 py-1 font-mono text-[11px] transition-colors duration-100 ${
                    activeProfile === pname
                      ? "border-[#22C55E]/40 bg-[#22C55E]/15 text-[#4ADE80]"
                      : "border-white/[0.08] bg-[#0B0C0F] text-[#9CA3AF] hover:text-[#F4F5F7]"
                  }`}
                >
                  {pname}
                </button>
              ))}
            </div>
          </div>

          <div className="rounded-xl border border-white/[0.08] bg-[#101216] p-4 space-y-3">
            <div className="flex items-center gap-2">
              <GitBranch className="h-4 w-4 text-[#9CA3AF]" strokeWidth={1.5} />
              <h2 className="text-sm font-medium text-[#F4F5F7]">IDE Export & Pre-Commit Hook</h2>
            </div>
            <div className="flex gap-2">
              <select
                aria-label="Hedef IDE"
                value={exportIde}
                onChange={(e) => setExportIde(e.target.value as "cursor" | "claude" | "agents")}
                className="rounded border border-white/[0.08] bg-[#0B0C0F] px-2 py-1.5 text-xs text-[#F4F5F7]"
              >
                <option value="cursor">Cursor (.cursor/rules)</option>
                <option value="claude">Claude Code</option>
                <option value="agents">AGENTS.md</option>
              </select>
              <button
                type="button"
                onClick={handleIdeExport}
                className="flex-1 rounded border border-white/[0.12] bg-[#171A20] px-2.5 py-1.5 text-xs text-[#F4F5F7] hover:bg-white/[0.1]"
              >
                Dışa Aktar
              </button>
            </div>
            <input
              value={exportDir}
              onChange={(e) => setExportDir(e.target.value)}
              placeholder="Export hedef klasör (boş = üstteki yol)"
              className="w-full rounded border border-white/[0.08] bg-[#0B0C0F] px-2.5 py-1.5 font-mono text-[11px] text-[#F4F5F7]"
            />
            <div className="flex gap-2 pt-1">
              <button
                type="button"
                onClick={() => handleHook("install")}
                className="flex-1 rounded border border-white/[0.12] bg-[#0B0C0F] py-1.5 text-xs text-[#4ADE80] hover:bg-white/[0.06]"
              >
                Hook Kur
              </button>
              <button
                type="button"
                onClick={() => handleHook("uninstall")}
                className="flex-1 rounded border border-white/[0.12] bg-[#0B0C0F] py-1.5 text-xs text-[#9CA3AF] hover:bg-white/[0.06]"
              >
                Hook Kaldır
              </button>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
