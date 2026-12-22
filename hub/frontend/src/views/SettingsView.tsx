import { useEffect, useState } from "react";
import {
  Check,
  CheckCircle2,
  ChevronDown,
  Copy,
  Database,
  Download,
  DownloadCloud,
  RefreshCw,
  RotateCcw,
  Save,
  Share2,
  SlidersHorizontal,
} from "lucide-react";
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
  const [advancedOpen, setAdvancedOpen] = useState(false);
  const [checking, setChecking] = useState(false);

  const [release, setRelease] = useState<ReleaseInfo | null>(null);
  const [snapshots, setSnapshots] = useState<Array<{ name: string; version: string; path: string }>>([]);
  const [dbBackups, setDbBackups] = useState<Array<{ name: string; size_kb: number }>>([]);

  // Store PR Packager
  const [packId, setPackId] = useState("");
  const [packType, setPackType] = useState<"skill" | "tool">("skill");
  const [packAuthor, setPackAuthor] = useState("");
  const [packLicense, setPackLicense] = useState("MIT");
  const [packDesc, setPackDesc] = useState("");
  const [copiedJson, setCopiedJson] = useState(false);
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

  async function handleRecheck() {
    setChecking(true);
    await onActivity("Sürüm kontrolü yenileniyor", async () => {
      await loadAll();
      return "Sürüm ve yedek listesi güncellendi.";
    });
    setChecking(false);
  }

  async function handleSaveConfig() {
    await onActivity("Gelişmiş kaynak ayarları kaydediliyor", async () => {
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
      return "Kaynak ayarları güncellendi.";
    });
  }

  async function handleSelfUpdate() {
    await onActivity("Güncelleme uygulanıyor", async () => {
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
      return "Önceki sürüm geri yüklendi ve bağlı uygulamalar eşitlendi.";
    });
  }

  async function handlePackageExport() {
    if (!packId) return;
    await onActivity(`Store paketi hazırlanıyor: ${packId}`, async () => {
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

  function copyCatalogJson() {
    if (!packResult) return;
    navigator.clipboard.writeText(JSON.stringify(packResult.catalog_entry, null, 2));
    setCopiedJson(true);
    setTimeout(() => setCopiedJson(false), 1800);
  }

  const hasUpdate = Boolean(release?.update_available);

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-start justify-between gap-4 border-b border-hairline pb-5">
        <div>
          <h1 className="text-2xl font-medium tracking-tight text-fg">Güncelleme & Ayarlar</h1>
          <p className="mt-1 text-sm text-fg-2">
            Sürüm durumu, otomatik yedeklerden geri yükleme ve paket paylaşımı
          </p>
        </div>
        <button
          type="button"
          disabled={checking}
          onClick={handleRecheck}
          className="inline-flex items-center gap-2 rounded-lg border border-strong bg-surface px-3.5 py-2 text-xs font-medium text-fg hover:bg-elevated disabled:opacity-50 transition-colors duration-150"
        >
          <RefreshCw className={`h-3.5 w-3.5 ${checking ? "animate-spin" : ""}`} strokeWidth={1.5} />
          Güncellemeleri Denetle
        </button>
      </div>

      {/* Primary Asymmetric Grid: Version & Updates (5) + Backups & Rollback (7) */}
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-12">
        {/* Version & Self-Update */}
        <section className="rounded-xl border border-hairline bg-surface p-5 flex flex-col justify-between gap-4 lg:col-span-5">
          <div className="space-y-4">
            <div className="flex items-center justify-between gap-2">
              <h2 className="text-sm font-medium text-fg">Sürüm & Güncelleme</h2>
              <span
                className={`inline-flex items-center gap-1.5 rounded border px-2 py-0.5 text-xs ${
                  hasUpdate
                    ? "border-signal/30 bg-signal/10 text-signal"
                    : "border-ok/30 bg-ok/10 text-ok-fg"
                }`}
              >
                <CheckCircle2 className="h-3.5 w-3.5" strokeWidth={1.5} />
                {hasUpdate ? `Yeni: v${release?.latest_version}` : "Güncel"}
              </span>
            </div>

            <div className="grid grid-cols-2 gap-3 font-mono tabular-nums">
              <div className="rounded-lg border border-soft bg-sidebar p-3">
                <p className="text-[11px] text-fg-muted">Kurulu Sürüm</p>
                <p className="mt-1 text-lg font-medium text-fg">v{release?.local_version ?? "..."}</p>
              </div>
              <div className="rounded-lg border border-soft bg-sidebar p-3">
                <p className="text-[11px] text-fg-muted">Son Sürüm</p>
                <p className={`mt-1 text-lg font-medium ${hasUpdate ? "text-signal" : "text-fg-soft"}`}>
                  v{release?.latest_version ?? "..."}
                </p>
              </div>
            </div>

            {release?.message && (
              <p className="rounded-lg border border-soft bg-sidebar px-3 py-2.5 text-xs text-fg-2">
                {release.message}
              </p>
            )}

            {hasUpdate && release?.changelog && (
              <div className="space-y-1.5">
                <p className="text-xs text-fg-2">Sürüm Notları</p>
                <pre className="max-h-36 overflow-auto rounded-lg border border-soft bg-sidebar p-3 font-mono text-[11px] text-fg-soft whitespace-pre-wrap">
                  {release.changelog}
                </pre>
              </div>
            )}
          </div>

          <button
            type="button"
            disabled={!hasUpdate}
            onClick={handleSelfUpdate}
            className="inline-flex w-full items-center justify-center gap-2 rounded-lg bg-fg px-4 py-2.5 text-xs font-medium text-recess hover:bg-white disabled:cursor-not-allowed disabled:border disabled:border-hairline disabled:bg-elevated disabled:text-fg-muted disabled:hover:bg-elevated transition-colors duration-150"
          >
            <DownloadCloud className="h-4 w-4" strokeWidth={1.5} />
            {hasUpdate ? "Tek Tıkla Güncelle (Otomatik Yedekli)" : "En Güncel Sürüm Kurulu"}
          </button>
        </section>

        {/* Backups & Rollback */}
        <section className="rounded-xl border border-hairline bg-surface p-5 space-y-4 lg:col-span-7">
          <div className="flex items-center justify-between border-b border-soft pb-3">
            <div className="flex items-center gap-2">
              <Database className="h-4 w-4 text-fg-2" strokeWidth={1.5} />
              <h2 className="text-sm font-medium text-fg">Yedekler & Geri Yükleme</h2>
            </div>
            <span className="font-mono text-xs text-fg-muted tabular-nums">
              {snapshots.length} anlık görüntü · {dbBackups.length} DB yedeği
            </span>
          </div>

          {snapshots.length === 0 && dbBackups.length === 0 ? (
            <div className="py-8 text-center text-xs text-fg-2">
              Güncelleme veya senkronizasyon yapıldığında otomatik yedekler burada listelenir.
            </div>
          ) : (
            <div className="space-y-4">
              {snapshots.length > 0 && (
                <div className="space-y-1.5">
                  <p className="text-xs font-medium text-fg-2">Sistem Geri Yükleme Noktaları</p>
                  <div className="max-h-36 overflow-y-auto divide-y divide-soft rounded-lg border border-soft bg-sidebar">
                    {snapshots.map((s) => (
                      <div
                        key={s.name}
                        className="flex items-center justify-between gap-3 px-3 py-2 text-xs"
                      >
                        <div className="min-w-0 flex items-center gap-2">
                          <span className="truncate font-mono text-fg-soft">{s.name}</span>
                          <span className="shrink-0 rounded border border-hairline bg-elevated px-1.5 py-0.5 font-mono text-[10px] text-fg-2">
                            v{s.version}
                          </span>
                        </div>
                        <button
                          type="button"
                          onClick={() => handleRollback(s.name)}
                          className="inline-flex shrink-0 items-center gap-1 rounded px-2 py-1 text-xs text-signal hover:bg-signal/10 transition-colors duration-150"
                        >
                          <RotateCcw className="h-3 w-3" strokeWidth={1.5} />
                          Geri Yükle
                        </button>
                      </div>
                    ))}
                  </div>
                </div>
              )}

              {dbBackups.length > 0 && (
                <div className="space-y-1.5">
                  <p className="text-xs font-medium text-fg-2">Brain Veritabanı Yedekleri</p>
                  <div className="max-h-40 overflow-y-auto divide-y divide-soft rounded-lg border border-soft bg-sidebar">
                    {dbBackups.slice(0, 6).map((b) => (
                      <div
                        key={b.name}
                        className="flex items-center justify-between gap-3 px-3 py-2 font-mono text-[11px]"
                      >
                        <span className="truncate text-fg-soft">{b.name}</span>
                        <span className="shrink-0 text-fg-muted tabular-nums">{b.size_kb} KB</span>
                      </div>
                    ))}
                  </div>
                </div>
              )}
            </div>
          )}
        </section>
      </div>

      {/* Store PR Packager */}
      <section className="rounded-xl border border-hairline bg-surface p-5 space-y-4">
        <div className="flex items-center justify-between border-b border-soft pb-3">
          <div className="flex items-center gap-2">
            <Share2 className="h-4 w-4 text-signal" strokeWidth={1.5} />
            <div>
              <h2 className="text-sm font-medium text-fg">Store&apos;a Gönder / Paketle</h2>
              <p className="text-xs text-fg-2">
                Kendi skill veya aracını güvenlik taramasından geçirip paylaşılabilir .zip ve katalog bloğu üret
              </p>
            </div>
          </div>
        </div>

        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-5">
          <div>
            <label htmlFor="pack-type" className="mb-1 block text-xs text-fg-2">Tür</label>
            <select
              id="pack-type"
              value={packType}
              onChange={(e) => setPackType(e.target.value as "skill" | "tool")}
              className="w-full rounded-lg border border-hairline bg-sidebar px-3 py-2 text-xs text-fg"
            >
              <option value="skill">Skill</option>
              <option value="tool">Tool</option>
            </select>
          </div>

          <div>
            <label htmlFor="pack-id" className="mb-1 block text-xs text-fg-2">
              {packType === "skill" ? "Skill" : "Tool ID"}
            </label>
            {packType === "skill" ? (
              <select
                id="pack-id"
                value={packId}
                onChange={(e) => setPackId(e.target.value)}
                className="w-full rounded-lg border border-hairline bg-sidebar px-3 py-2 font-mono text-xs text-fg"
              >
                {skills.map((s) => (
                  <option key={s.id} value={s.id}>
                    {s.id}
                  </option>
                ))}
              </select>
            ) : (
              <input
                id="pack-id"
                value={packId}
                onChange={(e) => setPackId(e.target.value)}
                placeholder="örn. frontend-auditor"
                className="w-full rounded-lg border border-hairline bg-sidebar px-3 py-2 font-mono text-xs text-fg"
              />
            )}
          </div>

          <div>
            <label htmlFor="pack-author" className="mb-1 block text-xs text-fg-2">Yazar</label>
            <input
              id="pack-author"
              value={packAuthor}
              onChange={(e) => setPackAuthor(e.target.value)}
              placeholder="Adınız veya GitHub kullanıcı adı"
              className="w-full rounded-lg border border-hairline bg-sidebar px-3 py-2 text-xs text-fg"
            />
          </div>

          <div>
            <label htmlFor="pack-license" className="mb-1 block text-xs text-fg-2">Lisans</label>
            <select
              id="pack-license"
              value={packLicense}
              onChange={(e) => setPackLicense(e.target.value)}
              className="w-full rounded-lg border border-hairline bg-sidebar px-3 py-2 font-mono text-xs text-fg"
            >
              <option value="MIT">MIT</option>
              <option value="Apache-2.0">Apache-2.0</option>
              <option value="BSD-3-Clause">BSD-3-Clause</option>
              <option value="CC0-1.0">CC0-1.0</option>
            </select>
          </div>

          <div className="flex items-end">
            <button
              type="button"
              onClick={handlePackageExport}
              className="w-full rounded-lg bg-fg px-3.5 py-2 text-xs font-medium text-recess hover:bg-white transition-colors duration-150"
            >
              Doğrula & Paketle
            </button>
          </div>
        </div>

        <div>
          <label htmlFor="pack-desc" className="mb-1 block text-xs text-fg-2">Kısa Açıklama (opsiyonel)</label>
          <input
            id="pack-desc"
            value={packDesc}
            onChange={(e) => setPackDesc(e.target.value)}
            placeholder="Bu paketin ne yaptığını tek cümlede özetleyin"
            className="w-full rounded-lg border border-hairline bg-sidebar px-3 py-2 text-xs text-fg"
          />
        </div>

        {packResult && (
          <div className="space-y-3 pt-2 border-t border-soft">
            <SecurityReportPanel report={packResult.security} />
            <div className="flex flex-wrap items-center justify-between gap-2">
              <span className="text-xs font-medium text-fg-2">
                registry/catalog.json için hazır PR bloğu
              </span>
              <div className="flex gap-2">
                <button
                  type="button"
                  onClick={copyCatalogJson}
                  className="inline-flex items-center gap-1.5 rounded-lg border border-strong px-3 py-1.5 text-xs text-fg-soft hover:bg-elevated transition-colors duration-150"
                >
                  {copiedJson ? (
                    <Check className="h-3.5 w-3.5 text-ok-fg" strokeWidth={1.5} />
                  ) : (
                    <Copy className="h-3.5 w-3.5" strokeWidth={1.5} />
                  )}
                  {copiedJson ? "Kopyalandı" : "JSON Kopyala"}
                </button>
                <button
                  type="button"
                  onClick={downloadPackZip}
                  className="inline-flex items-center gap-1.5 rounded-lg bg-fg px-3 py-1.5 text-xs font-medium text-recess hover:bg-white transition-colors duration-150"
                >
                  <Download className="h-3.5 w-3.5" strokeWidth={1.5} />
                  {packResult.zip_filename} İndir
                </button>
              </div>
            </div>
            <pre className="max-h-52 overflow-auto rounded-lg border border-soft bg-sidebar p-3 font-mono text-[11px] text-fg-soft">
              {JSON.stringify(packResult.catalog_entry, null, 2)}
            </pre>
          </div>
        )}
      </section>

      {/* Collapsible Advanced Source Settings (Hidden by default) */}
      <section className="rounded-xl border border-hairline bg-surface">
        <button
          type="button"
          aria-expanded={advancedOpen}
          onClick={() => setAdvancedOpen((v) => !v)}
          className="flex w-full items-center justify-between px-5 py-3.5 text-left text-xs font-medium text-fg-2 hover:text-fg transition-colors duration-150"
        >
          <span className="inline-flex items-center gap-2">
            <SlidersHorizontal className="h-3.5 w-3.5 text-fg-muted" strokeWidth={1.5} />
            Gelişmiş Kaynak Ayarları (Özel GitHub Deposu, Token & Ek Registry)
          </span>
          <ChevronDown
            className={`h-4 w-4 text-fg-muted transition-transform duration-150 ${advancedOpen ? "rotate-180" : ""}`}
            strokeWidth={1.5}
          />
        </button>

        {advancedOpen && (
          <div className="border-t border-soft px-5 py-4 space-y-4">
            <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
              <div className="sm:col-span-2">
                <label htmlFor="adv-gh-repo" className="mb-1 block text-xs text-fg-2">
                  GitHub Repo (owner/repo)
                </label>
                <input
                  id="adv-gh-repo"
                  value={ghRepo}
                  onChange={(e) => setGhRepo(e.target.value)}
                  placeholder="ahmetyigitsarikaya/engram-hub"
                  className="w-full rounded-lg border border-hairline bg-sidebar px-3 py-2 font-mono text-xs text-fg"
                />
              </div>
              <div>
                <label htmlFor="adv-branch" className="mb-1 block text-xs text-fg-2">
                  Branch
                </label>
                <input
                  id="adv-branch"
                  value={branch}
                  onChange={(e) => setBranch(e.target.value)}
                  className="w-full rounded-lg border border-hairline bg-sidebar px-3 py-2 font-mono text-xs text-fg"
                />
              </div>
            </div>

            <div>
              <label htmlFor="adv-token" className="mb-1 block text-xs text-fg-2">
                GitHub Token (opsiyonel — API limitini artırmak için){" "}
                {cfg?.has_github_token && <span className="text-ok-fg">(kayıtlı)</span>}
              </label>
              <input
                id="adv-token"
                type="password"
                value={token}
                onChange={(e) => setToken(e.target.value)}
                placeholder={cfg?.has_github_token ? "Değiştirmek için yeni token girin" : "ghp_..."}
                className="w-full rounded-lg border border-hairline bg-sidebar px-3 py-2 font-mono text-xs text-fg"
              />
            </div>

            <div>
              <label htmlFor="adv-regs" className="mb-1 block text-xs text-fg-2">
                Ek Registry URL&apos;leri (satır başına bir catalog.json)
              </label>
              <textarea
                id="adv-regs"
                rows={2}
                value={extraRegs}
                onChange={(e) => setExtraRegs(e.target.value)}
                placeholder="https://raw.githubusercontent.com/.../catalog.json"
                className="w-full rounded-lg border border-hairline bg-sidebar p-3 font-mono text-xs text-fg"
              />
            </div>

            <button
              type="button"
              onClick={handleSaveConfig}
              className="inline-flex items-center gap-1.5 rounded-lg border border-strong bg-elevated px-4 py-2 text-xs font-medium text-fg hover:bg-white/[0.08] transition-colors duration-150"
            >
              <Save className="h-3.5 w-3.5" strokeWidth={1.5} />
              Kaynak Ayarlarını Kaydet
            </button>
          </div>
        )}
      </section>
    </div>
  );
}
