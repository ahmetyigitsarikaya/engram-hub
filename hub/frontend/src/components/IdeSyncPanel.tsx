import { useCallback, useEffect, useState } from "react";
import { CheckCircle2, FolderOutput, Layers, PlugZap, RefreshCw, Unlink } from "lucide-react";
import { apiFetch } from "../api";
import { useI18n } from "../i18n/I18nContext";

interface IdeTargetStatus {
  id: string;
  name: string;
  category: string;
  mcp_format: string;
  detected: boolean;
  synced: boolean;
  rules_configured: boolean;
  mcp_configured: boolean;
  skills_synced: number;
  paths: {
    rules_file: string;
    skills_dir: string;
    mcp_config: string;
  };
}

interface IdeSyncPanelProps {
  onActivity: (title: string, fn: () => Promise<string | void>) => Promise<void>;
}

const EXPORT_TARGETS = [
  { id: "claude", label: "Claude Code (CLAUDE.md + .claude/skills + .mcp.json)" },
  { id: "cursor", label: "Cursor (.cursor/rules/*.mdc + .cursor/mcp.json)" },
  { id: "codex", label: "OpenAI Codex (AGENTS.md + .codex/skills + config.toml)" },
  { id: "opencode", label: "OpenCode (AGENTS.md + .opencode/skills + opencode.json)" },
  { id: "windsurf", label: "Windsurf (.windsurfrules + .windsurf/rules)" },
  { id: "vscode", label: "VS Code / Copilot (.github/copilot-instructions.md + .vscode/mcp.json)" },
  { id: "agents", label: "Generic AGENTS.md" },
];

export function IdeSyncPanel({ onActivity }: IdeSyncPanelProps) {
  const { t } = useI18n();
  const [targets, setTargets] = useState<IdeTargetStatus[]>([]);
  const [profiles, setProfiles] = useState<string[]>(["all"]);
  const [selectedProfile, setSelectedProfile] = useState("all");
  const [exportIde, setExportIde] = useState("claude");
  const [exportPath, setExportPath] = useState("");
  const [busyId, setBusyId] = useState<string | null>(null);

  const loadTargets = useCallback(async () => {
    try {
      const [res, profRes] = await Promise.all([
        apiFetch<{ targets: IdeTargetStatus[] }>("/api/ide/targets"),
        apiFetch<{ active_profile?: string; profiles?: Record<string, unknown> }>("/api/profiles").catch(
          () => null,
        ),
      ]);
      setTargets(res.targets || []);
      if (profRes?.profiles) {
        const names = Object.keys(profRes.profiles).sort();
        if (names.length > 0) setProfiles(names);
        if (profRes.active_profile) setSelectedProfile(profRes.active_profile);
      }
    } catch {
      // Ignore transient load error
    }
  }, []);

  useEffect(() => {
    loadTargets();
  }, [loadTargets]);

  async function handleSyncOne(target: IdeTargetStatus) {
    setBusyId(target.id);
    await onActivity(t("ide.actSyncing", { name: target.name }), async () => {
      const res = await apiFetch<{ synced: Array<{ skills_synced?: number }> }>("/api/ide/sync", {
        method: "POST",
        body: JSON.stringify({ targets: [target.id], profile: selectedProfile }),
      });
      await loadTargets();
      const cnt = res.synced?.[0]?.skills_synced ?? 0;
      return t("ide.actSynced", { name: target.name, skills: cnt });
    });
    setBusyId(null);
  }

  async function handleSyncAll() {
    setBusyId("__all__");
    await onActivity(t("ide.actSyncAll"), async () => {
      const res = await apiFetch<{ count: number }>("/api/ide/sync", {
        method: "POST",
        body: JSON.stringify({ targets: ["all"], profile: selectedProfile }),
      });
      await loadTargets();
      return t("ide.actSyncAllOk", { count: res.count });
    });
    setBusyId(null);
  }

  async function handleUnsync(target: IdeTargetStatus) {
    setBusyId(target.id);
    await onActivity(t("ide.actUnsyncing", { name: target.name }), async () => {
      await apiFetch("/api/ide/unsync", {
        method: "POST",
        body: JSON.stringify({ target: target.id }),
      });
      await loadTargets();
      return t("ide.actUnsynced", { name: target.name });
    });
    setBusyId(null);
  }

  async function handleWorkspaceExport(e: React.FormEvent) {
    e.preventDefault();
    if (!exportPath.trim()) return;
    await onActivity(t("ide.actExporting", { ide: exportIde }), async () => {
      const res = await apiFetch<{ files_written: number }>("/api/ide/export", {
        method: "POST",
        body: JSON.stringify({
          target_path: exportPath.trim(),
          ide: exportIde,
          profile: selectedProfile,
        }),
      });
      return t("ide.actExported", { ide: exportIde, files: res.files_written });
    });
  }

  return (
    <section className="rounded-xl border border-hairline bg-surface p-5 space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-soft pb-4">
        <div className="flex items-center gap-2.5">
          <Layers className="h-4 w-4 text-signal" strokeWidth={1.5} />
          <div>
            <h2 className="text-sm font-medium text-fg">{t("ide.title")}</h2>
            <p className="text-xs text-fg-2">{t("ide.subtitle")}</p>
          </div>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <label htmlFor="ide-profile-select" className="sr-only">
            {t("ide.profileLabel")}
          </label>
          <select
            id="ide-profile-select"
            value={selectedProfile}
            onChange={(e) => setSelectedProfile(e.target.value)}
            className="rounded-lg border border-hairline bg-sidebar px-2.5 py-2 font-mono text-xs text-fg"
          >
            {profiles.map((p) => (
              <option key={p} value={p}>
                {t("common.profileOption", { name: p })}
              </option>
            ))}
          </select>
          <button
            type="button"
            disabled={busyId !== null}
            onClick={handleSyncAll}
            className="inline-flex items-center gap-2 rounded-lg bg-fg px-3.5 py-2 text-xs font-medium text-recess hover:bg-white disabled:opacity-50 transition-colors duration-150"
          >
            <PlugZap className="h-3.5 w-3.5" strokeWidth={1.5} />
            <span>{t("ide.syncAllBtn")}</span>
          </button>
        </div>
      </div>

      <div className="grid grid-cols-1 gap-3 md:grid-cols-2 xl:grid-cols-3">
        {targets.map((item) => (
          <div
            key={item.id}
            className="flex flex-col justify-between gap-3 rounded-lg border border-soft bg-sidebar p-4"
          >
            <div className="space-y-2">
              <div className="flex items-center justify-between gap-2">
                <span className="text-xs font-semibold text-fg">{item.name}</span>
                <div className="flex items-center gap-1.5">
                  {item.synced && (
                    <span className="inline-flex items-center gap-1 rounded border border-ok/30 bg-ok/10 px-1.5 py-0.5 font-mono text-[10px] text-ok-fg">
                      <CheckCircle2 className="h-3 w-3" strokeWidth={1.5} />
                      {t("ide.synced")}
                    </span>
                  )}
                  <span
                    className={`rounded border px-1.5 py-0.5 font-mono text-[10px] ${
                      item.detected
                        ? "border-signal/30 bg-signal/10 text-signal"
                        : "border-hairline bg-elevated text-fg-muted"
                    }`}
                  >
                    {item.detected ? t("ide.detected") : t("ide.notDetected")}
                  </span>
                </div>
              </div>

              <div className="flex flex-wrap items-center gap-2 font-mono text-[10px] text-fg-muted">
                <span>{item.mcp_format}</span>
                {item.mcp_configured && <span className="text-ok-fg">· {t("ide.mcpOk")}</span>}
                {item.rules_configured && <span className="text-ok-fg">· {t("ide.rulesOk")}</span>}
                {item.skills_synced > 0 && (
                  <span className="text-fg-soft">· {t("ide.skillsCount", { count: item.skills_synced })}</span>
                )}
              </div>
            </div>

            <div className="flex items-center gap-2 pt-1">
              <button
                type="button"
                disabled={busyId !== null}
                onClick={() => handleSyncOne(item)}
                className="inline-flex flex-1 items-center justify-center gap-1.5 rounded-md border border-strong bg-surface px-2.5 py-1.5 text-xs font-medium text-fg hover:bg-elevated disabled:opacity-50 transition-colors duration-150"
              >
                <RefreshCw
                  className={`h-3 w-3 ${busyId === item.id ? "animate-spin" : ""}`}
                  strokeWidth={1.5}
                />
                <span>{t("ide.syncBtn")}</span>
              </button>
              {item.synced && item.id !== "antigravity" && (
                <button
                  type="button"
                  disabled={busyId !== null}
                  onClick={() => handleUnsync(item)}
                  aria-label={`${item.name} ${t("ide.unsyncBtn")}`}
                  className="inline-flex items-center gap-1 rounded-md border border-hairline bg-surface px-2.5 py-1.5 text-xs text-fg-muted hover:border-strong hover:text-fg disabled:opacity-50 transition-colors duration-150"
                >
                  <Unlink className="h-3 w-3" strokeWidth={1.5} />
                  <span>{t("ide.unsyncBtn")}</span>
                </button>
              )}
            </div>
          </div>
        ))}
      </div>

      <form
        onSubmit={handleWorkspaceExport}
        className="space-y-3 rounded-lg border border-soft bg-sidebar p-4"
      >
        <div className="flex items-center gap-2">
          <FolderOutput className="h-4 w-4 text-fg-2" strokeWidth={1.5} />
          <div>
            <h3 className="text-xs font-medium text-fg">{t("ide.exportTitle")}</h3>
            <p className="text-[11px] text-fg-2">{t("ide.exportDesc")}</p>
          </div>
        </div>

        <div className="grid grid-cols-1 gap-3 md:grid-cols-12">
          <div className="md:col-span-5">
            <label htmlFor="ide-export-select" className="mb-1 block text-[11px] text-fg-2">
              {t("ide.exportTargetLabel")}
            </label>
            <select
              id="ide-export-select"
              value={exportIde}
              onChange={(e) => setExportIde(e.target.value)}
              className="w-full rounded-lg border border-hairline bg-surface px-3 py-2 text-xs text-fg"
            >
              {EXPORT_TARGETS.map((opt) => (
                <option key={opt.id} value={opt.id}>
                  {opt.label}
                </option>
              ))}
            </select>
          </div>
          <div className="md:col-span-5">
            <label htmlFor="ide-export-path" className="mb-1 block text-[11px] text-fg-2">
              {t("ide.exportPathLabel")}
            </label>
            <input
              id="ide-export-path"
              type="text"
              required
              value={exportPath}
              onChange={(e) => setExportPath(e.target.value)}
              placeholder={t("ide.exportPathPlaceholder")}
              className="w-full rounded-lg border border-hairline bg-surface px-3 py-2 font-mono text-xs text-fg"
            />
          </div>
          <div className="flex items-end md:col-span-2">
            <button
              type="submit"
              className="w-full rounded-lg bg-fg px-3 py-2 text-xs font-medium text-recess hover:bg-white transition-colors duration-150"
            >
              {t("ide.exportBtn")}
            </button>
          </div>
        </div>
      </form>
    </section>
  );
}
