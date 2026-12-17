import { useEffect, useState } from "react";
import { BookOpen, Plus, Save, Workflow, X } from "lucide-react";
import { apiFetch } from "../api";
import type { SkillSummary, WorkflowItem } from "../types";

interface Props {
  skills: SkillSummary[];
  workflows: WorkflowItem[];
  initialSkillId?: string;
  onRefresh: () => void;
  onActivity: (title: string, fn: () => Promise<string | void>) => Promise<void>;
}

export function SkillsView({ skills, workflows, initialSkillId, onRefresh, onActivity }: Props) {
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
    await onActivity(`Skill kaydediliyor: ${selectedId}`, async () => {
      await apiFetch(`/api/skills/${encodeURIComponent(selectedId)}`, {
        method: "PUT",
        body: JSON.stringify({ content: editorText }),
      });
      setDirty(false);
      onRefresh();
      return "SKILL.md kaydedildi ve Antigravity ile eşitlendi.";
    });
  }

  async function handleToggle(sk: SkillSummary) {
    const next = !sk.enabled;
    await onActivity(`${sk.id} ${next ? "aktif" : "pasif"} yapılıyor`, async () => {
      await apiFetch(`/api/skills/${encodeURIComponent(sk.id)}/toggle`, {
        method: "POST",
        body: JSON.stringify({ enabled: next }),
      });
      onRefresh();
      return next ? "Skill Antigravity oturumlarına eklendi." : "Skill diskte korunarak Antigravity dışına alındı.";
    });
  }

  async function handleCreateSkill() {
    if (!newName.trim() || !newDesc.trim()) return;
    await onActivity(`Yeni skill oluşturuluyor: ${newName}`, async () => {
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
      return `${res.skill_id}/SKILL.md oluşturuldu ve eşitlendi.`;
    });
  }

  const activeWorkflow = workflows.find((w) => w.id === selectedId) ?? workflows[0];

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-start justify-between gap-4 border-b border-white/[0.08] pb-5">
        <div>
          <h1 className="text-2xl font-medium tracking-tight text-[#F4F5F7]">Skill & Workflow Yöneticisi</h1>
          <p className="mt-1 text-sm text-[#9CA3AF]">
            Kurulu skill&apos;leri aktif/pasif yapın, SKILL.md dosyalarını canlı düzenleyin veya yeni skill üretin
          </p>
        </div>

        <div className="flex items-center gap-2">
          <div className="flex rounded-lg border border-white/[0.08] bg-[#101216] p-1">
            <button
              type="button"
              onClick={() => {
                setTab("skills");
                if (skills[0]) selectSkill(skills[0].id);
              }}
              className={`inline-flex items-center gap-1.5 rounded-md px-3 py-1 text-xs ${
                tab === "skills" ? "bg-[#171A20] text-[#F4F5F7]" : "text-[#9CA3AF]"
              }`}
            >
              <BookOpen className="h-3.5 w-3.5" strokeWidth={1.5} />
              Skills ({skills.length})
            </button>
            <button
              type="button"
              onClick={() => {
                setTab("workflows");
                if (workflows[0]) setSelectedId(workflows[0].id);
              }}
              className={`inline-flex items-center gap-1.5 rounded-md px-3 py-1 text-xs ${
                tab === "workflows" ? "bg-[#171A20] text-[#F4F5F7]" : "text-[#9CA3AF]"
              }`}
            >
              <Workflow className="h-3.5 w-3.5" strokeWidth={1.5} />
              Workflows ({workflows.length})
            </button>
          </div>

          <button
            type="button"
            onClick={() => setWizardOpen(true)}
            className="inline-flex items-center gap-1.5 rounded-lg bg-[#F4F5F7] px-3.5 py-2 text-xs font-medium text-[#090A0C] hover:bg-white transition-colors duration-150"
          >
            <Plus className="h-3.5 w-3.5" strokeWidth={1.5} />
            Yeni Skill Oluştur
          </button>
        </div>
      </div>

      {tab === "skills" ? (
        <div className="grid grid-cols-1 gap-4 lg:grid-cols-12">
          {/* Skill list */}
          <div className="rounded-xl border border-white/[0.08] bg-[#101216] overflow-hidden lg:col-span-4 max-h-[70vh] overflow-y-auto divide-y divide-white/[0.06]">
            {skills.map((sk) => (
              <div
                key={sk.id}
                className={`flex items-center justify-between gap-2 px-3.5 py-3 transition-colors duration-100 ${
                  selectedId === sk.id ? "bg-[#171A20]" : "hover:bg-white/[0.03]"
                }`}
              >
                <button
                  type="button"
                  onClick={() => selectSkill(sk.id)}
                  className="min-w-0 flex-1 text-left"
                >
                  <div className="flex items-center gap-2">
                    <span className="truncate font-mono text-xs font-medium text-[#F4F5F7]">{sk.id}</span>
                    {typeof sk.approx_tokens === "number" && (
                      <span
                        className={`rounded border px-1.5 py-0.5 font-mono text-[10px] tabular-nums ${
                          sk.health_status === "warn"
                            ? "border-[#F59E0B]/30 bg-[#F59E0B]/10 text-[#FBBF24]"
                            : "border-white/[0.08] bg-[#0B0C0F] text-[#9CA3AF]"
                        }`}
                      >
                        ~{sk.approx_tokens}t
                      </span>
                    )}
                    {sk.origin === "custom" && (
                      <span className="rounded border border-[#38BDF8]/30 bg-[#38BDF8]/10 px-1.5 py-0.5 font-mono text-[10px] text-[#38BDF8]">
                        custom
                      </span>
                    )}
                  </div>
                  <p className="mt-0.5 truncate text-[11px] text-[#6B7280]">{sk.description}</p>
                </button>

                <button
                  type="button"
                  role="switch"
                  aria-checked={sk.enabled}
                  aria-label={`${sk.id} aktif durumu`}
                  onClick={() => handleToggle(sk)}
                  className={`relative inline-flex h-5 w-9 shrink-0 items-center rounded-full border transition-colors duration-150 ${
                    sk.enabled
                      ? "border-[#22C55E]/40 bg-[#22C55E]/25"
                      : "border-white/[0.12] bg-[#0B0C0F]"
                  }`}
                >
                  <span
                    className={`inline-block h-3.5 w-3.5 rounded-full transition-transform duration-150 ${
                      sk.enabled ? "translate-x-4 bg-[#4ADE80]" : "translate-x-0.5 bg-[#6B7280]"
                    }`}
                  />
                </button>
              </div>
            ))}
          </div>

          {/* Split Editor */}
          <div className="flex flex-col rounded-xl border border-white/[0.08] bg-[#101216] overflow-hidden lg:col-span-8">
            <div className="flex items-center justify-between border-b border-white/[0.08] px-4 py-3">
              <div className="flex items-center gap-2 font-mono text-xs">
                <span className="text-[#F4F5F7]">skills/{selectedId || "..."}/SKILL.md</span>
                {dirty && <span className="text-[#F59E0B]">(kaydedilmemiş)</span>}
              </div>
              <button
                type="button"
                disabled={!dirty || loadingDoc}
                onClick={handleSave}
                className="inline-flex items-center gap-1.5 rounded-lg bg-[#F4F5F7] px-3 py-1.5 text-xs font-medium text-[#090A0C] hover:bg-white disabled:opacity-40 transition-colors duration-150"
              >
                <Save className="h-3.5 w-3.5" strokeWidth={1.5} />
                Kaydet & Senkronize Et
              </button>
            </div>
            <textarea
              aria-label="SKILL.md editörü"
              value={loadingDoc ? "Yükleniyor..." : editorText}
              onChange={(e) => {
                setEditorText(e.target.value);
                setDirty(true);
              }}
              spellCheck={false}
              className="min-h-[58vh] w-full flex-1 resize-none bg-[#0B0C0F] p-4 font-mono text-xs leading-relaxed text-[#E5E7EB] focus:outline-none"
            />
          </div>
        </div>
      ) : (
        <div className="grid grid-cols-1 gap-4 lg:grid-cols-12">
          <div className="rounded-xl border border-white/[0.08] bg-[#101216] divide-y divide-white/[0.06] lg:col-span-4">
            {workflows.map((wf) => (
              <button
                key={wf.id}
                type="button"
                onClick={() => setSelectedId(wf.id)}
                className={`block w-full px-4 py-3 text-left transition-colors duration-100 ${
                  activeWorkflow?.id === wf.id ? "bg-[#171A20]" : "hover:bg-white/[0.03]"
                }`}
              >
                <div className="font-mono text-xs font-medium text-[#38BDF8]">{wf.name}</div>
                <p className="mt-1 text-xs text-[#9CA3AF]">{wf.description}</p>
              </button>
            ))}
          </div>
          <div className="rounded-xl border border-white/[0.08] bg-[#0B0C0F] p-5 lg:col-span-8">
            <pre className="overflow-auto font-mono text-xs leading-relaxed text-[#D1D5DB] whitespace-pre-wrap">
              {activeWorkflow?.content || "Workflow seçin."}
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
          aria-label="Yeni Skill Oluştur"
        >
          <div className="w-full max-w-xl rounded-xl border border-white/[0.12] bg-[#0B0C0F] overflow-hidden">
            <div className="flex items-center justify-between border-b border-white/[0.08] px-5 py-4">
              <h2 className="text-sm font-medium text-[#F4F5F7]">Yeni Skill Oluşturma Sihirbazı</h2>
              <button
                type="button"
                onClick={() => setWizardOpen(false)}
                aria-label="Kapat"
                className="rounded p-1 text-[#6B7280] hover:text-[#F4F5F7]"
              >
                <X className="h-4 w-4" strokeWidth={1.5} />
              </button>
            </div>
            <div className="p-5 space-y-3.5 max-h-[75vh] overflow-y-auto">
              <div className="grid grid-cols-3 gap-3">
                <div className="col-span-2">
                  <label className="block text-xs text-[#9CA3AF] mb-1">Skill Adı (kebab-case)</label>
                  <input
                    value={newName}
                    onChange={(e) => setNewName(e.target.value)}
                    placeholder="örn. graphql-schema-craft"
                    className="w-full rounded-lg border border-white/[0.08] bg-[#101216] px-3 py-2 text-xs text-[#F4F5F7]"
                  />
                </div>
                <div>
                  <label className="block text-xs text-[#9CA3AF] mb-1">Öncelik</label>
                  <select
                    value={newPriority}
                    onChange={(e) => setNewPriority(e.target.value as "critical" | "high" | "medium" | "low")}
                    className="w-full rounded-lg border border-white/[0.08] bg-[#101216] px-3 py-2 text-xs text-[#F4F5F7]"
                  >
                    <option value="critical">critical</option>
                    <option value="high">high</option>
                    <option value="medium">medium</option>
                    <option value="low">low</option>
                  </select>
                </div>
              </div>
              <div>
                <label className="block text-xs text-[#9CA3AF] mb-1">Açıklama (tetiklenme koşulu dahil)</label>
                <input
                  value={newDesc}
                  onChange={(e) => setNewDesc(e.target.value)}
                  placeholder="Ajan bu skill'i ne zaman ve hangi amaçla devreye almalı?"
                  className="w-full rounded-lg border border-white/[0.08] bg-[#101216] px-3 py-2 text-xs text-[#F4F5F7]"
                />
              </div>
              <div>
                <label className="block text-xs text-[#9CA3AF] mb-1">Tetikleyici anahtar kelimeler (virgülle)</label>
                <input
                  value={newTriggers}
                  onChange={(e) => setNewTriggers(e.target.value)}
                  placeholder="graphql, schema, resolver, apollo"
                  className="w-full rounded-lg border border-white/[0.08] bg-[#101216] px-3 py-2 text-xs text-[#F4F5F7]"
                />
              </div>
              <div>
                <label className="block text-xs text-[#9CA3AF] mb-1">Temel Kurallar (Markdown)</label>
                <textarea
                  rows={4}
                  value={newRules}
                  onChange={(e) => setNewRules(e.target.value)}
                  placeholder="- Her sorguda pagination zorunlu..."
                  className="w-full rounded-lg border border-white/[0.08] bg-[#101216] p-3 font-mono text-xs text-[#F4F5F7]"
                />
              </div>
              <div>
                <label className="block text-xs text-[#9CA3AF] mb-1">Anti-Patterns (Kesinlikle Yapma)</label>
                <textarea
                  rows={3}
                  value={newAnti}
                  onChange={(e) => setNewAnti(e.target.value)}
                  placeholder="- Asla N+1 resolver bırakma..."
                  className="w-full rounded-lg border border-white/[0.08] bg-[#101216] p-3 font-mono text-xs text-[#F4F5F7]"
                />
              </div>
            </div>
            <div className="flex justify-end gap-2 border-t border-white/[0.08] bg-[#101216] px-5 py-3">
              <button
                type="button"
                onClick={() => setWizardOpen(false)}
                className="rounded-lg border border-white/[0.1] px-3.5 py-2 text-xs text-[#9CA3AF]"
              >
                Vazgeç
              </button>
              <button
                type="button"
                disabled={!newName.trim() || !newDesc.trim()}
                onClick={handleCreateSkill}
                className="rounded-lg bg-[#F4F5F7] px-4 py-2 text-xs font-medium text-[#090A0C] disabled:opacity-40"
              >
                Skill Oluştur
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
