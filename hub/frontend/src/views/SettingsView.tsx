import { useEffect, useState } from "react";
import { Copy, Download, DownloadCloud, RotateCcw, Save, Share2 } from "lucide-react";
import { apiFetch } from "../api";
import { SecurityReportPanel } from "../components/SecurityReportPanel";
import type { HubConfig, ReleaseInfo, SecurityReport, SkillSummary } from "../types";

interface Props {
  skills: SkillSummary[];
  onRefreshAll: () => void;
  onActivity: (title: string, fn: () => Promise<string | void>) => Promise<void>;
}

export function SettingsView({ skills, onRefreshAll, onActivity }: Props) {
  const [cfg, setCfg] = useState<HubConfig | null>(null);
  const [ghRepo, setGhRepo] = useState("");
  const [branch, setBranch] = useState("main");
  const [token, setToken] = useState("");
  const [extraRegs, setExtraRegs] = useState("");

  const [release, setRelease] = useState<ReleaseInfo | null>(null);
  const [snapshots, setSnapshots] = useState<Array<{ name: string; version: string; path: string }>>([]);
  const [dbBackups, setDbBackups] = useState<Array<{ name: string; size_kb: number }>>([]);

  // Store PR Packager
  const [packId, setPackId] = useState("");
  const [packType, setPackType] = useState<"skill" | "tool">("skill");
  const [packAuthor, setPackAuthor] = useState("");
  const [packLicense, setPackLicense] = useState("MIT");
  const [packDesc, setPackDesc] = useState("");
  const [packResult, setPackResult] = useState<{
    catalog_entry: Record<string, unknown>;
    security: SecurityReport;
    zip_filename: string;
    zip_base64: string;
  } | null>(null);

  async function loadAll() {
    const [c, u, b] = await Promise.all([
      apiFetch<HubConfig>("/api/config"),
      apiFetch<{ release: ReleaseInfo; snapshots: Array<{ name: string; version: string; path: string }> }>(
        "/api/updates/check",
      ),
      apiFetch<Array<{ name: string; size_kb: number }>>("/api/brain/backups"),
    ]);
    setCfg(c);
    setGhRepo(c.github_repo);
    setBranch(c.branch);
    setExtraRegs((c.extra_registries || []).join("\n"));
    setRelease(u.release);
    setSnapshots(u.snapshots || []);
    setDbBackups(b || []);
    if (!packId && skills.length > 0) setPackId(skills[0].id);
  }

  useEffect(() => {
    loadAll();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  async function handleSaveConfig() {
    await onActivity("Hub ayarları kaydediliyor", async () => {
      await apiFetch("/api/config", {
        method: "PUT",
        body: JSON.stringify({
          github_repo: ghRepo,
          branch,
          github_token: token ? token : "__UNCHANGED__",
          extra_registries: extraRegs.split("\n").map((s) => s.trim()).filter(Boolean),
        }),
      });
      setToken("");
      await loadAll();
      onRefreshAll();
      return "config/hub_config.json güncellendi.";
    });
  }

  async function handleSelfUpdate() {
    await onActivity("Zero-Git GitHub güncellemesi uygulanıyor", async () => {
      const res = await apiFetch<{ ok: boolean; old_version?: string; new_version?: string; error?: string }>(
        "/api/updates/apply",
        { method: "POST" },
      );
      if (!res.ok) throw new Error(res.error || "Güncelleme başarısız");
      await loadAll();
      onRefreshAll();
      return `v${res.old_version} -> v${res.new_version} güncellendi.`;
    });
  }

  async function handleRollback(snapshotName: string) {
    await onActivity(`Geri yükleniyor: ${snapshotName}`, async () => {
      await apiFetch("/api/updates/rollback", {
        method: "POST",
        body: JSON.stringify({ snapshot_name: snapshotName }),
      });
      await loadAll();
      onRefreshAll();
      return "Önceki sürüm geri yüklendi ve Antigravity eşitlendi.";
    });
  }

  async function handlePackageExport() {
    if (!packId) return;
    await onActivity(`Store PR paketi hazırlanıyor: ${packId}`, async () => {
      const res = await apiFetch<typeof packResult>("/api/packager/export", {
        method: "POST",
        body: JSON.stringify({
          pkg_id: packId,
          pkg_type: packType,
          author: packAuthor || "Community",
          license_id: packLicense,
          github_repo: ghRepo || "ahmetyigitsarikaya/engram-hub",
          description: packDesc,
        }),
      });
      setPackResult(res);
      return "catalog.json bloğu ve dağıtım .zip arşivi üretildi.";
    });
  }

  function downloadPackZip() {
    if (!packResult) return;
    const bin = atob(packResult.zip_base64);
    const bytes = new Uint8Array(bin.length);
    for (let i = 0; i < bin.length; i++) bytes[i] = bin.charCodeAt(i);
    const blob = new Blob([bytes], { type: "application/zip" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = packResult.zip_filename;
    a.click();
    URL.revokeObjectURL(url);
  }

  return (
    <div className="space-y-6">
      <div className="border-b border-white/[0.08] pb-5">
        <h1 className="text-2xl font-medium tracking-tight text-[#F4F5F7]">Güncelleme, Paylaşım & Ayarlar</h1>
        <p className="mt-1 text-sm text-[#9CA3AF]">
          Zero-Git GitHub Release güncelleyici, rollback yedekleri ve Store PR paketleyicisi
        </p>
      </div>

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-12">
        {/* GitHub Config */}
        <div className="rounded-xl border border-white/[0.08] bg-[#101216] p-5 space-y-4 lg:col-span-6">
          <h2 className="text-sm font-medium text-[#F4F5F7]">GitHub & Registry Yapılandırması</h2>
          <div className="grid grid-cols-3 gap-3">
            <div className="col-span-2">
              <label className="block text-xs text-[#9CA3AF] mb-1">GitHub Repo (owner/repo)</label>
              <input
                value={ghRepo}
                onChange={(e) => setGhRepo(e.target.value)}
                placeholder="kullanici/AiSkillSet"
                className="w-full rounded-lg border border-white/[0.08] bg-[#0B0C0F] px-3 py-2 font-mono text-xs text-[#F4F5F7]"
              />
            </div>
            <div>
              <label className="block text-xs text-[#9CA3AF] mb-1">Branch</label>
              <input
                value={branch}
                onChange={(e) => setBranch(e.target.value)}
                className="w-full rounded-lg border border-white/[0.08] bg-[#0B0C0F] px-3 py-2 font-mono text-xs text-[#F4F5F7]"
              />
            </div>
          </div>

          <div>
            <label className="block text-xs text-[#9CA3AF] mb-1">
              GitHub Token (opsiyonel — rate-limit artırmak için){" "}
              {cfg?.has_github_token && <span className="text-[#4ADE80]">(kayıtlı)</span>}
            </label>
            <input
              type="password"
              value={token}
              onChange={(e) => setToken(e.target.value)}
              placeholder={cfg?.has_github_token ? "Değiştirmek için yeni token girin" : "ghp_..."}
              className="w-full rounded-lg border border-white/[0.08] bg-[#0B0C0F] px-3 py-2 font-mono text-xs text-[#F4F5F7]"
            />
          </div>

          <div>
            <label className="block text-xs text-[#9CA3AF] mb-1">Ek Registry URL&apos;leri (satır başına bir catalog.json)</label>
            <textarea
              rows={3}
              value={extraRegs}
              onChange={(e) => setExtraRegs(e.target.value)}
              placeholder="https://raw.githubusercontent.com/.../catalog.json"
              className="w-full rounded-lg border border-white/[0.08] bg-[#0B0C0F] p-3 font-mono text-xs text-[#F4F5F7]"
            />
          </div>

          <button
            type="button"
            onClick={handleSaveConfig}
            className="inline-flex items-center gap-1.5 rounded-lg bg-[#F4F5F7] px-4 py-2 text-xs font-medium text-[#090A0C] hover:bg-white"
          >
            <Save className="h-3.5 w-3.5" strokeWidth={1.5} />
            Ayarları Kaydet
          </button>
        </div>

        {/* Zero-Git Self Update & Rollback */}
        <div className="rounded-xl border border-white/[0.08] bg-[#101216] p-5 space-y-4 lg:col-span-6">
          <div className="flex items-center justify-between">
            <h2 className="text-sm font-medium text-[#F4F5F7]">Zero-Git Kendini Güncelleme</h2>
            <span className="font-mono text-xs text-[#9CA3AF] tabular-nums">
              v{release?.local_version ?? "1.0.0"} → v{release?.latest_version ?? "1.0.0"}
            </span>
          </div>

          {release?.message && (
            <p className="rounded-lg border border-white/[0.06] bg-[#0B0C0F] p-3 text-xs text-[#9CA3AF]">
              {release.message}
            </p>
          )}

          {release?.changelog && (
            <pre className="max-h-32 overflow-auto rounded-lg border border-white/[0.06] bg-[#0B0C0F] p-3 font-mono text-[11px] text-[#D1D5DB] whitespace-pre-wrap">
              {release.changelog}
            </pre>
          )}

          <button
            type="button"
            disabled={!release?.update_available}
            onClick={handleSelfUpdate}
            className="inline-flex items-center gap-2 rounded-lg bg-[#F4F5F7] px-4 py-2 text-xs font-medium text-[#090A0C] hover:bg-white disabled:opacity-40"
          >
            <DownloadCloud className="h-3.5 w-3.5" strokeWidth={1.5} />
            Tek Tıkla Güncelle (Otomatik Yedekli)
          </button>

          <div className="border-t border-white/[0.08] pt-3 space-y-2">
            <p className="text-xs font-medium text-[#9CA3AF]">Geri Yükleme (Rollback) & Brain Yedekleri</p>
            {snapshots.length === 0 && dbBackups.length === 0 ? (
              <p className="text-xs text-[#6B7280]">Henüz yedek anlık görüntüsü yok.</p>
            ) : (
              <div className="max-h-36 overflow-y-auto space-y-1.5">
                {snapshots.map((s) => (
                  <div
                    key={s.name}
                    className="flex items-center justify-between rounded border border-white/[0.06] bg-[#0B0C0F] px-3 py-2 text-xs"
                  >
                    <span className="font-mono text-[#D1D5DB]">
                      {s.name} (v{s.version})
                    </span>
                    <button
                      type="button"
                      onClick={() => handleRollback(s.name)}
                      className="inline-flex items-center gap-1 text-[#38BDF8] hover:underline"
                    >
                      <RotateCcw className="h-3 w-3" strokeWidth={1.5} />
                      Geri Yükle
                    </button>
                  </div>
                ))}
                {dbBackups.slice(0, 5).map((b) => (
                  <div
                    key={b.name}
                    className="flex items-center justify-between rounded border border-white/[0.06] bg-[#0B0C0F] px-3 py-1.5 font-mono text-[11px] text-[#9CA3AF]"
                  >
                    <span>{b.name}</span>
                    <span className="tabular-nums">{b.size_kb} KB</span>
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      </div>

      {/* Store PR Packager */}
      <div className="rounded-xl border border-white/[0.08] bg-[#101216] p-5 space-y-4">
        <div className="flex items-center gap-2">
          <Share2 className="h-4 w-4 text-[#38BDF8]" strokeWidth={1.5} />
          <h2 className="text-sm font-medium text-[#F4F5F7]">Store&apos;a Gönder / Paketle (PR Hazırlayıcı)</h2>
        </div>

        <div className="grid grid-cols-1 gap-3 md:grid-cols-5">
          <select
            aria-label="Paket türü"
            value={packType}
            onChange={(e) => setPackType(e.target.value as "skill" | "tool")}
            className="rounded-lg border border-white/[0.08] bg-[#0B0C0F] px-3 py-2 text-xs text-[#F4F5F7]"
          >
            <option value="skill">Skill</option>
            <option value="tool">Tool</option>
          </select>

          {packType === "skill" ? (
            <select
              aria-label="Skill seç"
              value={packId}
              onChange={(e) => setPackId(e.target.value)}
              className="rounded-lg border border-white/[0.08] bg-[#0B0C0F] px-3 py-2 font-mono text-xs text-[#F4F5F7]"
            >
              {skills.map((s) => (
                <option key={s.id} value={s.id}>
                  {s.id}
                </option>
              ))}
            </select>
          ) : (
            <input
              value={packId}
              onChange={(e) => setPackId(e.target.value)}
              placeholder="Tool ID (örn. frontend-auditor)"
              className="rounded-lg border border-white/[0.08] bg-[#0B0C0F] px-3 py-2 font-mono text-xs text-[#F4F5F7]"
            />
          )}

          <input
            value={packAuthor}
            onChange={(e) => setPackAuthor(e.target.value)}
            placeholder="Yazar adı"
            className="rounded-lg border border-white/[0.08] bg-[#0B0C0F] px-3 py-2 text-xs text-[#F4F5F7]"
          />

          <select
            aria-label="Lisans"
            value={packLicense}
            onChange={(e) => setPackLicense(e.target.value)}
            className="rounded-lg border border-white/[0.08] bg-[#0B0C0F] px-3 py-2 font-mono text-xs text-[#F4F5F7]"
          >
            <option value="MIT">MIT</option>
            <option value="Apache-2.0">Apache-2.0</option>
            <option value="BSD-3-Clause">BSD-3-Clause</option>
            <option value="CC0-1.0">CC0-1.0</option>
          </select>

          <button
            type="button"
            onClick={handlePackageExport}
            className="rounded-lg bg-[#F4F5F7] px-3.5 py-2 text-xs font-medium text-[#090A0C] hover:bg-white"
          >
            Doğrula & Paketle
          </button>
        </div>

        <input
          value={packDesc}
          onChange={(e) => setPackDesc(e.target.value)}
          placeholder="Katalog açıklaması (opsiyonel)"
          className="w-full rounded-lg border border-white/[0.08] bg-[#0B0C0F] px-3 py-2 text-xs text-[#F4F5F7]"
        />

        {packResult && (
          <div className="space-y-3">
            <SecurityReportPanel report={packResult.security} />
            <div className="flex items-center justify-between">
              <span className="text-xs font-medium text-[#9CA3AF]">
                registry/catalog.json için hazır PR bloğu
              </span>
              <div className="flex gap-2">
                <button
                  type="button"
                  onClick={() =>
                    navigator.clipboard.writeText(JSON.stringify(packResult.catalog_entry, null, 2))
                  }
                  className="inline-flex items-center gap-1 rounded-lg border border-white/[0.12] px-3 py-1.5 text-xs text-[#D1D5DB]"
                >
                  <Copy className="h-3.5 w-3.5" strokeWidth={1.5} />
                  JSON Kopyala
                </button>
                <button
                  type="button"
                  onClick={downloadPackZip}
                  className="inline-flex items-center gap-1 rounded-lg bg-[#F4F5F7] px-3 py-1.5 text-xs font-medium text-[#090A0C]"
                >
                  <Download className="h-3.5 w-3.5" strokeWidth={1.5} />
                  {packResult.zip_filename} İndir
                </button>
              </div>
            </div>
            <pre className="max-h-52 overflow-auto rounded-lg border border-white/[0.06] bg-[#0B0C0F] p-3 font-mono text-[11px] text-[#D1D5DB]">
              {JSON.stringify(packResult.catalog_entry, null, 2)}
            </pre>
          </div>
        )}
      </div>
    </div>
  );
}
