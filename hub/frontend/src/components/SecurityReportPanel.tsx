import { AlertTriangle, CheckCircle2, FileCode2, ShieldAlert, ShieldCheck } from "lucide-react";
import type { SecurityReport } from "../types";

interface Props {
  report: SecurityReport;
}

export function SecurityReportPanel({ report }: Props) {
  const badgeClasses =
    report.risk_level === "SAFE"
      ? "border-[#22C55E]/30 bg-[#22C55E]/10 text-[#4ADE80]"
      : report.risk_level === "REVIEW"
        ? "border-[#F59E0B]/30 bg-[#F59E0B]/10 text-[#FBBF24]"
        : "border-[#EF4444]/35 bg-[#EF4444]/10 text-[#F87171]";

  const Icon =
    report.risk_level === "SAFE"
      ? ShieldCheck
      : report.risk_level === "REVIEW"
        ? FileCode2
        : ShieldAlert;

  return (
    <div className="rounded-lg border border-white/[0.08] bg-[#101216] p-4 space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className={`inline-flex items-center gap-2 rounded-md border px-2.5 py-1 text-xs font-medium ${badgeClasses}`}>
          <Icon className="h-4 w-4" strokeWidth={1.5} />
          <span>{report.badge}</span>
        </div>
        <div className="flex items-center gap-4 font-mono text-xs text-[#9CA3AF] tabular-nums">
          <span>Risk skoru: {report.risk_score}/100</span>
          <span>Taranan dosya: {report.files_scanned}</span>
        </div>
      </div>

      {report.findings.length === 0 ? (
        <div className="flex items-center gap-2 rounded-md border border-white/[0.06] bg-[#171A20] px-3 py-2.5 text-xs text-[#9CA3AF]">
          <CheckCircle2 className="h-4 w-4 text-[#22C55E] shrink-0" strokeWidth={1.5} />
          <span>Prompt injection, gizli Unicode veya tehlikeli kod çağrısı tespit edilmedi.</span>
        </div>
      ) : (
        <div className="space-y-2 max-h-56 overflow-y-auto pr-1">
          {report.findings.map((f, idx) => (
            <div
              key={`${f.file}-${f.line}-${f.rule}-${idx}`}
              className="rounded-md border border-white/[0.08] bg-[#0B0C0F] p-2.5 text-xs space-y-1"
            >
              <div className="flex items-center justify-between gap-2">
                <div className="flex items-center gap-2 font-mono">
                  <AlertTriangle
                    className={`h-3.5 w-3.5 shrink-0 ${
                      f.severity === "critical" || f.severity === "high"
                        ? "text-[#EF4444]"
                        : "text-[#F59E0B]"
                    }`}
                    strokeWidth={1.5}
                  />
                  <span className="text-[#F4F5F7] font-medium">{f.rule}</span>
                  <span className="text-[#6B7280]">{f.file}:{f.line}</span>
                </div>
                <span className="uppercase font-mono text-[10px] px-1.5 py-0.5 rounded border border-white/[0.08] text-[#9CA3AF]">
                  {f.severity}
                </span>
              </div>
              <p className="text-[#9CA3AF]">{f.message}</p>
              {f.snippet && (
                <pre className="overflow-x-auto rounded bg-[#101216] px-2 py-1 font-mono text-[11px] text-[#D1D5DB]">
                  {f.snippet}
                </pre>
              )}
            </div>
          ))}
        </div>
      )}

      {report.file_tree.length > 0 && (
        <div>
          <p className="text-xs font-medium text-[#9CA3AF] mb-1.5">Dosya ağacı</p>
          <div className="max-h-28 overflow-y-auto rounded-md border border-white/[0.06] bg-[#0B0C0F] p-2 font-mono text-[11px] text-[#9CA3AF] space-y-0.5">
            {report.file_tree.map((f) => (
              <div key={f}>{f}</div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
