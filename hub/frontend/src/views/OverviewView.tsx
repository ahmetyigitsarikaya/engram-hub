import { useEffect, useState } from "react";
import {
  Activity,
  ArrowUpRight,
  BarChart3,
  CheckCircle2,
  DownloadCloud,
  RefreshCw,
  ShieldCheck,
  XCircle,
} from "lucide-react";
import { apiFetch } from "../api";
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
  const counts = overview?.counts;
  const connected = overview?.antigravity_installed ?? false;
  const [telemetry, setTelemetry] = useState<TelemetryData | null>(null);

  useEffect(() => {
    apiFetch<TelemetryData>("/api/telemetry").then(setTelemetry).catch(() => {});
  }, [overview?.counts.memories]);

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-start justify-between gap-4 border-b border-white/[0.08] pb-5">
        <div>
          <div className="flex items-center gap-2.5">
            <h1 className="text-2xl font-medium tracking-tight text-[#F4F5F7]">Genel Bakış</h1>
            <span className="rounded border border-white/[0.1] bg-[#171A20] px-2 py-0.5 font-mono text-xs text-[#D1D5DB] tabular-nums">
              v{overview?.version ?? "..."}
            </span>
            <span
              className={`inline-flex items-center gap-1.5 rounded border px-2 py-0.5 text-xs ${
                connected
                  ? "border-[#22C55E]/30 bg-[#22C55E]/10 text-[#4ADE80]"
                  : "border-[#F59E0B]/30 bg-[#F59E0B]/10 text-[#FBBF24]"
              }`}
            >
              <span
                className={`h-1.5 w-1.5 rounded-full ${connected ? "bg-[#22C55E]" : "bg-[#F59E0B]"}`}
              />
              {connected ? "Antigravity bağlı" : "Kurulum bekleniyor"}
            </span>
          </div>
          <p className="mt-1 text-sm text-[#9CA3AF]">
            Yerel skill, araç, MCP sunucusu ve çapraz proje hafıza durumu
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            disabled={busy}
            onClick={onSync}
            className="inline-flex items-center gap-2 rounded-lg bg-[#F4F5F7] px-3.5 py-2 text-xs font-medium text-[#090A0C] hover:bg-white disabled:opacity-50 transition-colors duration-150"
          >
            <RefreshCw className="h-3.5 w-3.5" strokeWidth={1.5} />
            Antigravity ile Senkronize Et
          </button>
          <button
            type="button"
            disabled={busy}
            onClick={onDoctor}
            className="inline-flex items-center gap-2 rounded-lg border border-white/[0.12] bg-[#101216] px-3.5 py-2 text-xs font-medium text-[#F4F5F7] hover:bg-[#171A20] disabled:opacity-50 transition-colors duration-150"
          >
            <Activity className="h-3.5 w-3.5" strokeWidth={1.5} />
            Sistem Sağlığını Test Et
          </button>
          <button
            type="button"
            disabled={busy}
            onClick={onCheckUpdates}
            className="inline-flex items-center gap-2 rounded-lg border border-white/[0.12] bg-[#101216] px-3.5 py-2 text-xs font-medium text-[#D1D5DB] hover:bg-[#171A20] disabled:opacity-50 transition-colors duration-150"
          >
            <DownloadCloud className="h-3.5 w-3.5" strokeWidth={1.5} />
            Güncellemeleri Denetle
          </button>
        </div>
      </div>

      {/* Compact telemetry strip */}
      <div className="grid grid-cols-2 gap-3 lg:grid-cols-5">
        <div className="rounded-xl border border-white/[0.08] bg-[#101216] p-4">
          <p className="text-xs text-[#9CA3AF]">Aktif Skill</p>
          <p className="mt-2 font-mono text-2xl font-medium text-[#F4F5F7] tabular-nums">
            {counts ? `${counts.skills_active}/${counts.skills_total}` : "--"}
          </p>
          <p className="mt-1 text-xs text-[#6B7280]">Antigravity senkronlu</p>
        </div>

        <div className="rounded-xl border border-white/[0.08] bg-[#101216] p-4">
          <p className="text-xs text-[#9CA3AF]">Slash Workflow</p>
          <p className="mt-2 font-mono text-2xl font-medium text-[#F4F5F7] tabular-nums">
            {counts?.workflows ?? "--"}
          </p>
          <p className="mt-1 text-xs text-[#6B7280]">Hazır çoklu ajan akışı</p>
        </div>

        <div className="rounded-xl border border-white/[0.08] bg-[#101216] p-4">
          <p className="text-xs text-[#9CA3AF]">CLI Araçları</p>
          <p className="mt-2 font-mono text-2xl font-medium text-[#F4F5F7] tabular-nums">
            {counts?.tools ?? "--"}
          </p>
          <p className="mt-1 text-xs text-[#6B7280]">Python stdlib araçları</p>
        </div>

        <div className="rounded-xl border border-white/[0.08] bg-[#101216] p-4">
          <p className="text-xs text-[#9CA3AF]">MCP Sunucuları</p>
          <p className="mt-2 font-mono text-2xl font-medium text-[#F4F5F7] tabular-nums">
            {counts?.mcp_servers ?? "--"}
          </p>
          <p className="mt-1 text-xs text-[#6B7280]">mcp_config.json kayıtlı</p>
        </div>

        <div className="col-span-2 rounded-xl border border-white/[0.08] bg-[#101216] p-4 lg:col-span-1">
          <p className="text-xs text-[#9CA3AF]">Brain Hafıza</p>
          <p className="mt-2 font-mono text-2xl font-medium text-[#38BDF8] tabular-nums">
            {counts?.memories ?? "--"}
          </p>
          <p className="mt-1 font-mono text-xs text-[#6B7280] tabular-nums">
            {counts?.links ?? 0} ilişki bağlantısı
          </p>
        </div>
      </div>

      {/* Asymmetric two-column operational layout */}
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-12">
        {/* Left wide panel: Doctor Verification Matrix */}
        <div className="rounded-xl border border-white/[0.08] bg-[#101216] p-5 lg:col-span-8">
          <div className="flex items-center justify-between border-b border-white/[0.06] pb-3">
            <div className="flex items-center gap-2">
              <ShieldCheck className="h-4 w-4 text-[#9CA3AF]" strokeWidth={1.5} />
              <h2 className="text-sm font-medium text-[#F4F5F7]">Doctor Sağlık Kontrolleri</h2>
            </div>
            {doctor && (
              <span
                className={`font-mono text-xs ${doctor.ok ? "text-[#4ADE80]" : "text-[#F87171]"}`}
              >
                {doctor.ok ? "ALL CHECKS PASS" : "ACTION REQUIRED"}
              </span>
            )}
          </div>

          {!doctor ? (
            <div className="py-10 text-center text-xs text-[#6B7280]">
              JSON bütünlüğü, UTF-8 BOM, brain.db ve canlı MCP el sıkışmasını doğrulamak için Doctor testini çalıştırın.
            </div>
          ) : (
            <div className="mt-3 divide-y divide-white/[0.06]">
              {doctor.checks.map((chk) => (
                <div key={chk.name} className="flex items-start justify-between gap-4 py-2.5 text-xs">
                  <div className="flex items-center gap-2.5">
                    {chk.ok ? (
                      <CheckCircle2 className="h-4 w-4 text-[#22C55E] shrink-0" strokeWidth={1.5} />
                    ) : (
                      <XCircle className="h-4 w-4 text-[#EF4444] shrink-0" strokeWidth={1.5} />
                    )}
                    <span className="font-mono text-[#F4F5F7]">{chk.name}</span>
                  </div>
                  <span className="text-right font-mono text-[#9CA3AF] break-all">{chk.detail}</span>
                </div>
              ))}
            </div>
          )}
        </div>

        {/* Right narrow panel: Release & Quick Links */}
        <div className="space-y-4 lg:col-span-4">
          <div className="rounded-xl border border-white/[0.08] bg-[#101216] p-5 space-y-3">
            <h2 className="text-sm font-medium text-[#F4F5F7]">Sürüm & GitHub Durumu</h2>
            <div className="space-y-1.5 font-mono text-xs tabular-nums">
              <div className="flex justify-between">
                <span className="text-[#6B7280]">Aktif sürüm</span>
                <span className="text-[#F4F5F7]">v{overview?.version ?? "1.0.0"}</span>
              </div>
              <div className="flex justify-between">
                <span className="text-[#6B7280]">GitHub son sürüm</span>
                <span className={release?.update_available ? "text-[#38BDF8]" : "text-[#9CA3AF]"}>
                  {release ? `v${release.latest_version}` : "Denetlenmedi"}
                </span>
              </div>
            </div>
            {release?.message && <p className="text-xs text-[#9CA3AF]">{release.message}</p>}
            <button
              type="button"
              onClick={() => onNavigate("settings")}
              className="inline-flex items-center gap-1.5 text-xs text-[#38BDF8] hover:underline"
            >
              Güncelleme ve GitHub ayarlarını aç
              <ArrowUpRight className="h-3.5 w-3.5" strokeWidth={1.5} />
            </button>
          </div>

          <div className="rounded-xl border border-white/[0.08] bg-[#101216] p-5 space-y-2.5">
            <h2 className="text-sm font-medium text-[#F4F5F7]">Çalışma Dizini</h2>
            <p className="break-all rounded-md border border-white/[0.06] bg-[#0B0C0F] px-2.5 py-2 font-mono text-[11px] text-[#9CA3AF]">
              {overview?.repo_root ?? "-"}
            </p>
            <p className="break-all rounded-md border border-white/[0.06] bg-[#0B0C0F] px-2.5 py-2 font-mono text-[11px] text-[#9CA3AF]">
              {overview?.brain_stats.db_path ?? "-"}
            </p>
          </div>
        </div>
      </div>

      {/* Local Quality & Memory Telemetry (Zero-Cloud) */}
      {telemetry && (
        <div className="grid grid-cols-1 gap-4 lg:grid-cols-12">
          <div className="rounded-xl border border-white/[0.08] bg-[#101216] p-5 lg:col-span-7">
            <div className="flex items-center justify-between border-b border-white/[0.06] pb-3">
              <div className="flex items-center gap-2">
                <BarChart3 className="h-4 w-4 text-[#9CA3AF]" strokeWidth={1.5} />
                <h2 className="text-sm font-medium text-[#F4F5F7]">En Çok Kullanılan Hafıza Kayıtları</h2>
              </div>
              <span className="font-mono text-xs text-[#6B7280] tabular-nums">
                {telemetry.total_blueprints} blueprint
              </span>
            </div>
            {telemetry.top_memories.length === 0 ? (
              <p className="py-6 text-xs text-[#6B7280]">Henüz kayıtlı hafıza yok.</p>
            ) : (
              <div className="mt-2 divide-y divide-white/[0.06]">
                {telemetry.top_memories.slice(0, 5).map((m) => (
                  <div key={m.id} className="flex items-center justify-between gap-3 py-2 text-xs">
                    <div className="min-w-0">
                      <p className="truncate font-medium text-[#F4F5F7]">{m.title}</p>
                      <p className="font-mono text-[11px] text-[#6B7280]">
                        {m.project_name} · {m.category}
                      </p>
                    </div>
                    <span className="shrink-0 rounded border border-white/[0.08] bg-[#0B0C0F] px-2 py-0.5 font-mono text-[11px] text-[#9CA3AF] tabular-nums">
                      {m.usage_count}x
                    </span>
                  </div>
                ))}
              </div>
            )}
          </div>

          <div className="rounded-xl border border-white/[0.08] bg-[#101216] p-5 lg:col-span-5 space-y-3">
            <div className="flex items-center justify-between border-b border-white/[0.06] pb-3">
              <h2 className="text-sm font-medium text-[#F4F5F7]">Denetim Telemetrisi</h2>
              <button
                type="button"
                onClick={() => onNavigate("audit")}
                className="text-xs text-[#38BDF8] hover:underline"
              >
                Audit Center
              </button>
            </div>
            <div className="grid grid-cols-2 gap-3 font-mono tabular-nums">
              <div className="rounded-lg border border-white/[0.06] bg-[#0B0C0F] p-3">
                <p className="text-[11px] text-[#6B7280]">Ortalama Skor</p>
                <p className="mt-1 text-xl text-[#F4F5F7]">
                  {telemetry.average_audit_score !== null ? `${telemetry.average_audit_score}/100` : "--"}
                </p>
              </div>
              <div className="rounded-lg border border-white/[0.06] bg-[#0B0C0F] p-3">
                <p className="text-[11px] text-[#6B7280]">Toplam Denetim</p>
                <p className="mt-1 text-xl text-[#F4F5F7]">{telemetry.total_audit_runs}</p>
              </div>
            </div>
            <div className="flex flex-wrap gap-2 pt-1 font-mono text-[11px] tabular-nums">
              <span className="rounded border border-[#EF4444]/30 bg-[#EF4444]/10 px-2 py-0.5 text-[#F87171]">
                critical: {telemetry.audit_severity_totals.critical ?? 0}
              </span>
              <span className="rounded border border-[#F59E0B]/30 bg-[#F59E0B]/10 px-2 py-0.5 text-[#FBBF24]">
                high: {telemetry.audit_severity_totals.high ?? 0}
              </span>
              <span className="rounded border border-white/[0.1] bg-[#171A20] px-2 py-0.5 text-[#D1D5DB]">
                medium: {telemetry.audit_severity_totals.medium ?? 0}
              </span>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
