import React, { useEffect, useState } from "react";
import {
  Cloud,
  DownloadCloud,
  ExternalLink,
  HardDrive,
  KeyRound,
  LogOut,
  RefreshCw,
  ShieldCheck,
} from "lucide-react";
import { apiFetch } from "../api";
import { useI18n } from "../i18n/I18nContext";
import type { HubCloudStatus } from "../types";

interface Props {
  cloudStatus: HubCloudStatus | null;
  onStatusChange: (next: HubCloudStatus) => void;
  onRefreshCore: () => Promise<void>;
  onActivity: (title: string, fn: () => Promise<string | void>) => Promise<void>;
}

export function CloudAccountView({
  cloudStatus,
  onStatusChange,
  onRefreshCore,
  onActivity,
}: Props) {
  const { t, formatLimit, formatNumber } = useI18n();
  const [authMode, setAuthMode] = useState<"login" | "register">("login");
  // FUTURE(self-hosted-cloud): User-supplied self-hosted server URL (no hardcoded remote default)
  const cloudUrl = cloudStatus?.cloud_url || "";
  const [email, setEmail] = useState("");
  const [displayName, setDisplayName] = useState("");
  const [password, setPassword] = useState("");

  const [pairCode, setPairCode] = useState("");
  const [approveUrl, setApproveUrl] = useState("");
  const [selectedSpaceId, setSelectedSpaceId] = useState("");
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    apiFetch<HubCloudStatus>("/api/cloud/status?refresh=true")
      .then((res) => {
        onStatusChange(res);
        const spaces = res.remote?.spaces || [];
        if (!selectedSpaceId && spaces.length > 0) {
          setSelectedSpaceId(spaces[0].id);
        }
      })
      .catch(() => {});
  }, [onStatusChange, selectedSpaceId]);

  async function handleLoginSubmit(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    await onActivity(
      authMode === "register" ? t("cloud.actRegistering") : t("cloud.actLoggingIn"),
      async () => {
        const res = await apiFetch<HubCloudStatus>("/api/cloud/auth/login", {
          method: "POST",
          body: JSON.stringify({
            cloud_url: cloudUrl.trim(),
            email: email.trim(),
            password,
            register_account: authMode === "register",
            display_name: displayName.trim(),
          }),
        });
        onStatusChange(res);
        setPassword("");
        return t("cloud.actConnected", { email: res.account_email });
      },
    );
    setBusy(false);
  }

  async function handleStartDeviceCode() {
    setBusy(true);
    await onActivity(t("cloud.actPairStart"), async () => {
      const res = await apiFetch<{ code: string; approve_url: string }>("/api/cloud/auth/device/start", {
        method: "POST",
        body: JSON.stringify({ cloud_url: cloudUrl.trim() }),
      });
      setPairCode(res.code);
      setApproveUrl(res.approve_url);
      return t("cloud.actPairReady", { code: res.code });
    });
    setBusy(false);
  }

  async function handlePollDeviceCode() {
    if (!pairCode) return;
    setBusy(true);
    await onActivity(t("cloud.actPairPoll"), async () => {
      const res = await apiFetch<{ status: string; cloud?: HubCloudStatus }>("/api/cloud/auth/device/poll", {
        method: "POST",
        body: JSON.stringify({ cloud_url: cloudUrl.trim(), code: pairCode }),
      });
      if (res.status === "approved" && res.cloud) {
        onStatusChange(res.cloud);
        setPairCode("");
        setApproveUrl("");
        return t("cloud.actPairOk");
      }
      throw new Error(t("cloud.actPairPending"));
    });
    setBusy(false);
  }

  async function handleContinueLocal() {
    setBusy(true);
    await onActivity(t("cloud.actSwitchLocal"), async () => {
      const res = await apiFetch<HubCloudStatus>("/api/cloud/mode/local", {
        method: "POST",
        body: JSON.stringify({ disconnect: false }),
      });
      onStatusChange(res);
      return t("cloud.actLocalOk");
    });
    setBusy(false);
  }

  async function handleSyncNow() {
    setBusy(true);
    await onActivity(t("cloud.actSyncing"), async () => {
      const res = await apiFetch<{
        pushed: { accepted_memories: number; quota_paused_memories: number };
        pulled: { imported_memories: number };
      }>("/api/cloud/sync", {
        method: "POST",
        body: JSON.stringify({ space_id: selectedSpaceId || null }),
      });
      const fresh = await apiFetch<HubCloudStatus>("/api/cloud/status?refresh=true");
      onStatusChange(fresh);
      await onRefreshCore();
      if (res.pushed.quota_paused_memories > 0) {
        return t("cloud.actSyncOkPaused", {
          pushed: res.pushed.accepted_memories,
          pulled: res.pulled.imported_memories,
          paused: res.pushed.quota_paused_memories,
        });
      }
      return t("cloud.actSyncOk", {
        pushed: res.pushed.accepted_memories,
        pulled: res.pulled.imported_memories,
      });
    });
    setBusy(false);
  }

  async function handleRestoreRoaming() {
    setBusy(true);
    await onActivity(t("cloud.actRestoring"), async () => {
      const res = await apiFetch<{ restored_profile: string; installed_packages_count: number }>(
        "/api/cloud/restore",
        { method: "POST" },
      );
      await onRefreshCore();
      return t("cloud.actRestored", {
        profile: res.restored_profile,
        count: res.installed_packages_count,
      });
    });
    setBusy(false);
  }

  async function handleLogout() {
    setBusy(true);
    await onActivity(t("cloud.actLoggingOut"), async () => {
      const res = await apiFetch<HubCloudStatus>("/api/cloud/logout", { method: "POST" });
      onStatusChange(res);
      return t("cloud.actLoggedOut");
    });
    setBusy(false);
  }

  const localCounts = cloudStatus?.local_counts || {
    total_local_memories: 0,
    total_local_links: 0,
    synced_memories: 0,
    pending_memories: 0,
    quota_paused_memories: 0,
  };
  const remote = cloudStatus?.remote;
  const planName = remote?.entitlements?.plan?.name || "Free";
  const ent = remote?.entitlements?.entitlements || {};
  const usage = remote?.entitlements?.usage;
  const spaces = remote?.spaces || [];

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-start justify-between gap-4 border-b border-hairline pb-5">
        <div>
          <div className="flex items-center gap-2.5">
            <h1 className="text-2xl font-medium tracking-tight text-fg">{t("cloud.title")}</h1>
            <span
              className={`inline-flex items-center gap-1.5 rounded border px-2 py-0.5 text-xs ${
                cloudStatus?.connected
                  ? "border-ok/30 bg-ok/10 text-ok-fg"
                  : "border-strong bg-elevated text-fg-soft"
              }`}
            >
              <span className={`h-1.5 w-1.5 rounded-full ${cloudStatus?.connected ? "bg-ok" : "bg-signal"}`} />
              {cloudStatus?.connected ? t("cloud.badgeCloud", { plan: planName }) : t("cloud.badgeLocal")}
            </span>
          </div>
          <p className="mt-1 text-sm text-fg-2">{t("cloud.subtitle")}</p>
        </div>

        {cloudStatus?.connected && (
          <div className="flex flex-wrap items-center gap-2">
            <button
              type="button"
              disabled={busy}
              onClick={handleSyncNow}
              className="inline-flex items-center gap-2 rounded-lg bg-fg px-3.5 py-2 text-xs font-medium text-recess transition-colors hover:bg-white disabled:opacity-50"
            >
              <RefreshCw className="h-3.5 w-3.5" strokeWidth={1.5} />
              {t("cloud.syncNow")}
            </button>
            <button
              type="button"
              disabled={busy}
              onClick={handleRestoreRoaming}
              className="inline-flex items-center gap-2 rounded-lg border border-strong bg-surface px-3.5 py-2 text-xs font-medium text-fg transition-colors hover:bg-elevated disabled:opacity-50"
            >
              <DownloadCloud className="h-3.5 w-3.5" strokeWidth={1.5} />
              {t("cloud.restoreRoaming")}
            </button>
            <button
              type="button"
              disabled={busy}
              onClick={handleLogout}
              className="inline-flex items-center gap-2 rounded-lg border border-hairline bg-surface px-3 py-2 text-xs text-fg-2 transition-colors hover:border-danger hover:text-danger-fg disabled:opacity-50"
            >
              <LogOut className="h-3.5 w-3.5" strokeWidth={1.5} />
              {t("cloud.backToLocal")}
            </button>
          </div>
        )}
      </div>

      {/* Local vs Cloud Telemetry Strip */}
      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
        <div className="rounded-xl border border-hairline bg-surface p-4">
          <span className="text-xs text-fg-muted">{t("cloud.kpiLocal")}</span>
          <p className="mt-1 font-mono text-xl font-medium tabular-nums text-fg">
            {formatNumber(localCounts.total_local_memories)}
          </p>
          <span className="text-[11px] text-ok-fg">{t("cloud.kpiLocalSub")}</span>
        </div>
        <div className="rounded-xl border border-hairline bg-surface p-4">
          <span className="text-xs text-fg-muted">{t("cloud.kpiSynced")}</span>
          <p className="mt-1 font-mono text-xl font-medium tabular-nums text-fg">
            {formatNumber(localCounts.synced_memories)}
          </p>
          <span className="text-[11px] text-fg-muted">
            {t("cloud.kpiPending", { count: localCounts.pending_memories })}
          </span>
        </div>
        <div className="rounded-xl border border-hairline bg-surface p-4">
          <span className="text-xs text-fg-muted">{t("cloud.kpiQuota")}</span>
          <p className="mt-1 font-mono text-xl font-medium tabular-nums text-fg">
            {usage ? `${formatNumber(usage.memories_used)} / ${formatLimit(ent.max_memories)}` : "Local"}
          </p>
          <span className="text-[11px] text-fg-muted">
            {usage
              ? t("cloud.kpiQuotaLinks", {
                  used: formatNumber(usage.links_used),
                  max: formatLimit(ent.max_links),
                })
              : t("cloud.kpiQuotaLocalLinks", { count: localCounts.total_local_links })}
          </span>
        </div>
        <div className="rounded-xl border border-hairline bg-surface p-4">
          <span className="text-xs text-fg-muted">{t("cloud.kpiPaused")}</span>
          <p className="mt-1 font-mono text-xl font-medium tabular-nums text-fg">
            {formatNumber(localCounts.quota_paused_memories)}
          </p>
          <span className="text-[11px] text-fg-muted">{t("cloud.kpiPausedSub")}</span>
        </div>
      </div>

      {!cloudStatus?.connected ? (
        <div className="grid gap-6 lg:grid-cols-12">
          {/* Direct Login / Register Card */}
          <form
            onSubmit={handleLoginSubmit}
            className="space-y-4 rounded-xl border border-hairline bg-surface p-6 lg:col-span-7"
          >
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div className="flex items-center gap-2">
                <Cloud className="h-4 w-4 text-signal" strokeWidth={1.5} />
                <h2 className="text-sm font-medium text-fg">{t("cloud.loginCardTitle")}</h2>
              </div>
              <div className="flex rounded-lg border border-hairline bg-recess p-0.5 text-xs">
                <button
                  type="button"
                  onClick={() => setAuthMode("login")}
                  className={`rounded-md px-3 py-1 transition-colors ${
                    authMode === "login" ? "bg-elevated text-fg" : "text-fg-muted hover:text-fg"
                  }`}
                >
                  {t("cloud.tabLogin")}
                </button>
                <button
                  type="button"
                  onClick={() => setAuthMode("register")}
                  className={`rounded-md px-3 py-1 transition-colors ${
                    authMode === "register" ? "bg-elevated text-fg" : "text-fg-muted hover:text-fg"
                  }`}
                >
                  {t("cloud.tabRegister")}
                </button>
              </div>
            </div>

            {authMode === "register" && (
              <div>
                <label htmlFor="hub-cloud-name" className="block text-xs text-fg-2">
                  {t("cloud.fieldName")}
                </label>
                <input
                  id="hub-cloud-name"
                  type="text"
                  required
                  minLength={2}
                  value={displayName}
                  onChange={(e) => setDisplayName(e.target.value)}
                  placeholder={t("onboard.displayNamePlaceholder")}
                  className="mt-1.5 w-full rounded-lg border border-hairline bg-recess px-3 py-2 text-xs text-fg focus:border-signal focus:outline-none"
                />
              </div>
            )}

            <div className="grid gap-3 sm:grid-cols-2">
              <div>
                <label htmlFor="hub-cloud-email" className="block text-xs text-fg-2">
                  {t("cloud.fieldEmail")}
                </label>
                <input
                  id="hub-cloud-email"
                  type="email"
                  required
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  placeholder={t("onboard.emailPlaceholder")}
                  className="mt-1.5 w-full rounded-lg border border-hairline bg-recess px-3 py-2 text-xs text-fg focus:border-signal focus:outline-none"
                />
              </div>
              <div>
                <label htmlFor="hub-cloud-pass" className="block text-xs text-fg-2">
                  {t("cloud.fieldPassword")}
                </label>
                <input
                  id="hub-cloud-pass"
                  type="password"
                  required
                  minLength={8}
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  placeholder={t("onboard.passwordPlaceholder")}
                  className="mt-1.5 w-full rounded-lg border border-hairline bg-recess px-3 py-2 text-xs text-fg focus:border-signal focus:outline-none"
                />
              </div>
            </div>

            <button
              type="submit"
              disabled={busy}
              className="rounded-lg bg-fg px-4 py-2 text-xs font-medium text-recess transition-colors hover:bg-white disabled:opacity-50"
            >
              {authMode === "login" ? t("cloud.submitLogin") : t("cloud.submitRegister")}
            </button>
          </form>

          {/* 8-Char Browser Pairing + Continue Local Card */}
          <div className="space-y-4 lg:col-span-5">
            <div className="rounded-xl border border-hairline bg-surface p-5">
              <div className="flex items-center gap-2">
                <KeyRound className="h-4 w-4 text-signal" strokeWidth={1.5} />
                <h2 className="text-sm font-medium text-fg">{t("cloud.pairCardTitle")}</h2>
              </div>
              <p className="mt-1.5 text-xs text-fg-2">{t("cloud.pairCardDesc")}</p>

              {!pairCode ? (
                <button
                  type="button"
                  disabled={busy}
                  onClick={handleStartDeviceCode}
                  className="mt-4 w-full rounded-lg border border-strong bg-elevated px-3 py-2 text-xs font-medium text-fg transition-colors hover:border-signal disabled:opacity-50"
                >
                  {t("cloud.pairGenerate")}
                </button>
              ) : (
                <div className="mt-4 space-y-3 rounded-lg border border-hairline bg-recess p-3.5">
                  <div className="flex items-center justify-between">
                    <span className="text-xs text-fg-muted">{t("cloud.pairCodeLabel")}</span>
                    <span className="font-mono text-base font-semibold tracking-wider text-signal">{pairCode}</span>
                  </div>
                  {approveUrl && (
                    <a
                      href={approveUrl}
                      target="_blank"
                      rel="noreferrer"
                      className="flex items-center justify-center gap-1.5 rounded-lg border border-hairline bg-surface px-3 py-2 text-xs text-fg transition-colors hover:border-strong"
                    >
                      <span>{t("cloud.pairOpenBrowser")}</span>
                      <ExternalLink className="h-3.5 w-3.5" strokeWidth={1.5} />
                    </a>
                  )}
                  <button
                    type="button"
                    disabled={busy}
                    onClick={handlePollDeviceCode}
                    className="w-full rounded-lg bg-fg px-3 py-2 text-xs font-medium text-recess transition-colors hover:bg-white"
                  >
                    {t("cloud.pairComplete")}
                  </button>
                </div>
              )}
            </div>

            <div className="rounded-xl border border-hairline bg-surface p-5">
              <div className="flex items-center justify-between">
                <div className="flex items-center gap-2">
                  <HardDrive className="h-4 w-4 text-ok-fg" strokeWidth={1.5} />
                  <h2 className="text-sm font-medium text-fg">{t("cloud.localCardTitle")}</h2>
                </div>
                {cloudStatus?.mode_choice === "local_only" && (
                  <span className="rounded border border-ok/30 bg-ok/10 px-2 py-0.5 font-mono text-[10px] text-ok-fg">
                    {t("cloud.localActiveBadge")}
                  </span>
                )}
              </div>
              <p className="mt-1.5 text-xs leading-relaxed text-fg-2">{t("cloud.localCardDesc")}</p>
              {cloudStatus?.mode_choice !== "local_only" && (
                <button
                  type="button"
                  disabled={busy}
                  onClick={handleContinueLocal}
                  className="mt-3 w-full rounded-lg border border-strong bg-elevated px-3 py-2 text-xs font-medium text-fg transition-colors hover:bg-recess"
                >
                  {t("cloud.localSetDefault")}
                </button>
              )}
            </div>
          </div>
        </div>
      ) : (
        <div className="grid gap-6 lg:grid-cols-12">
          <div className="space-y-4 rounded-xl border border-hairline bg-surface p-6 lg:col-span-7">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div>
                <h2 className="text-sm font-medium text-fg">
                  {t("cloud.connectedAs", {
                    name: remote?.user?.display_name || cloudStatus.account_email,
                  })}
                </h2>
                <p className="font-mono text-xs text-fg-muted">
                  {cloudStatus.account_email} • {cloudStatus.cloud_url}
                </p>
              </div>
              {remote?.entitlements?.override_note && (
                <span className="inline-flex items-center gap-1 rounded border border-signal/30 bg-signal/10 px-2 py-0.5 font-mono text-[11px] text-signal">
                  <ShieldCheck className="h-3.5 w-3.5" strokeWidth={1.5} />
                  {remote.entitlements.override_note}
                </span>
              )}
            </div>

            {remote && !remote.reachable && (
              <div className="rounded-lg border border-warn/40 bg-warn/10 px-3.5 py-2.5 text-xs text-warn-fg">
                {t("cloud.offlineNotice")}
              </div>
            )}

            {spaces.length > 0 && (
              <div>
                <label htmlFor="hub-sync-space" className="block text-xs text-fg-2">
                  {t("cloud.spaceSelectLabel")}
                </label>
                <select
                  id="hub-sync-space"
                  value={selectedSpaceId}
                  onChange={(e) => setSelectedSpaceId(e.target.value)}
                  className="mt-1.5 w-full rounded-lg border border-hairline bg-recess px-3 py-2 text-xs text-fg focus:border-signal focus:outline-none"
                >
                  {spaces.map((sp) => (
                    <option key={sp.id} value={sp.id}>
                      {sp.name} [{sp.kind}] — {t("cloud.spaceCount", { count: sp.memory_count })}
                    </option>
                  ))}
                </select>
              </div>
            )}

            <div className="flex flex-wrap gap-3 border-t border-hairline pt-4">
              <a
                href={`${cloudStatus.cloud_url}/account`}
                target="_blank"
                rel="noreferrer"
                className="inline-flex items-center gap-1.5 rounded-lg border border-strong bg-elevated px-3.5 py-2 text-xs font-medium text-fg transition-colors hover:border-signal"
              >
                <span>{t("cloud.openSubscriptions")}</span>
                <ExternalLink className="h-3.5 w-3.5" strokeWidth={1.5} />
              </a>
              <a
                href={`${cloudStatus.cloud_url}/engram`}
                target="_blank"
                rel="noreferrer"
                className="inline-flex items-center gap-1.5 rounded-lg border border-hairline bg-recess px-3.5 py-2 text-xs text-fg-soft transition-colors hover:border-strong hover:text-fg"
              >
                <span>{t("cloud.openBlueprint")}</span>
                <ExternalLink className="h-3.5 w-3.5" strokeWidth={1.5} />
              </a>
            </div>
          </div>

          <div className="space-y-3 rounded-xl border border-hairline bg-surface p-6 lg:col-span-5">
            <h2 className="text-sm font-medium text-fg">{t("cloud.roamingTitle")}</h2>
            <p className="text-xs text-fg-2">{t("cloud.roamingDesc")}</p>
            <div className="space-y-2 border-t border-hairline pt-3 text-xs">
              <div className="flex items-center justify-between">
                <span className="text-fg-muted">{t("cloud.roamingProfile")}</span>
                <span className="font-mono text-fg">{remote?.roaming?.active_profile || "all"}</span>
              </div>
              <div className="flex items-center justify-between">
                <span className="text-fg-muted">{t("cloud.roamingPkgCount")}</span>
                <span className="font-mono tabular-nums text-fg">
                  {remote?.roaming?.installed_packages.length ?? 0}
                </span>
              </div>
              <div className="flex items-center justify-between">
                <span className="text-fg-muted">{t("cloud.roamingRev")}</span>
                <span className="font-mono tabular-nums text-fg">#{remote?.roaming?.revision ?? 0}</span>
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
