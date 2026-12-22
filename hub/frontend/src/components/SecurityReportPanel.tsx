import { AlertTriangle, CheckCircle2, FileCode2, ShieldAlert, ShieldCheck } from "lucide-react";
import { useI18n } from "../i18n/I18nContext";
import type { SecurityReport } from "../types";

interface Props {
  report: SecurityReport;
}

export function SecurityReportPanel({ report }: Props) {
  const { t } = useI18n();
  const badgeClasses =
    report.risk_level === "SAFE"
      ? "border-ok/30 bg-ok/10 text-ok-fg"
      : report.risk_level === "REVIEW"
        ? "border-warn/30 bg-warn/10 text-warn-fg"
        : "border-danger/35 bg-danger/10 text-danger-fg";

  const Icon =
    report.risk_level === "SAFE"
      ? ShieldCheck
      : report.risk_level === "REVIEW"
        ? FileCode2
        : ShieldAlert;

  return (
    <div className="rounded-lg border border-hairline bg-surface p-4 space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className={`inline-flex items-center gap-2 rounded-md border px-2.5 py-1 text-xs font-medium ${badgeClasses}`}>
          <Icon className="h-4 w-4" strokeWidth={1.5} />
          <span>{report.badge}</span>
        </div>
        <div className="flex items-center gap-4 font-mono text-xs text-fg-2 tabular-nums">
          <span>{t("security.riskScore", { score: report.risk_score })}</span>
          <span>{t("security.filesScanned", { count: report.files_scanned })}</span>
        </div>
      </div>

      {report.findings.length === 0 ? (
        <div className="flex items-center gap-2 rounded-md border border-soft bg-elevated px-3 py-2.5 text-xs text-fg-2">
          <CheckCircle2 className="h-4 w-4 text-ok shrink-0" strokeWidth={1.5} />
          <span>{t("security.clean")}</span>
        </div>
      ) : (
        <div className="space-y-2 max-h-56 overflow-y-auto pr-1">
          {report.findings.map((f, idx) => (
            <div
              key={`${f.file}-${f.line}-${f.rule}-${idx}`}
              className="rounded-md border border-hairline bg-sidebar p-2.5 text-xs space-y-1"
            >
              <div className="flex items-center justify-between gap-2">
                <div className="flex items-center gap-2 font-mono">
                  <AlertTriangle
                    className={`h-3.5 w-3.5 shrink-0 ${
                      f.severity === "critical" || f.severity === "high"
                        ? "text-danger"
                        : "text-warn"
                    }`}
                    strokeWidth={1.5}
                  />
                  <span className="text-fg font-medium">{f.rule}</span>
                  <span className="text-fg-muted">{f.file}:{f.line}</span>
                </div>
                <span className="uppercase font-mono text-[10px] px-1.5 py-0.5 rounded border border-hairline text-fg-2">
                  {f.severity}
                </span>
              </div>
              <p className="text-fg-2">{f.message}</p>
              {f.snippet && (
                <pre className="overflow-x-auto rounded bg-surface px-2 py-1 font-mono text-[11px] text-fg-soft">
                  {f.snippet}
                </pre>
              )}
            </div>
          ))}
        </div>
      )}

      {report.file_tree.length > 0 && (
        <div>
          <p className="text-xs font-medium text-fg-2 mb-1.5">{t("security.fileTree")}</p>
          <div className="max-h-28 overflow-y-auto rounded-md border border-soft bg-sidebar p-2 font-mono text-[11px] text-fg-2 space-y-0.5">
            {report.file_tree.map((f) => (
              <div key={f}>{f}</div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
