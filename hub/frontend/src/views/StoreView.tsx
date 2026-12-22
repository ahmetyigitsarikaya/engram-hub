import { useMemo, useState } from "react";
import {
  Check,
  ExternalLink,
  Globe,
  Loader2,
  Package,
  Plus,
  Search,
  ShieldCheck,
  Trash2,
  Upload,
  X,
} from "lucide-react";
import { apiFetch } from "../api";
import { useI18n } from "../i18n/I18nContext";
import { SecurityReportPanel } from "../components/SecurityReportPanel";
import { formatSizeKb } from "../utils/format";
import type {
  BundleInstallResponse,
  CatalogBundle,
  CatalogPackage,
  CatalogResponse,
  DownloadJob,
  SecurityReport,
} from "../types";

interface Props {
  catalog: CatalogResponse | null;
  onRefresh: () => void;
  onActivity: (title: string, fn: () => Promise<string | void>) => Promise<void>;
  activeDownload?: DownloadJob | null;
  onDownloadStarted?: () => void;
}

interface StagedResult {
  stage_id: string;
  package_id: string;
  package_type: string;
  security: SecurityReport;
}

export function StoreView({ catalog, onRefresh, onActivity, activeDownload, onDownloadStarted }: Props) {
  const { t, intlTag } = useI18n();
  const [search, setSearch] = useState("");
  const [typeFilter, setTypeFilter] = useState<string>("all");
  const [tierFilter, setTierFilter] = useState<string>("all");
  const [visibleCount, setVisibleCount] = useState<number>(48);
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
  const selectedSizeKb = selectedPkg?.estimated_size_kb ?? 0;
  const hasSelectedSize = selectedSizeKb > 0;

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
      setPreviewWarning(err instanceof Error ? err.message : t("store.previewError"));
    } finally {
      setPreviewLoading(false);
    }
  }

  async function handleInstallCatalogPkg(pkg: CatalogPackage) {
    await onActivity(t("store.actInstalling", { name: pkg.name }), async () => {
      await apiFetch(`/api/store/install/catalog/${encodeURIComponent(pkg.id)}`, {
        method: "POST",
        body: JSON.stringify({ confirm: true }),
      });
      onRefresh();
      return t("store.actInstalled", { id: pkg.id });
    });
    setSelectedPkg(null);
  }

  async function handleUninstallCatalogPkg(pkg: CatalogPackage) {
    await onActivity(t("store.actUninstalling", { name: pkg.name }), async () => {
      await apiFetch(`/api/store/uninstall/${pkg.type}/${encodeURIComponent(pkg.id)}`, {
        method: "DELETE",
      });
      onRefresh();
      return t("store.actUninstalled", { id: pkg.id });
    });
    setSelectedPkg(null);
  }

  async function handleInstallBundle(bundle: CatalogBundle) {
    await onActivity(t("store.actBundle", { name: bundle.name }), async () => {
      const res = await apiFetch<BundleInstallResponse>(
        `/api/store/install/bundle/${encodeURIComponent(bundle.id)}`,
        { method: "POST" },
      );
      if (res.mode === "background") {
        onDownloadStarted?.();
        return t("store.actBundleStarted", {
          count: res.job?.total ?? bundle.package_ids.length,
        });
      }
      onRefresh();
      return t("store.actBundleOk", {
        count: res.activated_packages?.length ?? bundle.package_ids.length,
      });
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
      setStageError(err instanceof Error ? err.message : t("store.downloadFailed"));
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
      setStageError(err instanceof Error ? err.message : t("store.zipScanFailed"));
    } finally {
      setStageBusy(false);
    }
  }

  async function handleCommitStaged() {
    if (!staged) return;
    await onActivity(t("store.actCommitting", { id: staged.package_id }), async () => {
      await apiFetch(`/api/store/stage/${staged.stage_id}/commit`, {
        method: "POST",
        body: JSON.stringify({ override_id: customId.trim() || staged.package_id, override_type: customType }),
      });
      onRefresh();
      return t("store.actCommitted", { id: staged.package_id });
    });
    setAddModalOpen(false);
    setStaged(null);
    setCustomUrl("");
    setCustomId("");
  }

  async function handleAddRegistry() {
    if (!newRegUrl.trim()) return;
    await onActivity(t("store.actRegistryAdding"), async () => {
      const cfg = await apiFetch<{ extra_registries: string[] }>("/api/config");
      const next = Array.from(new Set([...(cfg.extra_registries || []), newRegUrl.trim()]));
      await apiFetch("/api/config", {
        method: "PUT",
        body: JSON.stringify({ extra_registries: next }),
      });
      onRefresh();
      return t("store.actRegistryAdded");
    });
    setNewRegUrl("");
    setRegModalOpen(false);
  }

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-wrap items-start justify-between gap-4 border-b border-hairline pb-5">
        <div>
          <h1 className="text-2xl font-medium tracking-tight text-fg">{t("store.title")}</h1>
          <p className="mt-1 text-sm text-fg-2">
            {t("store.subtitle")}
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
            className="inline-flex items-center gap-2 rounded-lg bg-fg px-3.5 py-2 text-xs font-medium text-recess hover:bg-white transition-colors duration-150"
          >
            <Plus className="h-3.5 w-3.5" strokeWidth={1.5} />
            {t("store.addCustom")}
          </button>
          <button
            type="button"
            onClick={() => setRegModalOpen(true)}
            className="inline-flex items-center gap-2 rounded-lg border border-strong bg-surface px-3.5 py-2 text-xs font-medium text-fg-soft hover:bg-elevated transition-colors duration-150"
          >
            <Globe className="h-3.5 w-3.5" strokeWidth={1.5} />
            {t("store.addRegistry")}
          </button>
        </div>
      </div>

      {/* Filters */}
      <div className="flex flex-wrap items-center gap-3">
        <div className="relative flex-1 min-w-[220px]">
          <Search className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-fg-muted" strokeWidth={1.5} />
          <input aria-label={t("store.searchLabel")}
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder={t("store.searchPlaceholder")}
            className="w-full rounded-lg border border-hairline bg-surface py-2 pl-9 pr-3 text-xs text-fg placeholder:text-fg-muted focus:border-signal focus:outline-none"
          />
        </div>

        <div className="flex flex-wrap items-center gap-1 rounded-lg border border-hairline bg-surface p-1">
          {[
            ["all", t("store.filterAll")],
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
                  ? "bg-elevated text-fg border border-hairline"
                  : "text-fg-2 hover:text-fg"
              }`}
            >
              {label}
            </button>
          ))}
        </div>

        <select
          aria-label={t("store.trustFilterLabel")}
          value={tierFilter}
          onChange={(e) => setTierFilter(e.target.value)}
          className="rounded-lg border border-hairline bg-surface px-3 py-2 text-xs text-fg-soft focus:border-signal focus:outline-none"
        >
          <option value="all">{t("store.trustAll")}</option>
          <option value="official">{t("store.trustOfficial")}</option>
          <option value="verified_community">{t("store.trustVerified")}</option>
          <option value="community">{t("store.trustCommunity")}</option>
        </select>
      </div>

      {/* Bundles section */}
      {(typeFilter === "all" || typeFilter === "bundle") && bundles.length > 0 && (
        <div className="space-y-3">
          <h2 className="text-xs font-medium text-fg-2">{t("store.bundlesTitle")}</h2>
          <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
            {bundles.map((b) => {
              const active = activeDownload && activeDownload.bundle_id === b.id ? activeDownload : null;
              const anyActive = Boolean(activeDownload);
              const size = formatSizeKb(b.estimated_size_kb, intlTag);
              const hasSize = typeof b.estimated_size_kb === "number" && b.estimated_size_kb > 0;
              const cardPercent = active ? Math.max(0, Math.min(100, Math.round(active.percent))) : 0;
              return (
                <div
                  key={b.id}
                  className="flex items-start justify-between gap-4 rounded-xl border border-hairline bg-surface p-4"
                >
                  <div className="min-w-0 flex-1 space-y-1.5">
                    <div className="flex flex-wrap items-center gap-x-2 gap-y-1">
                      <Package className="h-4 w-4 shrink-0 text-signal" strokeWidth={1.5} />
                      <h3 className="text-sm font-medium text-fg">{b.name}</h3>
                      <span className="font-mono text-[11px] text-fg-muted tabular-nums">
                        {t("store.pkgCount", { count: b.package_ids.length })}
                      </span>
                      {hasSize && (
                        <span
                          title={t("store.estimatedDownload", { size })}
                          aria-label={t("store.estimatedDownload", { size })}
                          className="inline-flex items-center rounded border border-hairline bg-elevated px-1.5 py-0.5 font-mono text-[10px] text-fg-2 tabular-nums"
                        >
                          ~{size}
                        </span>
                      )}
                    </div>
                    <p className="text-xs text-fg-2">{b.description}</p>
                    {active && (
                      <div
                        className="space-y-1 pt-1"
                        role="progressbar"
                        aria-label={t("downloads.progressAria", { name: b.name })}
                        aria-valuemin={0}
                        aria-valuemax={100}
                        aria-valuenow={cardPercent}
                      >
                        <div className="h-1.5 w-full overflow-hidden rounded-full border border-hairline bg-recess">
                          <div
                            className="h-full rounded-full bg-signal transition-[width] duration-300 motion-reduce:transition-none"
                            style={{ width: `${cardPercent}%` }}
                          />
                        </div>
                        <p className="font-mono text-[10px] text-signal tabular-nums">
                          {t("downloads.progress", { completed: active.completed, total: active.total })} · {cardPercent}%
                        </p>
                      </div>
                    )}
                  </div>
                  <button
                    type="button"
                    disabled={anyActive}
                    onClick={() => handleInstallBundle(b)}
                    className="inline-flex shrink-0 items-center gap-1.5 rounded-lg border border-strong bg-elevated px-3 py-1.5 text-xs font-medium text-fg hover:bg-white/[0.1] disabled:cursor-not-allowed disabled:opacity-50 transition-colors duration-150"
                  >
                    {active && <Loader2 className="h-3 w-3 motion-safe:animate-spin" strokeWidth={1.5} />}
                    {active
                      ? t("store.installingProgress", { percent: cardPercent })
                      : anyActive
                        ? t("store.bundleBusy")
                        : t("store.installBundleBtn")}
                  </button>
                </div>
              );
            })}
          </div>
        </div>
      )}

      {/* Package list */}
      {typeFilter !== "bundle" && (
        <div className="space-y-4">
          <div className="flex items-center justify-between text-xs text-fg-muted font-mono tabular-nums">
            <span>
              {Math.min(visibleCount, filteredPackages.length)} / {filteredPackages.length}
            </span>
          </div>
          <div className="grid grid-cols-1 gap-3 md:grid-cols-2 xl:grid-cols-3">
          {filteredPackages.slice(0, visibleCount).map((pkg) => (
            <button
              key={pkg.id}
              type="button"
              onClick={() => openPackageDrawer(pkg)}
              className="flex flex-col justify-between rounded-xl border border-hairline bg-surface p-4 text-left hover:border-white/[0.18] hover:bg-elevated transition-colors duration-150"
            >
              <div className="space-y-2">
                <div className="flex items-center justify-between gap-2">
                  <span className="rounded border border-hairline bg-elevated px-2 py-0.5 font-mono text-[10px] uppercase text-fg-2">
                    {pkg.type}
                  </span>
                  <div className="flex items-center gap-1.5">
                    <span className="font-mono text-[10px] text-fg-muted">{pkg.license}</span>
                    {pkg.installed && (
                      <span className="inline-flex items-center gap-1 rounded border border-ok/30 bg-ok/10 px-1.5 py-0.5 text-[10px] text-ok-fg">
                        <Check className="h-3 w-3" strokeWidth={1.5} />
                        {t("store.installedBadge")}
                      </span>
                    )}
                  </div>
                </div>
                <h3 className="text-sm font-medium text-fg">{pkg.name}</h3>
                <p className="line-clamp-2 text-xs text-fg-2">{pkg.description}</p>
              </div>

              <div className="mt-4 flex items-center justify-between gap-2 border-t border-soft pt-2.5 text-[11px] text-fg-muted">
                <span className="min-w-0 truncate">{pkg.author}</span>
                <span className="flex shrink-0 items-center gap-2">
                  {typeof pkg.estimated_size_kb === "number" && pkg.estimated_size_kb > 0 && (
                    <span
                      title={t("store.estimatedDownload", {
                        size: formatSizeKb(pkg.estimated_size_kb, intlTag),
                      })}
                      className="font-mono tabular-nums"
                    >
                      ~{formatSizeKb(pkg.estimated_size_kb, intlTag)}
                    </span>
                  )}
                  <span className="font-mono">
                    {pkg.trust_tier === "official" ? t("store.officialBadge") : t("store.verifiedBadge")}
                  </span>
                </span>
              </div>
            </button>
          ))}
          </div>
          {filteredPackages.length > visibleCount && (
            <div className="flex flex-wrap justify-center gap-2 pt-2">
              <button
                type="button"
                onClick={() => setVisibleCount((c) => c + 48)}
                className="rounded-lg border border-strong bg-surface px-4 py-2 text-xs font-medium text-fg hover:bg-elevated transition-colors duration-150"
              >
                +48 ({filteredPackages.length - visibleCount})
              </button>
              {filteredPackages.length - visibleCount > 48 && (
                <button
                  type="button"
                  onClick={() => setVisibleCount(filteredPackages.length)}
                  className="rounded-lg border border-hairline bg-surface px-4 py-2 text-xs font-medium text-fg-2 hover:bg-elevated hover:text-fg transition-colors duration-150"
                >
                  {t("store.showAll", { count: filteredPackages.length })}
                </button>
              )}
            </div>
          )}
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
          <div className="flex h-full w-full max-w-2xl flex-col border-l border-hairline bg-sidebar">
            <div className="flex items-start justify-between gap-4 border-b border-hairline px-6 py-4">
              <div>
                <div className="flex items-center gap-2">
                  <h2 className="text-base font-medium text-fg">{selectedPkg.name}</h2>
                  <span className="rounded border border-hairline px-2 py-0.5 font-mono text-[11px] text-fg-2">
                    {selectedPkg.license}
                  </span>
                  {selectedPkg.antigravity_compatible && (
                    <span className="inline-flex items-center gap-1 rounded border border-signal/30 bg-signal/10 px-2 py-0.5 text-[11px] text-signal">
                      <ShieldCheck className="h-3 w-3" strokeWidth={1.5} />
                      {t("store.compatBadge")}
                    </span>
                  )}
                </div>
                <p className="mt-1 text-xs text-fg-2">{selectedPkg.description}</p>
              </div>
              <button
                type="button"
                onClick={() => setSelectedPkg(null)}
                aria-label={t("common.closeDialog")}
                className="rounded p-1 text-fg-muted hover:bg-white/[0.06] hover:text-fg"
              >
                <X className="h-4 w-4" strokeWidth={1.5} />
              </button>
            </div>

            <div className="flex-1 overflow-y-auto p-6 space-y-5">
              <div
                className={`grid gap-3 rounded-lg border border-hairline bg-surface p-3 text-xs ${
                  hasSelectedSize ? "grid-cols-2 sm:grid-cols-4" : "grid-cols-3"
                }`}
              >
                <div>
                  <span className="text-fg-muted block">ID</span>
                  <span className="font-mono text-fg">{selectedPkg.id}</span>
                </div>
                <div>
                  <span className="text-fg-muted block">{t("store.executionType")}</span>
                  <span className="font-mono text-fg">{selectedPkg.execution_type}</span>
                </div>
                <div>
                  <span className="text-fg-muted block">{t("store.source")}</span>
                  <span className="font-mono text-fg">{selectedPkg.source.repo || "builtin"}</span>
                </div>
                {hasSelectedSize && (
                  <div>
                    <span className="text-fg-muted block">{t("store.estimatedSizeLabel")}</span>
                    <span className="font-mono text-fg tabular-nums">
                      ~{formatSizeKb(selectedSizeKb, intlTag)}
                    </span>
                  </div>
                )}
              </div>

              {previewLoading && (
                <div className="rounded-lg border border-hairline bg-surface p-6 text-center text-xs text-fg-2">
                  {t("store.previewRunning")}
                </div>
              )}

              {previewWarning && (
                <div className="rounded-lg border border-warn/30 bg-warn/10 p-3 text-xs text-warn-fg">
                  {previewWarning}
                </div>
              )}

              {previewReport && (
                <>
                  <SecurityReportPanel report={previewReport} />
                  {previewReport.preview_markdown && (
                    <div>
                      <p className="mb-1.5 text-xs font-medium text-fg-2">{t("store.previewTitle")}</p>
                      <pre className="max-h-72 overflow-auto rounded-lg border border-hairline bg-surface p-4 font-mono text-[11px] leading-relaxed text-fg-soft whitespace-pre-wrap">
                        {previewReport.preview_markdown}
                      </pre>
                    </div>
                  )}
                </>
              )}
            </div>

            <div className="flex items-center justify-between border-t border-hairline bg-surface px-6 py-4">
              {selectedPkg.homepage ? (
                <a
                  href={selectedPkg.homepage}
                  target="_blank"
                  rel="noreferrer"
                  className="inline-flex items-center gap-1.5 text-xs text-fg-2 hover:text-fg"
                >
                  {t("store.sourcePage")}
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
                    className="inline-flex items-center gap-1.5 rounded-lg border border-danger/30 bg-danger/10 px-3.5 py-2 text-xs font-medium text-danger-fg hover:bg-danger/20 transition-colors duration-150"
                  >
                    <Trash2 className="h-3.5 w-3.5" strokeWidth={1.5} />
                    {t("store.uninstall")}
                  </button>
                )}
                <button
                  type="button"
                  disabled={previewLoading}
                  onClick={() => handleInstallCatalogPkg(selectedPkg)}
                  className="rounded-lg bg-fg px-4 py-2 text-xs font-medium text-recess hover:bg-white disabled:opacity-50 transition-colors duration-150"
                >
                  {selectedPkg.installed ? t("store.updateSync") : t("store.installApproved")}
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
          aria-label={t("store.addCustom")}
        >
          <div className="w-full max-w-2xl rounded-xl border border-strong bg-sidebar overflow-hidden">
            <div className="flex items-center justify-between border-b border-hairline px-5 py-4">
              <div>
                <h2 className="text-sm font-medium text-fg">{t("store.addModalTitle")}</h2>
                <p className="text-xs text-fg-2">
                  {t("store.addModalDesc")}
                </p>
              </div>
              <button
                type="button"
                onClick={() => setAddModalOpen(false)}
                aria-label={t("common.closeDialog")}
                className="rounded p-1 text-fg-muted hover:bg-white/[0.06] hover:text-fg"
              >
                <X className="h-4 w-4" strokeWidth={1.5} />
              </button>
            </div>

            <div className="p-5 space-y-4 max-h-[75vh] overflow-y-auto">
              <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
                <div className="sm:col-span-2">
                  <label htmlFor="store-paket-id-opsiyonel" className="block text-xs text-fg-2 mb-1">{t("store.pkgIdLabel")}</label>
                  <input id="store-paket-id-opsiyonel"
                    value={customId}
                    onChange={(e) => setCustomId(e.target.value)}
                    placeholder={t("store.pkgIdPlaceholder")}
                    className="w-full rounded-lg border border-hairline bg-surface px-3 py-2 text-xs text-fg focus:border-signal focus:outline-none"
                  />
                </div>
                <div>
                  <label htmlFor="store-paket-turu" className="block text-xs text-fg-2 mb-1">{t("store.pkgTypeLabel")}</label>
                  <select id="store-paket-turu"
                    value={customType}
                    onChange={(e) => setCustomType(e.target.value as "skill" | "tool" | "workflow")}
                    className="w-full rounded-lg border border-hairline bg-surface px-3 py-2 text-xs text-fg focus:border-signal focus:outline-none"
                  >
                    <option value="skill">Skill (SKILL.md)</option>
                    <option value="tool">Python Tool (.py)</option>
                    <option value="workflow">Workflow (.md)</option>
                  </select>
                </div>
              </div>

              <div>
                <label className="block text-xs text-fg-2 mb-1">{t("store.urlLabel")}</label>
                <div className="flex gap-2">
                  <input aria-label="https://github.com/owner/repo/tree/main/skills/my-skill"
                    value={customUrl}
                    onChange={(e) => setCustomUrl(e.target.value)}
                    placeholder="https://github.com/owner/repo/tree/main/skills/my-skill"
                    className="flex-1 rounded-lg border border-hairline bg-surface px-3 py-2 text-xs text-fg focus:border-signal focus:outline-none"
                  />
                  <button
                    type="button"
                    disabled={stageBusy || !customUrl.trim()}
                    onClick={handleStageUrl}
                    className="rounded-lg border border-strong bg-elevated px-3.5 py-2 text-xs font-medium text-fg hover:bg-white/[0.1] disabled:opacity-50"
                  >
                    {stageBusy ? t("store.scanning") : t("store.downloadScan")}
                  </button>
                </div>
              </div>

              <div className="rounded-lg border border-dashed border-strong bg-surface p-4 text-center">
                <label className="inline-flex cursor-pointer items-center gap-2 text-xs text-fg-soft hover:text-fg">
                  <Upload className="h-4 w-4 text-fg-2" strokeWidth={1.5} />
                  <span>{t("store.orLocalZip")}</span>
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
                <div className="rounded-lg border border-danger/30 bg-danger/10 p-3 text-xs text-danger-fg">
                  {stageError}
                </div>
              )}

              {staged && <SecurityReportPanel report={staged.security} />}
            </div>

            <div className="flex items-center justify-end gap-2 border-t border-hairline bg-surface px-5 py-3">
              <button
                type="button"
                onClick={() => setAddModalOpen(false)}
                className="rounded-lg border border-hairline px-3.5 py-2 text-xs text-fg-2 hover:text-fg"
              >
                {t("common.cancel")}
              </button>
              <button
                type="button"
                disabled={!staged}
                onClick={handleCommitStaged}
                className="rounded-lg bg-fg px-4 py-2 text-xs font-medium text-recess hover:bg-white disabled:opacity-40"
              >
                {t("store.confirmInstall")}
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
          aria-label={t("store.addRegistry")}
        >
          <div className="w-full max-w-md rounded-xl border border-strong bg-sidebar p-5 space-y-4">
            <h2 className="text-sm font-medium text-fg">{t("store.registryModalTitle")}</h2>
            <input aria-label="https://raw.githubusercontent.com/org/repo/main/registry/catalog.json"
              value={newRegUrl}
              onChange={(e) => setNewRegUrl(e.target.value)}
              placeholder="https://raw.githubusercontent.com/org/repo/main/registry/catalog.json"
              className="w-full rounded-lg border border-hairline bg-surface px-3 py-2 text-xs text-fg focus:border-signal focus:outline-none"
            />
            <div className="flex justify-end gap-2">
              <button
                type="button"
                onClick={() => setRegModalOpen(false)}
                className="rounded-lg border border-hairline px-3 py-1.5 text-xs text-fg-2"
              >
                {t("common.cancel")}
              </button>
              <button
                type="button"
                onClick={handleAddRegistry}
                className="rounded-lg bg-fg px-3.5 py-1.5 text-xs font-medium text-recess"
              >
                {t("store.registryConnect")}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
