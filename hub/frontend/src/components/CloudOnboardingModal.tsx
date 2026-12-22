import React, { useEffect, useState } from "react";
import { Cloud, HardDrive, Lock, Mail, UserPlus, X } from "lucide-react";
import { apiFetch } from "../api";
import { useI18n } from "../i18n/I18nContext";
import type { HubCloudStatus } from "../types";

interface Props {
  open: boolean;
  defaultCloudUrl: string;
  onResolved: (nextStatus: HubCloudStatus) => void;
  onOpenFullCloudTab: () => void;
  onClose: () => void;
}

export function CloudOnboardingModal({
  open,
  defaultCloudUrl,
  onResolved,
  onOpenFullCloudTab,
  onClose,
}: Props) {
  const { t } = useI18n();
  const [authTab, setAuthTab] = useState<"login" | "register">("login");
  // FUTURE(self-hosted-cloud): User-supplied self-hosted server URL (no hardcoded remote default)
  const cloudUrl = defaultCloudUrl || "";
  const [email, setEmail] = useState("");
  const [displayName, setDisplayName] = useState("");
  const [password, setPassword] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    if (!open) return;
    function onKey(e: KeyboardEvent) {
      if (e.key === "Escape") onClose();
    }
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [open, onClose]);

  if (!open) return null;

  async function handleContinueLocal() {
    setBusy(true);
    setError("");
    try {
      const st = await apiFetch<HubCloudStatus>("/api/cloud/mode/local", {
        method: "POST",
        body: JSON.stringify({ disconnect: false }),
      });
      onResolved(st);
    } catch (err) {
      setError(err instanceof Error ? err.message : t("onboard.localError"));
    } finally {
      setBusy(false);
    }
  }

  async function handleAuthSubmit(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError("");
    try {
      const st = await apiFetch<HubCloudStatus>("/api/cloud/auth/login", {
        method: "POST",
        body: JSON.stringify({
          cloud_url: cloudUrl.trim(),
          email: email.trim(),
          password,
          register_account: authTab === "register",
          display_name: displayName.trim(),
        }),
      });
      onResolved(st);
    } catch (err) {
      setError(err instanceof Error ? err.message : t("onboard.authError"));
    } finally {
      setBusy(false);
    }
  }

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-labelledby="hub-onboarding-title"
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/75 p-4"
    >
      <div className="w-full max-w-3xl rounded-2xl border border-strong bg-surface p-6">
        <div className="flex items-start justify-between gap-4 border-b border-hairline pb-4">
          <div>
            <p className="font-mono text-xs text-signal">{t("onboard.kicker")}</p>
            <h2 id="hub-onboarding-title" className="mt-1 text-lg font-medium tracking-tight text-fg">
              {t("onboard.title")}
            </h2>
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label={t("common.closeDialog")}
            className="rounded-lg border border-hairline bg-elevated p-1.5 text-fg-muted transition-colors hover:text-fg"
          >
            <X className="h-4 w-4" strokeWidth={1.5} />
          </button>
        </div>

        {error && (
          <div
            role="alert"
            className="mt-4 rounded-lg border border-danger/40 bg-danger/10 px-3.5 py-2.5 text-xs text-danger-fg"
          >
            {error}
          </div>
        )}

        <div className="mt-5 grid gap-5 md:grid-cols-12">
          {/* Option 1: Morbi Cloud Login */}
          <form
            onSubmit={handleAuthSubmit}
            className="space-y-3 rounded-xl border border-strong bg-elevated p-5 md:col-span-7"
          >
            <div className="flex items-center justify-between gap-2">
              <div className="flex items-center gap-2">
                <Cloud className="h-4 w-4 text-signal" strokeWidth={1.5} />
                <span className="text-sm font-medium text-fg">{t("onboard.cloudTitle")}</span>
              </div>
              <div className="flex rounded-md border border-hairline bg-recess p-0.5 text-[11px]">
                <button
                  type="button"
                  onClick={() => setAuthTab("login")}
                  className={`rounded px-2.5 py-1 transition-colors ${
                    authTab === "login" ? "bg-surface text-fg" : "text-fg-muted hover:text-fg"
                  }`}
                >
                  {t("onboard.tabLogin")}
                </button>
                <button
                  type="button"
                  onClick={() => setAuthTab("register")}
                  className={`rounded px-2.5 py-1 transition-colors ${
                    authTab === "register" ? "bg-surface text-fg" : "text-fg-muted hover:text-fg"
                  }`}
                >
                  {t("onboard.tabRegister")}
                </button>
              </div>
            </div>

            <p className="text-xs text-fg-2">{t("onboard.cloudDesc")}</p>

            {authTab === "register" && (
              <div>
                <label htmlFor="modal-display-name" className="block text-[11px] text-fg-muted">
                  {t("onboard.displayName")}
                </label>
                <div className="relative mt-1">
                  <UserPlus className="pointer-events-none absolute left-2.5 top-2.5 h-3.5 w-3.5 text-fg-muted" strokeWidth={1.5} />
                  <input
                    id="modal-display-name"
                    type="text"
                    required
                    minLength={2}
                    value={displayName}
                    onChange={(e) => setDisplayName(e.target.value)}
                    placeholder={t("onboard.displayNamePlaceholder")}
                    className="w-full rounded-lg border border-hairline bg-recess py-1.5 pl-8 pr-3 text-xs text-fg focus:border-signal focus:outline-none"
                  />
                </div>
              </div>
            )}

            <div>
              <label htmlFor="modal-email" className="block text-[11px] text-fg-muted">
                {t("onboard.email")}
              </label>
              <div className="relative mt-1">
                <Mail className="pointer-events-none absolute left-2.5 top-2.5 h-3.5 w-3.5 text-fg-muted" strokeWidth={1.5} />
                <input
                  id="modal-email"
                  type="email"
                  required
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  placeholder={t("onboard.emailPlaceholder")}
                  className="w-full rounded-lg border border-hairline bg-recess py-1.5 pl-8 pr-3 text-xs text-fg focus:border-signal focus:outline-none"
                />
              </div>
            </div>

            <div>
              <label htmlFor="modal-password" className="block text-[11px] text-fg-muted">
                {t("onboard.password")}
              </label>
              <div className="relative mt-1">
                <Lock className="pointer-events-none absolute left-2.5 top-2.5 h-3.5 w-3.5 text-fg-muted" strokeWidth={1.5} />
                <input
                  id="modal-password"
                  type="password"
                  required
                  minLength={8}
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  placeholder={t("onboard.passwordPlaceholder")}
                  className="w-full rounded-lg border border-hairline bg-recess py-1.5 pl-8 pr-3 text-xs text-fg focus:border-signal focus:outline-none"
                />
              </div>
            </div>

            <div className="flex flex-wrap items-center gap-2 pt-1">
              <button
                type="submit"
                disabled={busy}
                className="flex-1 rounded-lg bg-fg px-4 py-2 text-xs font-medium text-recess transition-colors hover:bg-white disabled:opacity-50"
              >
                {busy ? t("onboard.connecting") : authTab === "login" ? t("onboard.submitLogin") : t("onboard.submitRegister")}
              </button>
              <button
                type="button"
                onClick={() => {
                  onClose();
                  onOpenFullCloudTab();
                }}
                className="rounded-lg border border-hairline bg-surface px-3 py-2 text-xs text-fg-2 transition-colors hover:border-strong hover:text-fg"
              >
                {t("onboard.pairWithCode")}
              </button>
            </div>
          </form>

          {/* Option 2: Continue Locally */}
          <div className="flex flex-col justify-between rounded-xl border border-hairline bg-recess p-5 md:col-span-5">
            <div>
              <div className="flex items-center gap-2">
                <HardDrive className="h-4 w-4 text-ok-fg" strokeWidth={1.5} />
                <span className="text-sm font-medium text-fg">{t("onboard.localTitle")}</span>
              </div>
              <p className="mt-2 text-xs leading-relaxed text-fg-2">{t("onboard.localDesc")}</p>
              <ul className="mt-4 space-y-2 border-t border-hairline pt-3 text-xs text-fg-soft">
                <li>• {t("onboard.localBullet1")}</li>
                <li>• {t("onboard.localBullet2")}</li>
                <li>• {t("onboard.localBullet3")}</li>
                <li>• {t("onboard.localBullet4")}</li>
              </ul>
            </div>

            <button
              type="button"
              disabled={busy}
              onClick={handleContinueLocal}
              className="mt-5 w-full rounded-lg border border-strong bg-surface px-4 py-2.5 text-xs font-medium text-fg transition-colors hover:bg-elevated disabled:opacity-50"
            >
              {t("onboard.localBtn")}
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}
