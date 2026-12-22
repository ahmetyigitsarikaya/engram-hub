import { useEffect, useState } from "react";
import {
  AlertTriangle,
  CheckCircle2,
  ChevronDown,
  ChevronUp,
  Download,
  Loader2,
  RefreshCw,
  XCircle,
} from "lucide-react";
import { useI18n } from "../i18n/I18nContext";
import type { DownloadJob, DownloadStatusResponse } from "../types";
import { formatSizeKb } from "../utils/format";

interface Props {
  status: DownloadStatusResponse | null;
  error: string;
  checking: boolean;
  onCheck: () => void;
}

type Tone = "signal" | "ok" | "warn" | "danger" | "muted";

const TONE_TEXT: Record<Tone, string> = {
  signal: "text-signal",
  ok: "text-ok-fg",
  warn: "text-warn-fg",
  danger: "text-danger-fg",
  muted: "text-fg-muted",
};

const TONE_BAR: Record<Tone, string> = {
  signal: "bg-signal",
  ok: "bg-ok",
  warn: "bg-warn",
  danger: "bg-danger",
  muted: "bg-fg-muted",
};

const TONE_CHIP: Record<Tone, string> = {
  signal: "border-signal/30 bg-signal/10 text-signal",
  ok: "border-ok/30 bg-ok/10 text-ok-fg",
  warn: "border-warn/30 bg-warn/10 text-warn-fg",
  danger: "border-danger/30 bg-danger/10 text-danger-fg",
  muted: "border-hairline bg-elevated text-fg-muted",
};

function resolveState(job: DownloadJob, active: boolean): { key: "downloads.stateActive" | "downloads.stateCompleted" | "downloads.stateWithErrors" | "downloads.stateFailed"; tone: Tone } {
  if (active) return { key: "downloads.stateActive", tone: "signal" };
  if (job.status === "completed") return { key: "downloads.stateCompleted", tone: "ok" };
  if (job.status === "completed_with_errors") return { key: "downloads.stateWithErrors", tone: "warn" };
  return { key: "downloads.stateFailed", tone: "danger" };
}

function formatClock(iso: string | null | undefined, locale: string): string {
  if (!iso) return "";
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return "";
  return date.toLocaleTimeString(locale, { hour: "2-digit", minute: "2-digit", second: "2-digit" });
}

function Metric({ label, value, tone }: { label: string; value: number; tone: string }) {
  return (
    <div className="rounded-md border border-soft bg-elevated px-2 py-1.5">
      <span className="block text-[10px] text-fg-muted">{label}</span>
      <span className={`font-mono text-sm tabular-nums ${tone}`}>{value}</span>
    </div>
  );
}

export function DownloadStatusPanel({ status, error, checking, onCheck }: Props) {
  const { t, intlTag } = useI18n();
  const [collapsed, setCollapsed] = useState(false);

  const activeJob = status?.active ?? null;
  const activeJobId = activeJob?.job_id;
  useEffect(() => {
    if (activeJobId) setCollapsed(false);
  }, [activeJobId]);

  const job: DownloadJob | null = activeJob ?? status?.last ?? null;
  const isActive = Boolean(activeJob);
  const state = job ? resolveState(job, isActive) : null;
  const percent = job ? Math.max(0, Math.min(100, Math.round(job.percent))) : 0;
  const currentName = job ? job.current_package_name || job.current_package_id || "" : "";
  const checkedClock = formatClock(status?.checked_at, intlTag);

  if (collapsed) {
    return (
      <div className="fixed bottom-4 left-4 z-40 lg:left-64">
        <button
          type="button"
          onClick={() => setCollapsed(false)}
          aria-expanded={false}
          aria-label={t("downloads.expand")}
          className="inline-flex items-center gap-2 rounded-lg border border-hairline bg-surface px-3 py-2 text-xs text-fg shadow-lg shadow-black/25 transition-colors duration-150 hover:border-strong hover:bg-elevated"
        >
          {isActive ? (
            <Loader2 className="h-3.5 w-3.5 text-signal motion-safe:animate-spin" strokeWidth={1.5} />
          ) : (
            <Download className={`h-3.5 w-3.5 ${state ? TONE_TEXT[state.tone] : "text-fg-muted"}`} strokeWidth={1.5} />
          )}
          <span className="font-medium">{t("downloads.title")}</span>
          {state && (
            <span className={`font-mono text-[10px] tabular-nums ${TONE_TEXT[state.tone]}`}>
              {isActive ? `${percent}%` : t(state.key)}
            </span>
          )}
          <ChevronUp className="h-3.5 w-3.5 text-fg-muted" strokeWidth={1.5} />
        </button>
      </div>
    );
  }

  return (
    <section
      aria-label={t("downloads.regionLabel")}
      className="fixed bottom-4 left-4 z-40 w-[min(20rem,calc(100vw-2rem))] overflow-hidden rounded-xl border border-hairline bg-surface shadow-lg shadow-black/25 lg:left-64"
    >
      <div className="flex items-center gap-2 border-b border-soft px-3 py-2.5">
        {isActive ? (
          <Loader2 className="h-3.5 w-3.5 shrink-0 text-signal motion-safe:animate-spin" strokeWidth={1.5} />
        ) : (
          <Download
            className={`h-3.5 w-3.5 shrink-0 ${state ? TONE_TEXT[state.tone] : "text-fg-muted"}`}
            strokeWidth={1.5}
          />
        )}
        <h2 className="min-w-0 flex-1 truncate text-xs font-medium text-fg">{t("downloads.title")}</h2>
        <button
          type="button"
          onClick={onCheck}
          disabled={checking}
          aria-label={t("downloads.check")}
          className="inline-flex items-center gap-1 rounded-md border border-hairline bg-elevated px-2 py-1 text-[11px] text-fg-soft transition-colors duration-150 hover:border-strong hover:text-fg disabled:opacity-50"
        >
          <RefreshCw className={`h-3 w-3 ${checking ? "motion-safe:animate-spin" : ""}`} strokeWidth={1.5} />
          <span>{t("downloads.check")}</span>
        </button>
        <button
          type="button"
          onClick={() => setCollapsed(true)}
          aria-expanded={true}
          aria-label={t("downloads.collapse")}
          className="rounded-md p-1 text-fg-muted transition-colors duration-150 hover:bg-white/[0.06] hover:text-fg"
        >
          <ChevronDown className="h-3.5 w-3.5" strokeWidth={1.5} />
        </button>
      </div>

      <div className="space-y-2.5 px-3 py-2.5 text-xs">
        {error && (
          <p
            role="alert"
            className="flex items-start gap-1.5 rounded-md border border-danger/30 bg-danger/10 px-2 py-1.5 text-[11px] text-danger-fg"
          >
            <AlertTriangle className="mt-0.5 h-3 w-3 shrink-0" strokeWidth={1.5} />
            <span className="min-w-0 break-words">{t("downloads.checkError", { message: error })}</span>
          </p>
        )}

        {job && state ? (
          <>
            <div className="flex items-start justify-between gap-2">
              <p className="min-w-0 flex-1 truncate text-xs font-medium text-fg" title={job.bundle_name}>
                {job.bundle_name}
              </p>
              <span
                className={`inline-flex shrink-0 items-center gap-1 rounded border px-1.5 py-0.5 text-[10px] ${TONE_CHIP[state.tone]}`}
              >
                {state.tone === "ok" && <CheckCircle2 className="h-3 w-3" strokeWidth={1.5} />}
                {state.tone === "danger" && <XCircle className="h-3 w-3" strokeWidth={1.5} />}
                {state.tone === "warn" && <AlertTriangle className="h-3 w-3" strokeWidth={1.5} />}
                {t(state.key)}
              </span>
            </div>

            <div
              role="progressbar"
              aria-label={t("downloads.progressAria", { name: job.bundle_name })}
              aria-valuemin={0}
              aria-valuemax={100}
              aria-valuenow={percent}
              className="h-1.5 w-full overflow-hidden rounded-full border border-hairline bg-recess"
            >
              <div
                className={`h-full rounded-full transition-[width] duration-300 motion-reduce:transition-none ${TONE_BAR[state.tone]}`}
                style={{ width: `${percent}%` }}
              />
            </div>

            <div className="flex items-center justify-between font-mono text-[10px] text-fg-2 tabular-nums">
              <span>{t("downloads.progress", { completed: job.completed, total: job.total })}</span>
              <span>{percent}%</span>
            </div>

            <div className="grid grid-cols-3 gap-1.5">
              <Metric label={t("downloads.installed")} value={job.installed} tone="text-ok-fg" />
              <Metric label={t("downloads.skipped")} value={job.skipped} tone="text-fg-2" />
              <Metric
                label={t("downloads.failedCount")}
                value={job.failed}
                tone={job.failed > 0 ? "text-danger-fg" : "text-fg-muted"}
              />
            </div>

            <div className="flex flex-wrap items-center justify-between gap-x-2 gap-y-0.5 font-mono text-[10px] text-fg-muted tabular-nums">
              <span>
                {t("downloads.sizeLine", {
                  downloaded: formatSizeKb(job.downloaded_kb, intlTag),
                  total: formatSizeKb(job.estimated_size_kb, intlTag),
                })}
              </span>
              {typeof job.elapsed_seconds === "number" && (
                <span>{t("downloads.elapsed", { seconds: job.elapsed_seconds })}</span>
              )}
            </div>

            {isActive && currentName && (
              <p className="truncate font-mono text-[10px] text-fg-2" title={currentName}>
                {t("downloads.current", { name: currentName })}
              </p>
            )}

            {job.error && <p className="break-words text-[11px] text-warn-fg">{job.error}</p>}

            {job.failures.length > 0 && (
              <details className="rounded-md border border-soft bg-elevated px-2 py-1.5 text-[11px]">
                <summary className="cursor-pointer select-none text-danger-fg">
                  {t("downloads.failures", { count: job.failures_total })}
                </summary>
                <ul className="mt-1.5 space-y-1">
                  {job.failures.map((failure, idx) => (
                    <li key={`${failure.package_id}-${idx}`} className="min-w-0">
                      <span className="block truncate font-medium text-fg-soft">{failure.name}</span>
                      <span className="block break-words font-mono text-[10px] text-fg-muted">
                        {failure.error}
                      </span>
                    </li>
                  ))}
                </ul>
                {job.failures_total > job.failures.length && (
                  <p className="mt-1 font-mono text-[10px] text-fg-muted">
                    {t("downloads.failuresMore", { count: job.failures_total - job.failures.length })}
                  </p>
                )}
              </details>
            )}
          </>
        ) : (
          <div className="flex items-center gap-2 rounded-md border border-soft bg-elevated px-2.5 py-2 text-[11px] text-fg-2">
            <Download className="h-3.5 w-3.5 shrink-0 text-fg-muted" strokeWidth={1.5} />
            <span>{t("downloads.noJobs")}</span>
          </div>
        )}

        {checkedClock && (
          <p className="font-mono text-[10px] text-fg-muted tabular-nums">
            {t("downloads.lastChecked", { time: checkedClock })}
          </p>
        )}
      </div>
    </section>
  );
}
