import { useEffect, useState } from "react";
import { BookOpen, Plus, Save, Workflow, X } from "lucide-react";
import { apiFetch } from "../api";
import { useI18n } from "../i18n/I18nContext";
import type { SkillSummary, WorkflowItem } from "../types";

interface Props {
  skills: SkillSummary[];
  workflows: WorkflowItem[];
  initialSkillId?: string;
  onRefresh: () => void;
  onActivity: (title: string, fn: () => Promise<string | void>) => Promise<void>;
}

export function SkillsView({ skills, workflows, initialSkillId, onRefresh, onActivity }: Props) {
  const { t } = useI18n();
  const [tab, setTab] = useState<"skills" | "workflows">("skills");
  const [selectedId, setSelectedId] = useState<string>("");
  const [editorText, setEditorText] = useState("");
  const [dirty, setDirty] = useState(false);
  const [loadingDoc, setLoadingDoc] = useState(false);

  // New Skill Wizard
  const [wizardOpen, setWizardOpen] = useState(false);
  const [newName, setNewName] = useState("");
  const [newDesc, setNewDesc] = useState("");
  const [newTriggers, setNewTriggers] = useState("");
  const [newPriority, setNewPriority] = useState<"critical" | "high" | "medium" | "low">("medium");
  const [newRules, setNewRules] = useState("");
  const [newAnti, setNewAnti] = useState("");

  useEffect(() => {
    if (initialSkillId && skills.some((s) => s.id === initialSkillId)) {
      setTab("skills");
      selectSkill(initialSkillId);
    } else if (!selectedId && skills.length > 0 && tab === "skills") {
      selectSkill(skills[0].id);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [initialSkillId, skills.length]);

  async function selectSkill(id: string) {
    setSelectedId(id);
    setLoadingDoc(true);
    setDirty(false);
    try {
      const res = await apiFetch<{ content: string }>(`/api/skills/${encodeURIComponent(id)}`);
      setEditorText(res.content);
    } finally {
      setLoadingDoc(false);
    }
  }

  async function handleSave() {
    if (!selectedId) return;
    await onActivity(t("skills.actSaving", { id: selectedId }), async () => {
      await apiFetch(`/api/skills/${encodeURIComponent(selectedId)}`, {
        method: "PUT",
        body: JSON.stringify({ content: editorText }),
      });
      setDirty(false);
      onRefresh();
      return t("skills.actSaved");
    });
  }

  async function handleToggle(sk: SkillSummary) {
    const next = !sk.enabled;
    await onActivity(t("skills.actToggling", { id: sk.id, state: next ? t("skills.stateActive") : t("skills.statePassive") }), async () => {
      await apiFetch(`/api/skills/${encodeURIComponent(sk.id)}/toggle`, {
        method: "POST",
        body: JSON.stringify({ enabled: next }),
      });
      onRefresh();
      return next ? t("skills.actEnabled") : t("skills.actDisabled");
    });
  }

  async function handleCreateSkill() {
    if (!newName.trim() || !newDesc.trim()) return;
    await onActivity(t("skills.actCreating", { name: newName }), async () => {
      const res = await apiFetch<{ skill_id: string }>("/api/skills/create", {
        method: "POST",
        body: JSON.stringify({
          name: newName,
          description: newDesc,
          triggers: newTriggers.split(",").map((s) => s.trim()).filter(Boolean),
          tools: ["memory:search_memory"],
          priority: newPriority,
          rules_markdown: newRules,
          anti_patterns: newAnti,
        }),
      });
      setWizardOpen(false);
      setNewName("");
      setNewDesc("");
      setNewTriggers("");
      setNewRules("");
      setNewAnti("");
      onRefresh();
      await selectSkill(res.skill_id);
      return t("skills.actCreated", { id: res.skill_id });
    });
  }

  const activeWorkflow = workflows.find((w) => w.id === selectedId) ?? workflows[0];

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-start justify-between gap-4 border-b border-hairline pb-5">
        <div>
          <h1 className="text-2xl font-medium tracking-tight text-fg">{t("skills.title")}</h1>
          <p className="mt-1 text-sm text-fg-2">
            {t("skills.subtitle")}
          </p>
        </div>

        <div className="flex items-center gap-2">
          <div className="flex rounded-lg border border-hairline bg-surface p-1">
            <button
              type="button"
              onClick={() => {
                setTab("skills");
                if (skills[0]) selectSkill(skills[0].id);
              }}
              className={`inline-flex items-center gap-1.5 rounded-md px-3 py-1 text-xs ${
                tab === "skills" ? "bg-elevated text-fg" : "text-fg-2"
              }`}
            >
              <BookOpen className="h-3.5 w-3.5" strokeWidth={1.5} />
              {t("skills.tabSkills", { count: skills.length })}
            </button>
            <button
              type="button"
              onClick={() => {
                setTab("workflows");
                if (workflows[0]) setSelectedId(workflows[0].id);
              }}
              className={`inline-flex items-center gap-1.5 rounded-md px-3 py-1 text-xs ${
                tab === "workflows" ? "bg-elevated text-fg" : "text-fg-2"
              }`}
            >
              <Workflow className="h-3.5 w-3.5" strokeWidth={1.5} />
              {t("skills.tabWorkflows", { count: workflows.length })}
            </button>
          </div>

          <button
            type="button"
            onClick={() => setWizardOpen(true)}
            className="inline-flex items-center gap-1.5 rounded-lg bg-fg px-3.5 py-2 text-xs font-medium text-recess hover:bg-white transition-colors duration-150"
          >
            <Plus className="h-3.5 w-3.5" strokeWidth={1.5} />
            {t("skills.newSkill")}
          </button>
        </div>
      </div>

      {tab === "skills" ? (
        <div className="grid grid-cols-1 gap-4 lg:grid-cols-12">
          {/* Skill list */}
          <div className="rounded-xl border border-hairline bg-surface overflow-hidden lg:col-span-4 max-h-[70vh] overflow-y-auto divide-y divide-soft">
            {skills.map((sk) => (
              <div
                key={sk.id}
                className={`flex items-center justify-between gap-2 px-3.5 py-3 transition-colors duration-100 ${
                  selectedId === sk.id ? "bg-elevated" : "hover:bg-white/[0.03]"
                }`}
              >
                <button
                  type="button"
                  onClick={() => selectSkill(sk.id)}
                  className="min-w-0 flex-1 text-left"
                >
                  <div className="flex items-center gap-2">
                    <span className="truncate font-mono text-xs font-medium text-fg">{sk.id}</span>
                    {typeof sk.approx_tokens === "number" && (
                      <span
                        className={`rounded border px-1.5 py-0.5 font-mono text-[10px] tabular-nums ${
                          sk.health_status === "warn"
                            ? "border-warn/30 bg-warn/10 text-warn-fg"
                            : "border-hairline bg-sidebar text-fg-2"
                        }`}
                      >
                        ~{sk.approx_tokens}t
                      </span>
                    )}
                    {sk.origin === "custom" && (
                      <span className="rounded border border-signal/30 bg-signal/10 px-1.5 py-0.5 font-mono text-[10px] text-signal">
                        custom
                      </span>
                    )}
                  </div>
                  <p className="mt-0.5 truncate text-[11px] text-fg-muted">{sk.description}</p>
                </button>

                <button
                  type="button"
                  role="switch"
                  aria-checked={sk.enabled}
                  aria-label={t("skills.toggleAria", { id: sk.id })}
                  onClick={() => handleToggle(sk)}
                  className={`relative inline-flex h-5 w-9 shrink-0 items-center rounded-full border transition-colors duration-150 ${
                    sk.enabled
                      ? "border-ok/40 bg-ok/25"
                      : "border-strong bg-sidebar"
                  }`}
                >
                  <span
                    className={`inline-block h-3.5 w-3.5 rounded-full transition-transform duration-150 ${
                      sk.enabled ? "translate-x-4 bg-ok-fg" : "translate-x-0.5 bg-fg-muted"
                    }`}
                  />
                </button>
              </div>
            ))}
          </div>

          {/* Split Editor */}
          <div className="flex flex-col rounded-xl border border-hairline bg-surface overflow-hidden lg:col-span-8">
            <div className="flex items-center justify-between border-b border-hairline px-4 py-3">
              <div className="flex items-center gap-2 font-mono text-xs">
                <span className="text-fg">skills/{selectedId || "..."}/SKILL.md</span>
                {dirty && <span className="text-warn">{t("skills.unsaved")}</span>}
              </div>
              <button
                type="button"
                disabled={!dirty || loadingDoc}
                onClick={handleSave}
                className="inline-flex items-center gap-1.5 rounded-lg bg-fg px-3 py-1.5 text-xs font-medium text-recess hover:bg-white disabled:opacity-40 transition-colors duration-150"
              >
                <Save className="h-3.5 w-3.5" strokeWidth={1.5} />
                {t("skills.saveSync")}
              </button>
            </div>
            <textarea
              aria-label={t("skills.editorAria")}
              value={loadingDoc ? t("common.loading") : editorText}
              onChange={(e) => {
                setEditorText(e.target.value);
                setDirty(true);
              }}
              spellCheck={false}
              className="min-h-[58vh] w-full flex-1 resize-none bg-sidebar p-4 font-mono text-xs leading-relaxed text-fg-soft focus:outline-none"
            />
          </div>
        </div>
      ) : (
        <div className="grid grid-cols-1 gap-4 lg:grid-cols-12">
          <div className="rounded-xl border border-hairline bg-surface divide-y divide-soft lg:col-span-4">
            {workflows.map((wf) => (
              <button
                key={wf.id}
                type="button"
                onClick={() => setSelectedId(wf.id)}
                className={`block w-full px-4 py-3 text-left transition-colors duration-100 ${
                  activeWorkflow?.id === wf.id ? "bg-elevated" : "hover:bg-white/[0.03]"
                }`}
              >
                <div className="font-mono text-xs font-medium text-signal">{wf.name}</div>
                <p className="mt-1 text-xs text-fg-2">{wf.description}</p>
              </button>
            ))}
          </div>
          <div className="rounded-xl border border-hairline bg-sidebar p-5 lg:col-span-8">
            <pre className="overflow-auto font-mono text-xs leading-relaxed text-fg-soft whitespace-pre-wrap">
              {activeWorkflow?.content || t("skills.selectWorkflow")}
            </pre>
          </div>
        </div>
      )}

      {/* New Skill Wizard Modal */}
      {wizardOpen && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center bg-black/75 p-4"
          role="dialog"
          aria-modal="true"
          aria-label={t("skills.newSkill")}
        >
          <div className="w-full max-w-xl rounded-xl border border-strong bg-sidebar overflow-hidden">
            <div className="flex items-center justify-between border-b border-hairline px-5 py-4">
              <h2 className="text-sm font-medium text-fg">{t("skills.wizardTitle")}</h2>
              <button
                type="button"
                onClick={() => setWizardOpen(false)}
                aria-label={t("common.closeDialog")}
                className="rounded p-1 text-fg-muted hover:text-fg"
              >
                <X className="h-4 w-4" strokeWidth={1.5} />
              </button>
            </div>
            <div className="p-5 space-y-3.5 max-h-[75vh] overflow-y-auto">
              <div className="grid grid-cols-3 gap-3">
                <div className="col-span-2">
                  <label htmlFor="skills-skill-ad-kebab-case" className="block text-xs text-fg-2 mb-1">{t("skills.nameLabel")}</label>
                  <input id="skills-skill-ad-kebab-case"
                    value={newName}
                    onChange={(e) => setNewName(e.target.value)}
                    placeholder={t("skills.namePlaceholder")}
                    className="w-full rounded-lg border border-hairline bg-surface px-3 py-2 text-xs text-fg"
                  />
                </div>
                <div>
                  <label htmlFor="skills-oncelik" className="block text-xs text-fg-2 mb-1">{t("skills.priorityLabel")}</label>
                  <select id="skills-oncelik"
                    value={newPriority}
                    onChange={(e) => setNewPriority(e.target.value as "critical" | "high" | "medium" | "low")}
                    className="w-full rounded-lg border border-hairline bg-surface px-3 py-2 text-xs text-fg"
                  >
                    <option value="critical">critical</option>
                    <option value="high">high</option>
                    <option value="medium">medium</option>
                    <option value="low">low</option>
                  </select>
                </div>
              </div>
              <div>
                <label htmlFor="skills-acklama-tetiklenme-kosulu-dahil" className="block text-xs text-fg-2 mb-1">{t("skills.descLabel")}</label>
                <input id="skills-acklama-tetiklenme-kosulu-dahil"
                  value={newDesc}
                  onChange={(e) => setNewDesc(e.target.value)}
                  placeholder={t("skills.descPlaceholder")}
                  className="w-full rounded-lg border border-hairline bg-surface px-3 py-2 text-xs text-fg"
                />
              </div>
              <div>
                <label htmlFor="skills-tetikleyici-anahtar-kelimeler-virgulle" className="block text-xs text-fg-2 mb-1">{t("skills.triggersLabel")}</label>
                <input id="skills-tetikleyici-anahtar-kelimeler-virgulle"
                  value={newTriggers}
                  onChange={(e) => setNewTriggers(e.target.value)}
                  placeholder="graphql, schema, resolver, apollo"
                  className="w-full rounded-lg border border-hairline bg-surface px-3 py-2 text-xs text-fg"
                />
              </div>
              <div>
                <label htmlFor="skills-temel-kurallar-markdown" className="block text-xs text-fg-2 mb-1">{t("skills.rulesLabel")}</label>
                <textarea id="skills-temel-kurallar-markdown"
                  rows={4}
                  value={newRules}
                  onChange={(e) => setNewRules(e.target.value)}
                  placeholder={t("skills.rulesPlaceholder")}
                  className="w-full rounded-lg border border-hairline bg-surface p-3 font-mono text-xs text-fg"
                />
              </div>
              <div>
                <label htmlFor="skills-anti-patterns-kesinlikle-yapma" className="block text-xs text-fg-2 mb-1">{t("skills.antiLabel")}</label>
                <textarea id="skills-anti-patterns-kesinlikle-yapma"
                  rows={3}
                  value={newAnti}
                  onChange={(e) => setNewAnti(e.target.value)}
                  placeholder={t("skills.antiPlaceholder")}
                  className="w-full rounded-lg border border-hairline bg-surface p-3 font-mono text-xs text-fg"
                />
              </div>
            </div>
            <div className="flex justify-end gap-2 border-t border-hairline bg-surface px-5 py-3">
              <button
                type="button"
                onClick={() => setWizardOpen(false)}
                className="rounded-lg border border-hairline px-3.5 py-2 text-xs text-fg-2"
              >
                {t("common.cancel")}
              </button>
              <button
                type="button"
                disabled={!newName.trim() || !newDesc.trim()}
                onClick={handleCreateSkill}
                className="rounded-lg bg-fg px-4 py-2 text-xs font-medium text-recess disabled:opacity-40"
              >
                {t("skills.createBtn")}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
