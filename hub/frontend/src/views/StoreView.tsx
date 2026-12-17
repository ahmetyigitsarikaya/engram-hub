import { useMemo, useState } from "react";
import {
  Check,
  ExternalLink,
  Globe,
  Package,
  Plus,
  Search,
  ShieldCheck,
  Trash2,
  Upload,
  X,
} from "lucide-react";
import { apiFetch } from "../api";
import { SecurityReportPanel } from "../components/SecurityReportPanel";
import type { CatalogBundle, CatalogPackage, CatalogResponse, SecurityReport } from "../types";

interface Props {
  catalog: CatalogResponse | null;
  onRefresh: () => void;
  onActivity: (title: string, fn: () => Promise<string | void>) => Promise<void>;
}

interface StagedResult {
  stage_id: string;
  package_id: string;
  package_type: string;
  security: SecurityReport;
}

export function StoreView({ catalog, onRefresh, onActivity }: Props) {
  const [search, setSearch] = useState("");
  const [typeFilter, setTypeFilter] = useState<string>("all");
  const [tierFilter, setTierFilter] = useState<string>("all");
  const [selectedPkg, setSelectedPkg] = useState<CatalogPackage | null>(null);
  const [previewReport, setPreviewReport] = useState<SecurityReport | null>(null);
  const [previewLoading, setPreviewLoading] = useState(false);
  const [previewWarning, setPreviewWarning] = useState("");

  // Custom Add Modal state
  const [addModalOpen, setAddModalOpen] = useState(false);
  const [customUrl, setCustomUrl] = useState("");
  const [customId, setCustomId] = useState("");
  const [customType, setCustomType] = useState<"skill" | "tool" | "workflow">("skill");
  const [staged, setStaged] = useState<StagedResult | null>(null);
  const [stageError, setStageError] = useState("");
  const [stageBusy, setStageBusy] = useState(false);

  // Extra Registry Modal state
  const [regModalOpen, setRegModalOpen] = useState(false);
  const [newRegUrl, setNewRegUrl] = useState("");

  const packages = catalog?.packages ?? [];
  const bundles = catalog?.bundles ?? [];

  const filteredPackages = useMemo(() => {
    const q = search.trim().toLowerCase();
    return packages.filter((p) => {
      if (typeFilter !== "all" && p.type !== typeFilter) return false;
      if (tierFilter !== "all" && p.trust_tier !== tierFilter) return false;
      if (!q) return true;
      return (
        p.name.toLowerCase().includes(q) ||
        p.id.toLowerCase().includes(q) ||
        p.description.toLowerCase().includes(q) ||
        p.tags.some((t) => t.toLowerCase().includes(q))
      );
    });
  }, [packages, search, typeFilter, tierFilter]);

  async function openPackageDrawer(pkg: CatalogPackage) {
    setSelectedPkg(pkg);
    setPreviewReport(null);
    setPreviewWarning("");
    setPreviewLoading(true);
    try {
      const res = await apiFetch<{ security: SecurityReport | null; offline_warning?: string }>(
        `/api/store/package/${encodeURIComponent(pkg.id)}/preview`,
      );
      setPreviewReport(res.security);
      if (res.offline_warning) setPreviewWarning(res.offline_warning);
    } catch (err) {
      setPreviewWarning(err instanceof Error ? err.message : "Önizleme alınamadı.");
    } finally {
      setPreviewLoading(false);
    }
  }

  async function handleInstallCatalogPkg(pkg: CatalogPackage) {
    await onActivity(`Paket kuruluyor: ${pkg.name}`, async () => {
      await apiFetch(`/api/store/install/catalog/${encodeURIComponent(pkg.id)}`, {
        method: "POST",
        body: JSON.stringify({ confirm: true }),
      });
      onRefresh();
      return `${pkg.id} başarıyla kuruldu ve Antigravity ile eşitlendi.`;
    });
    setSelectedPkg(null);
  }

  async function handleUninstallCatalogPkg(pkg: CatalogPackage) {
    await onActivity(`Paket kaldırılıyor: ${pkg.name}`, async () => {
      await apiFetch(`/api/store/uninstall/${pkg.type}/${encodeURIComponent(pkg.id)}`, {
        method: "DELETE",
      });
      onRefresh();
      return `${pkg.id} kaldırıldı.`;
    });
    setSelectedPkg(null);
  }

  async function handleInstallBundle(bundle: CatalogBundle) {
    await onActivity(`Bundle kuruluyor: ${bundle.name}`, async () => {
      await apiFetch(`/api/store/install/bundle/${encodeURIComponent(bundle.id)}`, {
        method: "POST",
      });
      onRefresh();
      return `${bundle.package_ids.length} paket aktif edildi.`;
    });
  }

  async function handleStageUrl() {
    if (!customUrl.trim()) return;
    setStageBusy(true);
    setStageError("");
    setStaged(null);
    try {
      const res = await apiFetch<StagedResult>("/api/store/stage/url", {
        method: "POST",
        body: JSON.stringify({
          url: customUrl.trim(),
          package_id: customId.trim(),
          package_type: customType,
        }),
      });
      setStaged(res);
    } catch (err) {
      setStageError(err instanceof Error ? err.message : "İndirme başarısız.");
    } finally {
      setStageBusy(false);
    }
  }

  async function handleStageZip(file: File) {
    setStageBusy(true);
    setStageError("");
    setStaged(null);
    try {
      const fd = new FormData();
      fd.append("file", file);
      fd.append("package_id", customId.trim());
      fd.append("package_type", customType);
      const res = await apiFetch<StagedResult>("/api/store/stage/zip", {
        method: "POST",
        body: fd,
      });
      setStaged(res);
    } catch (err) {
      setStageError(err instanceof Error ? err.message : "ZIP taraması başarısız.");
    } finally {
      setStageBusy(false);
    }
  }

  async function handleCommitStaged() {
    if (!staged) return;
    await onActivity(`Harici paket kuruluyor: ${staged.package_id}`, async () => {
      await apiFetch(`/api/store/stage/${staged.stage_id}/commit`, {
        method: "POST",
        body: JSON.stringify({ override_id: customId.trim() || staged.package_id, override_type: customType }),
      });
      onRefresh();
      return `${staged.package_id} güvenlik onayı sonrası kuruldu.`;
    });
    setAddModalOpen(false);
    setStaged(null);
    setCustomUrl("");
    setCustomId("");
  }

  async function handleAddRegistry() {
    if (!newRegUrl.trim()) return;
    await onActivity("Özel registry ekleniyor", async () => {
      const cfg = await apiFetch<{ extra_registries: string[] }>("/api/config");
      const next = Array.from(new Set([...(cfg.extra_registries || []), newRegUrl.trim()]));
      await apiFetch("/api/config", {
        method: "PUT",
        body: JSON.stringify({ extra_registries: next }),
      });
      onRefresh();
      return "Yeni catalog.json kaynağı eklendi.";
    });
    setNewRegUrl("");
    setRegModalOpen(false);
  }

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-wrap items-start justify-between gap-4 border-b border-white/[0.08] pb-5">
        <div>
          <h1 className="text-2xl font-medium tracking-tight text-[#F4F5F7]">Store</h1>
          <p className="mt-1 text-sm text-[#9CA3AF]">
            Antigravity uyumlu resmi ve doğrulanmış topluluk skill, araç, MCP ve iş akışı kataloğu
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            onClick={() => {
              setAddModalOpen(true);
              setStaged(null);
              setStageError("");
            }}
            className="inline-flex items-center gap-2 rounded-lg bg-[#F4F5F7] px-3.5 py-2 text-xs font-medium text-[#090A0C] hover:bg-white transition-colors duration-150"
          >
            <Plus className="h-3.5 w-3.5" strokeWidth={1.5} />
            Özel Paket Ekle (GitHub / ZIP)
          </button>
          <button
            type="button"
            onClick={() => setRegModalOpen(true)}
            className="inline-flex items-center gap-2 rounded-lg border border-white/[0.12] bg-[#101216] px-3.5 py-2 text-xs font-medium text-[#D1D5DB] hover:bg-[#171A20] transition-colors duration-150"
          >
            <Globe className="h-3.5 w-3.5" strokeWidth={1.5} />
            Özel Kaynak (Registry) Ekle
          </button>
        </div>
      </div>

      {/* Filters */}
      <div className="flex flex-wrap items-center gap-3">
        <div className="relative flex-1 min-w-[220px]">
          <Search className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-[#6B7280]" strokeWidth={1.5} />
          <input
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Skill, araç, MCP veya etiket ara..."
            className="w-full rounded-lg border border-white/[0.08] bg-[#101216] py-2 pl-9 pr-3 text-xs text-[#F4F5F7] placeholder-[#6B7280] focus:border-[#38BDF8] focus:outline-none"
          />
        </div>

        <div className="flex flex-wrap items-center gap-1 rounded-lg border border-white/[0.08] bg-[#101216] p-1">
          {[
            ["all", "Tümü"],
            ["skill", "Skill"],
            ["tool", "Tool"],
            ["mcp_server", "MCP"],
            ["workflow", "Workflow"],
            ["bundle", "Bundle"],
          ].map(([val, label]) => (
            <button
              key={val}
              type="button"
              onClick={() => setTypeFilter(val)}
              className={`rounded-md px-2.5 py-1 text-xs transition-colors duration-100 ${
                typeFilter === val
                  ? "bg-[#171A20] text-[#F4F5F7] border border-white/[0.1]"
                  : "text-[#9CA3AF] hover:text-[#F4F5F7]"
              }`}
            >
              {label}
            </button>
          ))}
        </div>

        <select
          aria-label="Güven seviyesi filtresi"
          value={tierFilter}
          onChange={(e) => setTierFilter(e.target.value)}
          className="rounded-lg border border-white/[0.08] bg-[#101216] px-3 py-2 text-xs text-[#D1D5DB] focus:border-[#38BDF8] focus:outline-none"
        >
          <option value="all">Tüm kaynaklar</option>
          <option value="official">Resmi (Official)</option>
          <option value="verified_community">Doğrulanmış Topluluk</option>
          <option value="community">Topluluk</option>
        </select>
      </div>

      {/* Bundles section */}
      {(typeFilter === "all" || typeFilter === "bundle") && bundles.length > 0 && (
        <div className="space-y-3">
          <h2 className="text-xs font-medium text-[#9CA3AF]">Tek tıkla kurulabilen paket koleksiyonları (Bundles)</h2>
          <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
            {bundles.map((b) => (
              <div
                key={b.id}
                className="flex items-start justify-between gap-4 rounded-xl border border-white/[0.08] bg-[#101216] p-4"
              >
                <div className="space-y-1.5">
                  <div className="flex items-center gap-2">
                    <Package className="h-4 w-4 text-[#38BDF8]" strokeWidth={1.5} />
                    <h3 className="text-sm font-medium text-[#F4F5F7]">{b.name}</h3>
                    <span className="font-mono text-[11px] text-[#6B7280] tabular-nums">
                      {b.package_ids.length} paket
                    </span>
                  </div>
                  <p className="text-xs text-[#9CA3AF]">{b.description}</p>
                </div>
                <button
                  type="button"
                  onClick={() => handleInstallBundle(b)}
                  className="shrink-0 rounded-lg border border-white/[0.12] bg-[#171A20] px-3 py-1.5 text-xs font-medium text-[#F4F5F7] hover:bg-white/[0.1] transition-colors duration-150"
                >
                  Paketi Kur
                </button>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Package list */}
      {typeFilter !== "bundle" && (
        <div className="grid grid-cols-1 gap-3 md:grid-cols-2 xl:grid-cols-3">
          {filteredPackages.map((pkg) => (
            <button
              key={pkg.id}
              type="button"
              onClick={() => openPackageDrawer(pkg)}
              className="flex flex-col justify-between rounded-xl border border-white/[0.08] bg-[#101216] p-4 text-left hover:border-white/[0.18] hover:bg-[#14171D] transition-colors duration-150"
            >
              <div className="space-y-2">
                <div className="flex items-center justify-between gap-2">
                  <span className="rounded border border-white/[0.08] bg-[#171A20] px-2 py-0.5 font-mono text-[10px] uppercase text-[#9CA3AF]">
                    {pkg.type}
                  </span>
                  <div className="flex items-center gap-1.5">
                    <span className="font-mono text-[10px] text-[#6B7280]">{pkg.license}</span>
                    {pkg.installed && (
                      <span className="inline-flex items-center gap-1 rounded border border-[#22C55E]/30 bg-[#22C55E]/10 px-1.5 py-0.5 text-[10px] text-[#4ADE80]">
                        <Check className="h-3 w-3" strokeWidth={1.5} />
                        Kurulu
                      </span>
                    )}
                  </div>
                </div>
                <h3 className="text-sm font-medium text-[#F4F5F7]">{pkg.name}</h3>
                <p className="line-clamp-2 text-xs text-[#9CA3AF]">{pkg.description}</p>
              </div>

              <div className="mt-4 flex items-center justify-between border-t border-white/[0.06] pt-2.5 text-[11px] text-[#6B7280]">
                <span>{pkg.author}</span>
                <span className="font-mono">
                  {pkg.trust_tier === "official" ? "Official" : "Verified"}
                </span>
              </div>
            </button>
          ))}
        </div>
      )}

      {/* Package Detail Slide-over Drawer */}
      {selectedPkg && (
        <div
          className="fixed inset-0 z-50 flex justify-end bg-black/65"
          role="dialog"
          aria-modal="true"
          aria-label={selectedPkg.name}
        >
          <div className="flex h-full w-full max-w-2xl flex-col border-l border-white/[0.1] bg-[#0B0C0F]">
            <div className="flex items-start justify-between gap-4 border-b border-white/[0.08] px-6 py-4">
              <div>
                <div className="flex items-center gap-2">
                  <h2 className="text-base font-medium text-[#F4F5F7]">{selectedPkg.name}</h2>
                  <span className="rounded border border-white/[0.1] px-2 py-0.5 font-mono text-[11px] text-[#9CA3AF]">
                    {selectedPkg.license}
                  </span>
                  {selectedPkg.antigravity_compatible && (
                    <span className="inline-flex items-center gap-1 rounded border border-[#38BDF8]/30 bg-[#38BDF8]/10 px-2 py-0.5 text-[11px] text-[#38BDF8]">
                      <ShieldCheck className="h-3 w-3" strokeWidth={1.5} />
                      Antigravity Uyumlu
                    </span>
                  )}
                </div>
                <p className="mt-1 text-xs text-[#9CA3AF]">{selectedPkg.description}</p>
              </div>
              <button
                type="button"
                onClick={() => setSelectedPkg(null)}
                aria-label="Kapat"
                className="rounded p-1 text-[#6B7280] hover:bg-white/[0.06] hover:text-[#F4F5F7]"
              >
                <X className="h-4 w-4" strokeWidth={1.5} />
              </button>
            </div>

            <div className="flex-1 overflow-y-auto p-6 space-y-5">
              <div className="grid grid-cols-3 gap-3 rounded-lg border border-white/[0.08] bg-[#101216] p-3 text-xs">
                <div>
                  <span className="text-[#6B7280] block">ID</span>
                  <span className="font-mono text-[#F4F5F7]">{selectedPkg.id}</span>
                </div>
                <div>
                  <span className="text-[#6B7280] block">Çalışma Türü</span>
                  <span className="font-mono text-[#F4F5F7]">{selectedPkg.execution_type}</span>
                </div>
                <div>
                  <span className="text-[#6B7280] block">Kaynak</span>
                  <span className="font-mono text-[#F4F5F7]">{selectedPkg.source.repo || "builtin"}</span>
                </div>
              </div>

              {previewLoading && (
                <div className="rounded-lg border border-white/[0.08] bg-[#101216] p-6 text-center text-xs text-[#9CA3AF]">
                  Güvenlik tarayıcısı ve Markdown önizlemesi çalıştırılıyor...
                </div>
              )}

              {previewWarning && (
                <div className="rounded-lg border border-[#F59E0B]/30 bg-[#F59E0B]/10 p-3 text-xs text-[#FBBF24]">
                  {previewWarning}
                </div>
              )}

              {previewReport && (
                <>
                  <SecurityReportPanel report={previewReport} />
                  {previewReport.preview_markdown && (
                    <div>
                      <p className="mb-1.5 text-xs font-medium text-[#9CA3AF]">Markdown Önizleme</p>
                      <pre className="max-h-72 overflow-auto rounded-lg border border-white/[0.08] bg-[#101216] p-4 font-mono text-[11px] leading-relaxed text-[#D1D5DB] whitespace-pre-wrap">
                        {previewReport.preview_markdown}
                      </pre>
                    </div>
                  )}
                </>
              )}
            </div>

            <div className="flex items-center justify-between border-t border-white/[0.08] bg-[#101216] px-6 py-4">
              {selectedPkg.homepage ? (
                <a
                  href={selectedPkg.homepage}
                  target="_blank"
                  rel="noreferrer"
                  className="inline-flex items-center gap-1.5 text-xs text-[#9CA3AF] hover:text-[#F4F5F7]"
                >
                  Kaynak Sayfası
                  <ExternalLink className="h-3.5 w-3.5" strokeWidth={1.5} />
                </a>
              ) : (
                <span />
              )}

              <div className="flex items-center gap-2">
                {selectedPkg.installed && selectedPkg.trust_tier !== "official" && (
                  <button
                    type="button"
                    onClick={() => handleUninstallCatalogPkg(selectedPkg)}
                    className="inline-flex items-center gap-1.5 rounded-lg border border-[#EF4444]/30 bg-[#EF4444]/10 px-3.5 py-2 text-xs font-medium text-[#F87171] hover:bg-[#EF4444]/20 transition-colors duration-150"
                  >
                    <Trash2 className="h-3.5 w-3.5" strokeWidth={1.5} />
                    Kaldır
                  </button>
                )}
                <button
                  type="button"
                  disabled={previewLoading}
                  onClick={() => handleInstallCatalogPkg(selectedPkg)}
                  className="rounded-lg bg-[#F4F5F7] px-4 py-2 text-xs font-medium text-[#090A0C] hover:bg-white disabled:opacity-50 transition-colors duration-150"
                >
                  {selectedPkg.installed ? "Güncelle / Senkronize Et" : "Güvenlik Onayıyla Kur"}
                </button>
              </div>
            </div>
          </div>
        </div>
      )}

      {/* Custom Package Add Modal (GitHub URL / Raw / Local ZIP) */}
      {addModalOpen && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center bg-black/75 p-4"
          role="dialog"
          aria-modal="true"
          aria-label="Özel Paket Ekle"
        >
          <div className="w-full max-w-2xl rounded-xl border border-white/[0.12] bg-[#0B0C0F] overflow-hidden">
            <div className="flex items-center justify-between border-b border-white/[0.08] px-5 py-4">
              <div>
                <h2 className="text-sm font-medium text-[#F4F5F7]">Özel Paket Ekle (Zero-Git)</h2>
                <p className="text-xs text-[#9CA3AF]">
                  GitHub repo/alt klasör URL&apos;si, ham SKILL.md linki veya .zip arşivi — kurulum öncesi otomatik taranır
                </p>
              </div>
              <button
                type="button"
                onClick={() => setAddModalOpen(false)}
                aria-label="Kapat"
                className="rounded p-1 text-[#6B7280] hover:bg-white/[0.06] hover:text-[#F4F5F7]"
              >
                <X className="h-4 w-4" strokeWidth={1.5} />
              </button>
            </div>

            <div className="p-5 space-y-4 max-h-[75vh] overflow-y-auto">
              <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
                <div className="sm:col-span-2">
                  <label className="block text-xs text-[#9CA3AF] mb-1">Paket ID (opsiyonel)</label>
                  <input
                    value={customId}
                    onChange={(e) => setCustomId(e.target.value)}
                    placeholder="örn. my-custom-skill"
                    className="w-full rounded-lg border border-white/[0.08] bg-[#101216] px-3 py-2 text-xs text-[#F4F5F7] focus:border-[#38BDF8] focus:outline-none"
                  />
                </div>
                <div>
                  <label className="block text-xs text-[#9CA3AF] mb-1">Paket Türü</label>
                  <select
                    value={customType}
                    onChange={(e) => setCustomType(e.target.value as "skill" | "tool" | "workflow")}
                    className="w-full rounded-lg border border-white/[0.08] bg-[#101216] px-3 py-2 text-xs text-[#F4F5F7] focus:border-[#38BDF8] focus:outline-none"
                  >
                    <option value="skill">Skill (SKILL.md)</option>
                    <option value="tool">Python Tool (.py)</option>
                    <option value="workflow">Workflow (.md)</option>
                  </select>
                </div>
              </div>

              <div>
                <label className="block text-xs text-[#9CA3AF] mb-1">GitHub veya Raw URL</label>
                <div className="flex gap-2">
                  <input
                    value={customUrl}
                    onChange={(e) => setCustomUrl(e.target.value)}
                    placeholder="https://github.com/owner/repo/tree/main/skills/my-skill"
                    className="flex-1 rounded-lg border border-white/[0.08] bg-[#101216] px-3 py-2 text-xs text-[#F4F5F7] focus:border-[#38BDF8] focus:outline-none"
                  />
                  <button
                    type="button"
                    disabled={stageBusy || !customUrl.trim()}
                    onClick={handleStageUrl}
                    className="rounded-lg border border-white/[0.12] bg-[#171A20] px-3.5 py-2 text-xs font-medium text-[#F4F5F7] hover:bg-white/[0.1] disabled:opacity-50"
                  >
                    {stageBusy ? "Taranıyor..." : "İndir & Tara"}
                  </button>
                </div>
              </div>

              <div className="rounded-lg border border-dashed border-white/[0.14] bg-[#101216] p-4 text-center">
                <label className="inline-flex cursor-pointer items-center gap-2 text-xs text-[#D1D5DB] hover:text-[#F4F5F7]">
                  <Upload className="h-4 w-4 text-[#9CA3AF]" strokeWidth={1.5} />
                  <span>Veya yerel .zip paketi seçin (taranıp önizlenir)</span>
                  <input
                    type="file"
                    accept=".zip"
                    className="hidden"
                    onChange={(e) => {
                      const f = e.target.files?.[0];
                      if (f) handleStageZip(f);
                    }}
                  />
                </label>
              </div>

              {stageError && (
                <div className="rounded-lg border border-[#EF4444]/30 bg-[#EF4444]/10 p-3 text-xs text-[#F87171]">
                  {stageError}
                </div>
              )}

              {staged && <SecurityReportPanel report={staged.security} />}
            </div>

            <div className="flex items-center justify-end gap-2 border-t border-white/[0.08] bg-[#101216] px-5 py-3">
              <button
                type="button"
                onClick={() => setAddModalOpen(false)}
                className="rounded-lg border border-white/[0.1] px-3.5 py-2 text-xs text-[#9CA3AF] hover:text-[#F4F5F7]"
              >
                Vazgeç
              </button>
              <button
                type="button"
                disabled={!staged}
                onClick={handleCommitStaged}
                className="rounded-lg bg-[#F4F5F7] px-4 py-2 text-xs font-medium text-[#090A0C] hover:bg-white disabled:opacity-40"
              >
                Raporu Onayla ve Kur
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Extra Registry Modal */}
      {regModalOpen && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center bg-black/75 p-4"
          role="dialog"
          aria-modal="true"
          aria-label="Özel Kaynak Ekle"
        >
          <div className="w-full max-w-md rounded-xl border border-white/[0.12] bg-[#0B0C0F] p-5 space-y-4">
            <h2 className="text-sm font-medium text-[#F4F5F7]">Özel Registry (catalog.json) Ekle</h2>
            <input
              value={newRegUrl}
              onChange={(e) => setNewRegUrl(e.target.value)}
              placeholder="https://raw.githubusercontent.com/org/repo/main/registry/catalog.json"
              className="w-full rounded-lg border border-white/[0.08] bg-[#101216] px-3 py-2 text-xs text-[#F4F5F7] focus:border-[#38BDF8] focus:outline-none"
            />
            <div className="flex justify-end gap-2">
              <button
                type="button"
                onClick={() => setRegModalOpen(false)}
                className="rounded-lg border border-white/[0.1] px-3 py-1.5 text-xs text-[#9CA3AF]"
              >
                Vazgeç
              </button>
              <button
                type="button"
                onClick={handleAddRegistry}
                className="rounded-lg bg-[#F4F5F7] px-3.5 py-1.5 text-xs font-medium text-[#090A0C]"
              >
                Kaynağı Bağla
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
