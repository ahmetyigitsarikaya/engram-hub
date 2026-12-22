import { useEffect, useMemo, useState } from "react";
import { Download, GitBranch, Layers, Play, ShieldAlert, Sparkles } from "lucide-react";
import { apiFetch } from "../api";
import { useI18n } from "../i18n/I18nContext";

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
  const { t } = useI18n();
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
    await onActivity(t("audit.actRunning", { scope: selectedAuditors.length ? t("audit.scopeCustom") : mode }), async () => {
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
      return t("audit.actResult", { score: res.report.score, count: res.report.findings.length });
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
    await onActivity(t("audit.actRecommending"), async () => {
      const res = await apiFetch<RecommendResult>("/api/recommend", {
        method: "POST",
        body: JSON.stringify({ target_path: targetPath }),
      });
      setRecommendation(res);
      return t("audit.actRecommended", { profile: res.recommended_profile });
    });
  }

  async function handleActivateProfile(name: string) {
    await onActivity(t("audit.actActivating", { name }), async () => {
      await apiFetch("/api/profiles/activate", {
        method: "POST",
        body: JSON.stringify({ profile: name }),
      });
      setActiveProfile(name);
      onRefreshCore();
      return t("audit.actActivated", { name });
    });
  }

  async function handleIdeExport() {
    const dest = exportDir.trim() || targetPath;
    await onActivity(t("audit.actExporting", { ide: exportIde }), async () => {
      const res = await apiFetch<{ skills_exported: number; files_written: number }>("/api/ide/export", {
        method: "POST",
        body: JSON.stringify({ target_path: dest, ide: exportIde, profile: activeProfile }),
      });
      return t("audit.actExported", { skills: res.skills_exported, files: res.files_written });
    });
  }

  async function handleHook(action: "install" | "uninstall") {
    await onActivity(t("audit.actHook", { action }), async () => {
      await apiFetch("/api/hooks/manage", {
        method: "POST",
        body: JSON.stringify({ target_path: targetPath, action }),
      });
      return action === "install" ? t("audit.actHookInstalled") : t("audit.actHookRemoved");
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
      <div className="border-b border-hairline pb-5">
        <h1 className="text-2xl font-medium tracking-tight text-fg">{t("audit.title")}</h1>
        <p className="mt-1 text-sm text-fg-2">
          {t("audit.subtitle")}
        </p>
      </div>

      {/* Runner Controls */}
      <div className="rounded-xl border border-hairline bg-surface p-5 space-y-4">
        <div className="flex flex-wrap gap-2">
          <input aria-label={t("audit.pathLabel")}
            value={targetPath}
            onChange={(e) => setTargetPath(e.target.value)}
            placeholder={t("audit.pathLabel")}
            className="flex-1 min-w-[260px] rounded-lg border border-hairline bg-sidebar px-3 py-2 font-mono text-xs text-fg"
          />
          <select
            aria-label={t("audit.modeLabel")}
            value={mode}
            onChange={(e) => setMode(e.target.value as "quick" | "full")}
            className="rounded-lg border border-hairline bg-sidebar px-3 py-2 text-xs text-fg"
          >
            <option value="quick">{t("audit.modeQuick")}</option>
            <option value="full">{t("audit.modeFull")}</option>
          </select>
          <button
            type="button"
            disabled={busy}
            onClick={runAuditNow}
            className="inline-flex items-center gap-1.5 rounded-lg bg-fg px-4 py-2 text-xs font-medium text-recess hover:bg-white disabled:opacity-50"
          >
            <Play className="h-3.5 w-3.5" strokeWidth={1.5} />
            {t("audit.runBtn")}
          </button>
          <button
            type="button"
            onClick={handleRecommend}
            className="inline-flex items-center gap-1.5 rounded-lg border border-strong bg-elevated px-3.5 py-2 text-xs font-medium text-signal hover:bg-white/[0.1]"
          >
            <Sparkles className="h-3.5 w-3.5" strokeWidth={1.5} />
            {t("audit.recommendBtn")}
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
                    ? "border-signal/50 bg-signal/15 text-signal"
                    : "border-hairline bg-sidebar text-fg-2 hover:text-fg"
                }`}
              >
                {aud}
              </button>
            );
          })}
        </div>

        {recommendation && (
          <div className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-signal/30 bg-signal/10 p-3 text-xs">
            <div>
              <span className="font-medium text-fg">
                {t("audit.recommendedProfile")} <span className="font-mono text-signal">{recommendation.recommended_profile}</span>
              </span>
              <span className="ml-2 text-fg-soft">
                ({recommendation.detected_stack.join(", ") || t("audit.genericStack")}) · {recommendation.recommended_skills.length} skill
              </span>
            </div>
            <button
              type="button"
              onClick={() => handleActivateProfile(recommendation.recommended_profile)}
              className="rounded-md bg-fg px-3 py-1.5 text-xs font-medium text-recess"
            >
              {t("audit.activateOnce")}
            </button>
          </div>
        )}
      </div>

      {/* Results & History */}
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-12">
        <div className="rounded-xl border border-hairline bg-surface p-5 space-y-4 lg:col-span-8">
          <div className="flex flex-wrap items-center justify-between gap-3 border-b border-soft pb-3">
            <div className="flex items-center gap-2">
              <ShieldAlert className="h-4 w-4 text-fg-2" strokeWidth={1.5} />
              <h2 className="text-sm font-medium text-fg">{t("audit.findingsTitle")}</h2>
              {report && (
                <span className="rounded border border-hairline bg-elevated px-2 py-0.5 font-mono text-xs text-fg tabular-nums">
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
                    className="inline-flex items-center gap-1 rounded border border-hairline bg-sidebar px-2 py-1 font-mono text-[11px] uppercase text-fg-soft hover:bg-white/[0.08]"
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
                aria-label={t("audit.severityFilter")}
                value={sevFilter}
                onChange={(e) => setSevFilter(e.target.value)}
                className="rounded border border-hairline bg-sidebar px-2.5 py-1 text-xs text-fg-soft"
              >
                <option value="all">{t("audit.allSeverities", { count: report.findings.length })}</option>
                <option value="critical">critical ({report.summary.critical || 0})</option>
                <option value="high">high ({report.summary.high || 0})</option>
                <option value="medium">medium ({report.summary.medium || 0})</option>
                <option value="low">low ({report.summary.low || 0})</option>
                <option value="info">info ({report.summary.info || 0})</option>
              </select>
              <select
                aria-label={t("audit.categoryFilter")}
                value={catFilter}
                onChange={(e) => setCatFilter(e.target.value)}
                className="rounded border border-hairline bg-sidebar px-2.5 py-1 text-xs text-fg-soft"
              >
                <option value="all">{t("audit.allCategories")}</option>
                {Array.from(new Set(report.findings.map((f) => f.category))).map((c) => (
                  <option key={c} value={c}>
                    {c}
                  </option>
                ))}
              </select>
            </div>
          )}

          {!report ? (
            <p className="py-10 text-center text-xs text-fg-muted">
              {t("audit.emptyPrompt")}
            </p>
          ) : filteredFindings.length === 0 ? (
            <p className="py-6 text-center text-xs text-ok-fg">{t("audit.noFindings")}</p>
          ) : (
            <div className="max-h-96 overflow-y-auto space-y-2 pr-1">
              {filteredFindings.slice(0, 80).map((f, idx) => (
                <div key={`${f.id}-${idx}`} className="rounded-lg border border-hairline bg-sidebar p-3 text-xs space-y-1">
                  <div className="flex items-center justify-between gap-2 font-mono text-[11px]">
                    <span className="text-fg">
                      {f.rule} · {f.file}:{f.line}
                    </span>
                    <span
                      className={`uppercase ${
                        f.severity === "critical" || f.severity === "high"
                          ? "text-danger-fg"
                          : f.severity === "medium"
                            ? "text-warn-fg"
                            : "text-fg-2"
                      }`}
                    >
                      {f.severity}
                    </span>
                  </div>
                  <p className="text-fg-soft">{f.message}</p>
                  {f.suggestion && <p className="text-[11px] text-fg-muted">{f.suggestion}</p>}
                </div>
              ))}
            </div>
          )}
        </div>

        {/* Right column: Audit Score History + Profiles + IDE Export / Hooks */}
        <div className="space-y-4 lg:col-span-4">
          <div className="rounded-xl border border-hairline bg-surface p-4 space-y-3">
            <h2 className="text-sm font-medium text-fg">{t("audit.historyTitle")}</h2>
            {history.length === 0 ? (
              <p className="text-xs text-fg-muted">{t("audit.historyEmpty")}</p>
            ) : (
              <div className="space-y-2">
                {history.slice(0, 6).map((h) => (
                  <div key={h.id} className="space-y-1 text-xs">
                    <div className="flex justify-between font-mono text-[11px] tabular-nums">
                      <span className="truncate text-fg-soft">{h.project_name} ({h.mode})</span>
                      <span className="text-signal">{h.score}/100</span>
                    </div>
                    <div className="h-1.5 w-full rounded bg-sidebar">
                      <div
                        className="h-1.5 rounded bg-signal"
                        style={{ width: `${Math.max(4, h.score)}%` }}
                      />
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>

          <div className="rounded-xl border border-hairline bg-surface p-4 space-y-3">
            <div className="flex items-center gap-2">
              <Layers className="h-4 w-4 text-fg-2" strokeWidth={1.5} />
              <h2 className="text-sm font-medium text-fg">{t("audit.activeProfile", { name: activeProfile })}</h2>
            </div>
            <div className="flex flex-wrap gap-1.5">
              {Object.keys(profiles).map((pname) => (
                <button
                  key={pname}
                  type="button"
                  onClick={() => handleActivateProfile(pname)}
                  className={`rounded-md border px-2 py-1 font-mono text-[11px] transition-colors duration-100 ${
                    activeProfile === pname
                      ? "border-ok/40 bg-ok/15 text-ok-fg"
                      : "border-hairline bg-sidebar text-fg-2 hover:text-fg"
                  }`}
                >
                  {pname}
                </button>
              ))}
            </div>
          </div>

          <div className="rounded-xl border border-hairline bg-surface p-4 space-y-3">
            <div className="flex items-center gap-2">
              <GitBranch className="h-4 w-4 text-fg-2" strokeWidth={1.5} />
              <h2 className="text-sm font-medium text-fg">{t("audit.ideTitle")}</h2>
            </div>
            <div className="flex gap-2">
              <select
                aria-label={t("audit.ideTargetLabel")}
                value={exportIde}
                onChange={(e) => setExportIde(e.target.value as "cursor" | "claude" | "agents")}
                className="rounded border border-hairline bg-sidebar px-2 py-1.5 text-xs text-fg"
              >
                <option value="cursor">Cursor (.cursor/rules)</option>
                <option value="claude">Claude Code</option>
                <option value="agents">AGENTS.md</option>
              </select>
              <button
                type="button"
                onClick={handleIdeExport}
                className="flex-1 rounded border border-strong bg-elevated px-2.5 py-1.5 text-xs text-fg hover:bg-white/[0.1]"
              >
                {t("audit.exportBtn")}
              </button>
            </div>
            <input aria-label={t("audit.exportPathLabel")}
              value={exportDir}
              onChange={(e) => setExportDir(e.target.value)}
              placeholder={t("audit.exportPathLabel")}
              className="w-full rounded border border-hairline bg-sidebar px-2.5 py-1.5 font-mono text-[11px] text-fg"
            />
            <div className="flex gap-2 pt-1">
              <button
                type="button"
                onClick={() => handleHook("install")}
                className="flex-1 rounded border border-strong bg-sidebar py-1.5 text-xs text-ok-fg hover:bg-white/[0.06]"
              >
                {t("audit.hookInstall")}
              </button>
              <button
                type="button"
                onClick={() => handleHook("uninstall")}
                className="flex-1 rounded border border-strong bg-sidebar py-1.5 text-xs text-fg-2 hover:bg-white/[0.06]"
              >
                {t("audit.hookRemove")}
              </button>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
