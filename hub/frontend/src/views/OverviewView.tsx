import { useEffect, useState } from "react";
import {
  Activity,
  ArrowUpRight,
  BarChart3,
  CheckCircle2,
  DownloadCloud,
  Layers,
  RefreshCw,
  ShieldCheck,
  XCircle,
} from "lucide-react";
import { apiFetch } from "../api";
import { useI18n } from "../i18n/I18nContext";
import type { DoctorReport, NavSection, OverviewData, ReleaseInfo, TelemetryData } from "../types";

interface Props {
  overview: OverviewData | null;
  doctor: DoctorReport | null;
  release: ReleaseInfo | null;
  busy: boolean;
  onSync: () => void;
  onDoctor: () => void;
  onCheckUpdates: () => void;
  onNavigate: (s: NavSection) => void;
}

export function OverviewView({
  overview,
  doctor,
  release,
  busy,
  onSync,
  onDoctor,
  onCheckUpdates,
  onNavigate,
}: Props) {
  const { t } = useI18n();
  const counts = overview?.counts;
  const connected = overview?.antigravity_installed ?? false;
  const [telemetry, setTelemetry] = useState<TelemetryData | null>(null);
  const [ideTargets, setIdeTargets] = useState<
    Array<{ id: string; name: string; detected: boolean; synced: boolean }>
  >([]);

  useEffect(() => {
    apiFetch<TelemetryData>("/api/telemetry").then(setTelemetry).catch(() => {});
    apiFetch<{ targets: Array<{ id: string; name: string; detected: boolean; synced: boolean }> }>(
      "/api/ide/targets",
    )
      .then((res) => setIdeTargets(res.targets || []))
      .catch(() => {});
  }, [overview?.counts.memories, overview?.counts.skills_active]);

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-start justify-between gap-4 border-b border-hairline pb-5">
        <div>
          <div className="flex items-center gap-2.5">
            <h1 className="text-2xl font-medium tracking-tight text-fg">{t("overview.title")}</h1>
            <span className="rounded border border-hairline bg-elevated px-2 py-0.5 font-mono text-xs text-fg-soft tabular-nums">
              v{overview?.version ?? "..."}
            </span>
            <span
              className={`inline-flex items-center gap-1.5 rounded border px-2 py-0.5 text-xs ${
                connected
                  ? "border-ok/30 bg-ok/10 text-ok-fg"
                  : "border-warn/30 bg-warn/10 text-warn-fg"
              }`}
            >
              <span
                className={`h-1.5 w-1.5 rounded-full ${connected ? "bg-ok" : "bg-warn"}`}
              />
              {connected ? t("overview.connected") : t("overview.pendingInstall")}
            </span>
          </div>
          <p className="mt-1 text-sm text-fg-2">{t("overview.subtitle")}</p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            disabled={busy}
            onClick={onSync}
            className="inline-flex items-center gap-2 rounded-lg bg-fg px-3.5 py-2 text-xs font-medium text-recess hover:bg-white disabled:opacity-50 transition-colors duration-150"
          >
            <RefreshCw className="h-3.5 w-3.5" strokeWidth={1.5} />
            {t("overview.syncBtn")}
          </button>
          <button
            type="button"
            disabled={busy}
            onClick={onDoctor}
            className="inline-flex items-center gap-2 rounded-lg border border-strong bg-surface px-3.5 py-2 text-xs font-medium text-fg hover:bg-elevated disabled:opacity-50 transition-colors duration-150"
          >
            <Activity className="h-3.5 w-3.5" strokeWidth={1.5} />
            {t("overview.doctorBtn")}
          </button>
          <button
            type="button"
            disabled={busy}
            onClick={onCheckUpdates}
            className="inline-flex items-center gap-2 rounded-lg border border-strong bg-surface px-3.5 py-2 text-xs font-medium text-fg-soft hover:bg-elevated disabled:opacity-50 transition-colors duration-150"
          >
            <DownloadCloud className="h-3.5 w-3.5" strokeWidth={1.5} />
            {t("overview.updatesBtn")}
          </button>
        </div>
      </div>

      {/* Compact telemetry strip */}
      <div className="grid grid-cols-2 gap-3 lg:grid-cols-5">
        <div className="rounded-xl border border-hairline bg-surface p-4">
          <p className="text-xs text-fg-2">{t("overview.activeSkills")}</p>
          <p className="mt-2 font-mono text-2xl font-medium text-fg tabular-nums">
            {counts ? `${counts.skills_active}/${counts.skills_total}` : "--"}
          </p>
          <p className="mt-1 text-xs text-fg-muted">{t("overview.multiIdeSynced")}</p>
        </div>

        <div className="rounded-xl border border-hairline bg-surface p-4">
          <p className="text-xs text-fg-2">{t("overview.workflowsLabel")}</p>
          <p className="mt-2 font-mono text-2xl font-medium text-fg tabular-nums">
            {counts?.workflows ?? "--"}
          </p>
          <p className="mt-1 text-xs text-fg-muted">{t("overview.workflowsSub")}</p>
        </div>

        <div className="rounded-xl border border-hairline bg-surface p-4">
          <p className="text-xs text-fg-2">{t("overview.toolsLabel")}</p>
          <p className="mt-2 font-mono text-2xl font-medium text-fg tabular-nums">
            {counts?.tools ?? "--"}
          </p>
          <p className="mt-1 text-xs text-fg-muted">{t("overview.toolsSub")}</p>
        </div>

        <div className="rounded-xl border border-hairline bg-surface p-4">
          <p className="text-xs text-fg-2">{t("overview.mcpLabel")}</p>
          <p className="mt-2 font-mono text-2xl font-medium text-fg tabular-nums">
            {counts?.mcp_servers ?? "--"}
          </p>
          <p className="mt-1 text-xs text-fg-muted">{t("overview.mcpSub")}</p>
        </div>

        <div className="col-span-2 rounded-xl border border-hairline bg-surface p-4 lg:col-span-1">
          <p className="text-xs text-fg-2">{t("overview.brainLabel")}</p>
          <p className="mt-2 font-mono text-2xl font-medium text-signal tabular-nums">
            {counts?.memories ?? "--"}
          </p>
          <p className="mt-1 font-mono text-xs text-fg-muted tabular-nums">
            {t("overview.linksCount", { count: counts?.links ?? 0 })}
          </p>
        </div>
      </div>

      {/* Connected Apps & Multi-IDE Status Strip */}
      {ideTargets.length > 0 && (
        <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-hairline bg-surface px-4 py-3">
          <div className="flex flex-wrap items-center gap-2">
            <span className="inline-flex items-center gap-1.5 text-xs font-medium text-fg-2">
              <Layers className="h-3.5 w-3.5 text-signal" strokeWidth={1.5} />
              {t("overview.connectedApps")}:
            </span>
            {ideTargets.map((ide) => (
              <span
                key={ide.id}
                className={`inline-flex items-center gap-1.5 rounded-md border px-2 py-0.5 font-mono text-[11px] ${
                  ide.synced
                    ? "border-ok/30 bg-ok/10 text-ok-fg"
                    : ide.detected
                      ? "border-signal/30 bg-signal/10 text-signal"
                      : "border-soft bg-sidebar text-fg-muted"
                }`}
              >
                <span
                  className={`h-1.5 w-1.5 rounded-full ${
                    ide.synced ? "bg-ok" : ide.detected ? "bg-signal" : "bg-fg-muted/50"
                  }`}
                />
                {ide.name}
              </span>
            ))}
          </div>
          <button
            type="button"
            onClick={() => onNavigate("ides")}
            className="inline-flex items-center gap-1 rounded-md border border-strong bg-sidebar px-2.5 py-1 text-xs font-medium text-fg hover:bg-elevated transition-colors duration-150"
          >
            <span>{t("overview.manageApps")}</span>
            <ArrowUpRight className="h-3.5 w-3.5" strokeWidth={1.5} />
          </button>
        </div>
      )}

      {/* Asymmetric two-column operational layout */}
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-12">
        {/* Left wide panel: Doctor Verification Matrix */}
        <div className="rounded-xl border border-hairline bg-surface p-5 lg:col-span-8">
          <div className="flex items-center justify-between border-b border-soft pb-3">
            <div className="flex items-center gap-2">
              <ShieldCheck className="h-4 w-4 text-fg-2" strokeWidth={1.5} />
              <h2 className="text-sm font-medium text-fg">{t("overview.doctorTitle")}</h2>
            </div>
            {doctor && (
              <span
                className={`font-mono text-xs ${doctor.ok ? "text-ok-fg" : "text-danger-fg"}`}
              >
                {doctor.ok ? t("overview.doctorPass") : t("overview.doctorFail")}
              </span>
            )}
          </div>

          {!doctor ? (
            <div className="flex flex-col items-center justify-center gap-3 py-10 text-center">
              <p className="max-w-md text-xs text-fg-2">
                {t("overview.doctorPrompt")}
              </p>
              <button
                type="button"
                disabled={busy}
                onClick={onDoctor}
                className="inline-flex items-center gap-2 rounded-lg border border-strong bg-elevated px-3.5 py-2 text-xs font-medium text-fg hover:bg-white/[0.08] disabled:opacity-50 transition-colors duration-150"
              >
                <Activity className="h-3.5 w-3.5 text-signal" strokeWidth={1.5} />
                {t("overview.doctorRun")}
              </button>
            </div>
          ) : (
            <div className="mt-3 divide-y divide-soft">
              {doctor.checks.map((chk) => (
                <div key={chk.name} className="flex items-start justify-between gap-4 py-2.5 text-xs">
                  <div className="flex items-center gap-2.5">
                    {chk.ok ? (
                      <CheckCircle2 className="h-4 w-4 text-ok shrink-0" strokeWidth={1.5} />
                    ) : (
                      <XCircle className="h-4 w-4 text-danger shrink-0" strokeWidth={1.5} />
                    )}
                    <span className="font-mono text-fg">{chk.name}</span>
                  </div>
                  <span className="text-right font-mono text-fg-2 break-all">{chk.detail}</span>
                </div>
              ))}
            </div>
          )}
        </div>

        {/* Right narrow panel: Release & Quick Links */}
        <div className="space-y-4 lg:col-span-4">
          <div className="rounded-xl border border-hairline bg-surface p-5 space-y-3">
            <h2 className="text-sm font-medium text-fg">{t("overview.releaseTitle")}</h2>
            <div className="space-y-1.5 font-mono text-xs tabular-nums">
              <div className="flex justify-between">
                <span className="text-fg-muted">{t("overview.activeVersion")}</span>
                <span className="text-fg">v{overview?.version ?? "1.0.0"}</span>
              </div>
              <div className="flex justify-between">
                <span className="text-fg-muted">{t("overview.latestVersion")}</span>
                <span className={release?.update_available ? "text-signal" : "text-fg-2"}>
                  {release ? `v${release.latest_version}` : t("overview.notChecked")}
                </span>
              </div>
            </div>
            {release?.message && <p className="text-xs text-fg-2">{release.message}</p>}
            <button
              type="button"
              onClick={() => onNavigate("settings")}
              className="inline-flex items-center gap-1.5 text-xs text-signal hover:underline"
            >
              {t("overview.openUpdateSettings")}
              <ArrowUpRight className="h-3.5 w-3.5" strokeWidth={1.5} />
            </button>
          </div>

          <div className="rounded-xl border border-hairline bg-surface p-5 space-y-2.5">
            <h2 className="text-sm font-medium text-fg">{t("overview.workdirTitle")}</h2>
            <p className="break-all rounded-md border border-soft bg-sidebar px-2.5 py-2 font-mono text-[11px] text-fg-2">
              {overview?.repo_root ?? "-"}
            </p>
            <p className="break-all rounded-md border border-soft bg-sidebar px-2.5 py-2 font-mono text-[11px] text-fg-2">
              {overview?.brain_stats.db_path ?? "-"}
            </p>
          </div>
        </div>
      </div>

      {/* Local Quality & Memory Telemetry (Zero-Cloud) */}
      {telemetry && (
        <div className="grid grid-cols-1 gap-4 lg:grid-cols-12">
          <div className="rounded-xl border border-hairline bg-surface p-5 lg:col-span-7">
            <div className="flex items-center justify-between border-b border-soft pb-3">
              <div className="flex items-center gap-2">
                <BarChart3 className="h-4 w-4 text-fg-2" strokeWidth={1.5} />
                <h2 className="text-sm font-medium text-fg">{t("overview.topMemories")}</h2>
              </div>
              <span className="font-mono text-xs text-fg-muted tabular-nums">
                {t("overview.blueprintCount", { count: telemetry.total_blueprints })}
              </span>
            </div>
            {telemetry.top_memories.length === 0 ? (
              <p className="py-6 text-xs text-fg-muted">{t("overview.noMemories")}</p>
            ) : (
              <div className="mt-2 divide-y divide-soft">
                {telemetry.top_memories.slice(0, 5).map((m) => (
                  <div key={m.id} className="flex items-center justify-between gap-3 py-2 text-xs">
                    <div className="min-w-0">
                      <p className="truncate font-medium text-fg">{m.title}</p>
                      <p className="font-mono text-[11px] text-fg-muted">
                        {m.project_name} · {m.category}
                      </p>
                    </div>
                    <span className="shrink-0 rounded border border-hairline bg-sidebar px-2 py-0.5 font-mono text-[11px] text-fg-2 tabular-nums">
                      {m.usage_count}x
                    </span>
                  </div>
                ))}
              </div>
            )}
          </div>

          <div className="rounded-xl border border-hairline bg-surface p-5 lg:col-span-5 space-y-3">
            <div className="flex items-center justify-between border-b border-soft pb-3">
              <h2 className="text-sm font-medium text-fg">{t("overview.auditTelemetry")}</h2>
              <button
                type="button"
                onClick={() => onNavigate("audit")}
                className="text-xs text-signal hover:underline"
              >
                {t("nav.audit")}
              </button>
            </div>
            <div className="grid grid-cols-2 gap-3 font-mono tabular-nums">
              <div className="rounded-lg border border-soft bg-sidebar p-3">
                <p className="text-[11px] text-fg-muted">{t("overview.avgScore")}</p>
                <p className="mt-1 text-xl text-fg">
                  {telemetry.average_audit_score !== null ? `${telemetry.average_audit_score}/100` : "--"}
                </p>
              </div>
              <div className="rounded-lg border border-soft bg-sidebar p-3">
                <p className="text-[11px] text-fg-muted">{t("overview.totalAudits")}</p>
                <p className="mt-1 text-xl text-fg">{telemetry.total_audit_runs}</p>
              </div>
            </div>
            <div className="flex flex-wrap gap-2 pt-1 font-mono text-[11px] tabular-nums">
              <span className="rounded border border-danger/30 bg-danger/10 px-2 py-0.5 text-danger-fg">
                critical: {telemetry.audit_severity_totals.critical ?? 0}
              </span>
              <span className="rounded border border-warn/30 bg-warn/10 px-2 py-0.5 text-warn-fg">
                high: {telemetry.audit_severity_totals.high ?? 0}
              </span>
              <span className="rounded border border-hairline bg-elevated px-2 py-0.5 text-fg-soft">
                medium: {telemetry.audit_severity_totals.medium ?? 0}
              </span>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
