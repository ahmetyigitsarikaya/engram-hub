import { useEffect, useMemo, useState } from "react";
import { Copy, Download, Link2, Network, Plus, Search, Trash2, Upload, X } from "lucide-react";
import { apiFetch } from "../api";
import type { GraphData, MemoryItem } from "../types";

const CATEGORIES = [
  "frontend_pattern",
  "backend_module",
  "architecture",
  "design_system",
  "preference",
  "snippet",
  "bugfix",
  "workflow",
];

const RELATIONS = ["depends_on", "pairs_with", "evolved_from", "replaces", "related_to"];

interface Props {
  initialQuery?: string;
  onRefreshOverview: () => void;
  onActivity: (title: string, fn: () => Promise<string | void>) => Promise<void>;
}

export function BrainView({ initialQuery = "", onRefreshOverview, onActivity }: Props) {
  const [viewMode, setViewMode] = useState<"list" | "graph">("list");
  const [query, setQuery] = useState(initialQuery);
  const [catFilter, setCatFilter] = useState("");
  const [memories, setMemories] = useState<MemoryItem[]>([]);
  const [graph, setGraph] = useState<GraphData>({ nodes: [], edges: [] });
  const [selected, setSelected] = useState<MemoryItem | null>(null);

  // Create/Edit Modal
  const [modalOpen, setModalOpen] = useState(false);
  const [editId, setEditId] = useState<number | null>(null);
  const [fProject, setFProject] = useState("AiSkillSet");
  const [fTitle, setFTitle] = useState("");
  const [fCategory, setFCategory] = useState("architecture");
  const [fSummary, setFSummary] = useState("");
  const [fContent, setFContent] = useState("");
  const [fCode, setFCode] = useState("");
  const [fTags, setFTags] = useState("");

  // Link creation
  const [linkTargetId, setLinkTargetId] = useState("");
  const [linkRelation, setLinkRelation] = useState("pairs_with");
  const [linkNote, setLinkNote] = useState("");

  async function loadMemories(q = query, cat = catFilter) {
    const params = new URLSearchParams();
    if (q.trim()) params.set("q", q.trim());
    if (cat) params.set("category", cat);
    const items = await apiFetch<MemoryItem[]>(`/api/brain/memories?${params.toString()}`);
    setMemories(items);
    const g = await apiFetch<GraphData>("/api/brain/graph");
    setGraph(g);
  }

  useEffect(() => {
    setQuery(initialQuery);
    loadMemories(initialQuery, catFilter);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [initialQuery]);

  async function openCreateModal(existing?: MemoryItem) {
    if (existing) {
      setEditId(existing.id);
      setFProject(existing.project_name);
      setFTitle(existing.title);
      setFCategory(existing.category);
      setFSummary(existing.summary);
      setFContent(existing.content);
      setFCode(existing.code_snippet);
      setFTags(existing.tags.join(", "));
    } else {
      setEditId(null);
      setFTitle("");
      setFSummary("");
      setFContent("");
      setFCode("");
      setFTags("");
    }
    setModalOpen(true);
  }

  async function handleSaveMemory() {
    if (!fProject.trim() || !fTitle.trim()) return;
    const payload = {
      project_name: fProject.trim(),
      title: fTitle.trim(),
      category: fCategory,
      summary: fSummary.trim(),
      content: fContent.trim(),
      code_snippet: fCode,
      tags: fTags.split(",").map((t) => t.trim()).filter(Boolean),
    };
    await onActivity(editId ? "Hafıza kaydı güncelleniyor" : "Yeni hafıza kaydı ekleniyor", async () => {
      if (editId) {
        await apiFetch(`/api/brain/memories/${editId}`, { method: "PUT", body: JSON.stringify(payload) });
      } else {
        await apiFetch("/api/brain/memories", { method: "POST", body: JSON.stringify(payload) });
      }
      setModalOpen(false);
      await loadMemories();
      onRefreshOverview();
      return "Brain veritabanı güncellendi.";
    });
  }

  async function handleDelete(id: number) {
    await onActivity(`Hafıza #${id} siliniyor`, async () => {
      await apiFetch(`/api/brain/memories/${id}`, { method: "DELETE" });
      if (selected?.id === id) setSelected(null);
      await loadMemories();
      onRefreshOverview();
      return "Kayıt silindi.";
    });
  }

  async function handleAddLink() {
    if (!selected || !linkTargetId) return;
    await onActivity("İlişki bağlantısı kuruluyor", async () => {
      await apiFetch("/api/brain/links", {
        method: "POST",
        body: JSON.stringify({
          source_id: selected.id,
          target_id: Number(linkTargetId),
          relation: linkRelation,
          note: linkNote.trim(),
        }),
      });
      setLinkTargetId("");
      setLinkNote("");
      await loadMemories();
      const refreshed = await apiFetch<MemoryItem>(`/api/brain/memories/${selected.id}`);
      setSelected(refreshed);
      onRefreshOverview();
      return "memory_links bağlantısı eklendi.";
    });
  }

  async function handleExport() {
    const data = await apiFetch<Record<string, unknown>>("/api/brain/export");
    const blob = new Blob([JSON.stringify(data, null, 2)], { type: "application/json" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = "agent-brain-backup.json";
    a.click();
    URL.revokeObjectURL(url);
  }

  async function handleImport(file: File) {
    await onActivity("JSON yedek içe aktarılıyor", async () => {
      const parsed = JSON.parse(await file.text());
      const res = await apiFetch<{ created: number; updated: number; links_imported: number }>(
        "/api/brain/import",
        { method: "POST", body: JSON.stringify(parsed) },
      );
      await loadMemories();
      onRefreshOverview();
      return `${res.created} yeni, ${res.updated} güncellendi, ${res.links_imported} bağlantı aktarıldı.`;
    });
  }

  // Deterministic radial SVG coordinates for Knowledge Graph
  const graphLayout = useMemo(() => {
    const w = 720;
    const h = 420;
    const cx = w / 2;
    const cy = h / 2;
    const n = Math.max(1, graph.nodes.length);
    const radius = Math.min(155, 60 + n * 12);
    const pos = new Map<number, { x: number; y: number }>();
    graph.nodes.forEach((node, i) => {
      const angle = (2 * Math.PI * i) / n - Math.PI / 2;
      pos.set(node.id, {
        x: cx + radius * Math.cos(angle),
        y: cy + radius * Math.sin(angle),
      });
    });
    return { w, h, pos };
  }, [graph.nodes]);

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-start justify-between gap-4 border-b border-hairline pb-5">
        <div>
          <h1 className="text-2xl font-medium tracking-tight text-fg">Brain Hafıza Gezgini</h1>
          <p className="mt-1 text-sm text-fg-2">
            SQLite + FTS5 (TR/EN normalize) çapraz proje hafızası ve memory_links ilişki grafiği
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <div className="flex rounded-lg border border-hairline bg-surface p-1">
            <button
              type="button"
              onClick={() => setViewMode("list")}
              className={`rounded-md px-3 py-1 text-xs ${
                viewMode === "list" ? "bg-elevated text-fg" : "text-fg-2"
              }`}
            >
              Liste ({memories.length})
            </button>
            <button
              type="button"
              onClick={() => setViewMode("graph")}
              className={`inline-flex items-center gap-1.5 rounded-md px-3 py-1 text-xs ${
                viewMode === "graph" ? "bg-elevated text-signal" : "text-fg-2"
              }`}
            >
              <Network className="h-3.5 w-3.5" strokeWidth={1.5} />
              İlişki Grafiği ({graph.edges.length})
            </button>
          </div>

          <button
            type="button"
            onClick={() => openCreateModal()}
            className="inline-flex items-center gap-1.5 rounded-lg bg-fg px-3.5 py-2 text-xs font-medium text-recess hover:bg-white"
          >
            <Plus className="h-3.5 w-3.5" strokeWidth={1.5} />
            Yeni Kayıt
          </button>

          <button
            type="button"
            onClick={handleExport}
            className="inline-flex items-center gap-1.5 rounded-lg border border-strong bg-surface px-3 py-2 text-xs text-fg-soft hover:bg-elevated"
          >
            <Download className="h-3.5 w-3.5" strokeWidth={1.5} />
            Yedekle
          </button>

          <label className="inline-flex cursor-pointer items-center gap-1.5 rounded-lg border border-strong bg-surface px-3 py-2 text-xs text-fg-soft hover:bg-elevated">
            <Upload className="h-3.5 w-3.5" strokeWidth={1.5} />
            İçe Aktar
            <input
              type="file"
              accept=".json"
              className="hidden"
              onChange={(e) => {
                const f = e.target.files?.[0];
                if (f) handleImport(f);
              }}
            />
          </label>
        </div>
      </div>

      {/* Search & Filter */}
      <div className="flex flex-wrap gap-2">
        <div className="relative flex-1 min-w-[220px]">
          <Search className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-fg-muted" strokeWidth={1.5} />
          <input aria-label="FTS5 ara (Türkçe/İngilizce, parçalı eşleşme — örn. tasarim, auth)..."
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === "Enter") loadMemories(query, catFilter);
            }}
            placeholder="FTS5 ara (Türkçe/İngilizce, parçalı eşleşme — örn. tasarim, auth)..."
            className="w-full rounded-lg border border-hairline bg-surface py-2 pl-9 pr-3 text-xs text-fg focus:border-signal focus:outline-none"
          />
        </div>
        <select
          aria-label="Kategori filtresi"
          value={catFilter}
          onChange={(e) => {
            setCatFilter(e.target.value);
            loadMemories(query, e.target.value);
          }}
          className="rounded-lg border border-hairline bg-surface px-3 py-2 text-xs text-fg-soft"
        >
          <option value="">Tüm kategoriler</option>
          {CATEGORIES.map((c) => (
            <option key={c} value={c}>
              {c}
            </option>
          ))}
        </select>
        <button
          type="button"
          onClick={() => loadMemories(query, catFilter)}
          className="rounded-lg border border-strong bg-elevated px-4 py-2 text-xs text-fg hover:bg-white/[0.1]"
        >
          Ara
        </button>
      </div>

      {viewMode === "graph" ? (
        <div className="grid grid-cols-1 gap-4 lg:grid-cols-12">
          <div className="rounded-xl border border-hairline bg-sidebar p-4 lg:col-span-8">
            {graph.nodes.length === 0 ? (
              <div className="flex h-80 items-center justify-center text-xs text-fg-muted">
                Henüz hafıza düğümü yok. Yeni kayıt ekleyip memory_links ile bağlayın.
              </div>
            ) : (
              <svg
                viewBox={`0 0 ${graphLayout.w} ${graphLayout.h}`}
                className="h-[420px] w-full"
                role="img"
                aria-label="Brain hafıza ilişki grafiği"
              >
                {graph.edges.map((e, i) => {
                  const s = graphLayout.pos.get(e.source_id);
                  const t = graphLayout.pos.get(e.target_id);
                  if (!s || !t) return null;
                  const mx = (s.x + t.x) / 2;
                  const my = (s.y + t.y) / 2;
                  return (
                    <g key={`${e.source_id}-${e.target_id}-${i}`}>
                      <line
                        x1={s.x}
                        y1={s.y}
                        x2={t.x}
                        y2={t.y}
                        stroke="rgba(56, 189, 248, 0.45)"
                        strokeWidth={1.5}
                      />
                      <text
                        x={mx}
                        y={my - 4}
                        textAnchor="middle"
                        fill="var(--color-fg-2)"
                        fontSize="9"
                        fontFamily="monospace"
                      >
                        {e.relation}
                      </text>
                    </g>
                  );
                })}
                {graph.nodes.map((node) => {
                  const p = graphLayout.pos.get(node.id);
                  if (!p) return null;
                  const isSel = selected?.id === node.id;
                  return (
                    <g
                      key={node.id}
                      className="cursor-pointer"
                      onClick={async () => {
                        const full = await apiFetch<MemoryItem>(`/api/brain/memories/${node.id}`);
                        setSelected(full);
                      }}
                    >
                      <circle
                        cx={p.x}
                        cy={p.y}
                        r={isSel ? 18 : 14}
                        fill={isSel ? "var(--color-signal)" : "var(--color-elevated)"}
                        stroke={isSel ? "var(--color-fg)" : "var(--color-strong)"}
                        strokeWidth={1.5}
                      />
                      <text
                        x={p.x}
                        y={p.y + 3}
                        textAnchor="middle"
                        fill={isSel ? "var(--color-recess)" : "var(--color-fg)"}
                        fontSize="10"
                        fontFamily="monospace"
                      >
                        #{node.id}
                      </text>
                      <text
                        x={p.x}
                        y={p.y + 30}
                        textAnchor="middle"
                        fill="var(--color-fg-soft)"
                        fontSize="10"
                      >
                        {node.title.slice(0, 22)}
                      </text>
                    </g>
                  );
                })}
              </svg>
            )}
          </div>

          <div className="rounded-xl border border-hairline bg-surface p-4 space-y-4 lg:col-span-4">
            <h2 className="text-sm font-medium text-fg">Düğüm & Bağlantı Yönetimi</h2>
            {!selected ? (
              <p className="text-xs text-fg-muted">İncelemek veya yeni bağlantı eklemek için grafikten bir düğüm seçin.</p>
            ) : (
              <div className="space-y-3 text-xs">
                <div>
                  <span className="font-mono text-signal">#{selected.id}</span>{" "}
                  <span className="font-medium text-fg">{selected.title}</span>
                  <p className="mt-1 text-fg-2">{selected.summary}</p>
                </div>

                <div className="border-t border-hairline pt-3 space-y-2">
                  <p className="font-medium text-fg-soft flex items-center gap-1.5">
                    <Link2 className="h-3.5 w-3.5" strokeWidth={1.5} />
                    Yeni İlişki Ekle
                  </p>
                  <select
                    aria-label="Hedef hafıza"
                    value={linkTargetId}
                    onChange={(e) => setLinkTargetId(e.target.value)}
                    className="w-full rounded-lg border border-hairline bg-sidebar px-2.5 py-1.5 text-xs text-fg"
                  >
                    <option value="">Hedef kayıt seçin...</option>
                    {graph.nodes
                      .filter((n) => n.id !== selected.id)
                      .map((n) => (
                        <option key={n.id} value={n.id}>
                          #{n.id} — {n.title}
                        </option>
                      ))}
                  </select>
                  <select
                    aria-label="İlişki türü"
                    value={linkRelation}
                    onChange={(e) => setLinkRelation(e.target.value)}
                    className="w-full rounded-lg border border-hairline bg-sidebar px-2.5 py-1.5 font-mono text-xs text-fg"
                  >
                    {RELATIONS.map((r) => (
                      <option key={r} value={r}>
                        {r}
                      </option>
                    ))}
                  </select>
                  <input aria-label="İlişki notu (opsiyonel)"
                    value={linkNote}
                    onChange={(e) => setLinkNote(e.target.value)}
                    placeholder="İlişki notu (opsiyonel)"
                    className="w-full rounded-lg border border-hairline bg-sidebar px-2.5 py-1.5 text-xs text-fg"
                  />
                  <button
                    type="button"
                    disabled={!linkTargetId}
                    onClick={handleAddLink}
                    className="w-full rounded-lg bg-fg py-1.5 text-xs font-medium text-recess disabled:opacity-40"
                  >
                    Bağlantı Oluştur
                  </button>
                </div>
              </div>
            )}
          </div>
        </div>
      ) : (
        <div className="grid grid-cols-1 gap-4 lg:grid-cols-12">
          <div className="space-y-2 lg:col-span-5 max-h-[65vh] overflow-y-auto pr-1">
            {memories.length === 0 ? (
              <div className="rounded-xl border border-hairline bg-surface p-8 text-center text-xs text-fg-muted">
                Hafızada eşleşen kayıt yok. Yeni kayıt ekleyebilir veya JSON yedek içe aktarabilirsiniz.
              </div>
            ) : (
              memories.map((m) => (
                <button
                  key={m.id}
                  type="button"
                  onClick={() => setSelected(m)}
                  className={`block w-full rounded-xl border p-3.5 text-left transition-colors duration-100 ${
                    selected?.id === m.id
                      ? "border-signal/40 bg-elevated"
                      : "border-hairline bg-surface hover:border-strong"
                  }`}
                >
                  <div className="flex items-center justify-between gap-2 font-mono text-[11px]">
                    <span className="text-signal">{m.project_name}</span>
                    <span className="text-fg-muted">{m.category}</span>
                  </div>
                  <div className="mt-1 text-sm font-medium text-fg">{m.title}</div>
                  {m.summary && <p className="mt-1 line-clamp-2 text-xs text-fg-2">{m.summary}</p>}
                </button>
              ))
            )}
          </div>

          <div className="rounded-xl border border-hairline bg-surface p-5 lg:col-span-7">
            {!selected ? (
              <div className="flex h-64 items-center justify-center text-xs text-fg-muted">
                Detayları, kod parçasını ve bağlantıları görmek için soldan bir kayıt seçin.
              </div>
            ) : (
              <div className="space-y-4">
                <div className="flex items-start justify-between gap-4 border-b border-hairline pb-3">
                  <div>
                    <div className="flex items-center gap-2 font-mono text-xs text-fg-muted">
                      <span>#{selected.id}</span>
                      <span>·</span>
                      <span className="text-signal">{selected.project_name}</span>
                      <span>·</span>
                      <span>{selected.category}</span>
                    </div>
                    <h2 className="mt-1 text-base font-medium text-fg">{selected.title}</h2>
                  </div>
                  <div className="flex items-center gap-2">
                    <button
                      type="button"
                      onClick={() => openCreateModal(selected)}
                      className="rounded-lg border border-hairline px-2.5 py-1.5 text-xs text-fg-soft hover:bg-white/[0.06]"
                    >
                      Düzenle
                    </button>
                    <button
                      type="button"
                      onClick={() => handleDelete(selected.id)}
                      aria-label="Sil"
                      className="rounded-lg border border-danger/30 p-1.5 text-danger-fg hover:bg-danger/15"
                    >
                      <Trash2 className="h-3.5 w-3.5" strokeWidth={1.5} />
                    </button>
                  </div>
                </div>

                {selected.summary && <p className="text-xs text-fg-soft">{selected.summary}</p>}
                {selected.content && (
                  <p className="whitespace-pre-wrap text-xs leading-relaxed text-fg-2">{selected.content}</p>
                )}

                {selected.code_snippet && (
                  <div>
                    <div className="mb-1.5 flex items-center justify-between">
                      <span className="text-xs font-medium text-fg-2">Kod Parçası</span>
                      <button
                        type="button"
                        onClick={() => navigator.clipboard.writeText(selected.code_snippet)}
                        className="inline-flex items-center gap-1 text-xs text-signal hover:underline"
                      >
                        <Copy className="h-3 w-3" strokeWidth={1.5} />
                        Kopyala
                      </button>
                    </div>
                    <pre className="max-h-56 overflow-auto rounded-lg border border-soft bg-sidebar p-3.5 font-mono text-[11px] text-fg-soft">
                      {selected.code_snippet}
                    </pre>
                  </div>
                )}

                {selected.tags.length > 0 && (
                  <div className="flex flex-wrap gap-1.5">
                    {selected.tags.map((t) => (
                      <span
                        key={t}
                        className="rounded border border-hairline bg-sidebar px-2 py-0.5 font-mono text-[11px] text-fg-2"
                      >
                        #{t}
                      </span>
                    ))}
                  </div>
                )}
              </div>
            )}
          </div>
        </div>
      )}

      {/* Create / Edit Memory Modal */}
      {modalOpen && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center bg-black/75 p-4"
          role="dialog"
          aria-modal="true"
          aria-label="Hafıza Kaydı"
        >
          <div className="w-full max-w-xl rounded-xl border border-strong bg-sidebar overflow-hidden">
            <div className="flex items-center justify-between border-b border-hairline px-5 py-4">
              <h2 className="text-sm font-medium text-fg">
                {editId ? `Kayıt Düzenle (#${editId})` : "Yeni Hafıza Kaydı"}
              </h2>
              <button type="button" onClick={() => setModalOpen(false)} aria-label="Kapat" className="text-fg-muted">
                <X className="h-4 w-4" strokeWidth={1.5} />
              </button>
            </div>
            <div className="p-5 space-y-3 max-h-[75vh] overflow-y-auto">
              <div className="grid grid-cols-2 gap-3">
                <input aria-label="Proje adı"
                  value={fProject}
                  onChange={(e) => setFProject(e.target.value)}
                  placeholder="Proje adı"
                  className="rounded-lg border border-hairline bg-surface px-3 py-2 text-xs text-fg"
                />
                <select
                  aria-label="Kategori"
                  value={fCategory}
                  onChange={(e) => setFCategory(e.target.value)}
                  className="rounded-lg border border-hairline bg-surface px-3 py-2 text-xs text-fg"
                >
                  {CATEGORIES.map((c) => (
                    <option key={c} value={c}>
                      {c}
                    </option>
                  ))}
                </select>
              </div>
              <input aria-label="Başlık"
                value={fTitle}
                onChange={(e) => setFTitle(e.target.value)}
                placeholder="Başlık"
                className="w-full rounded-lg border border-hairline bg-surface px-3 py-2 text-xs text-fg"
              />
              <input aria-label="Kısa özet (1-2 cümle)"
                value={fSummary}
                onChange={(e) => setFSummary(e.target.value)}
                placeholder="Kısa özet (1-2 cümle)"
                className="w-full rounded-lg border border-hairline bg-surface px-3 py-2 text-xs text-fg"
              />
              <textarea aria-label="Detaylı açıklama veya mimari karar"
                rows={3}
                value={fContent}
                onChange={(e) => setFContent(e.target.value)}
                placeholder="Detaylı açıklama veya mimari karar"
                className="w-full rounded-lg border border-hairline bg-surface p-3 text-xs text-fg"
              />
              <textarea aria-label="Kod parçası (opsiyonel)"
                rows={4}
                value={fCode}
                onChange={(e) => setFCode(e.target.value)}
                placeholder="Kod parçası (opsiyonel)"
                className="w-full rounded-lg border border-hairline bg-surface p-3 font-mono text-xs text-fg"
              />
              <input aria-label="Etiketler (virgülle: dark-mode, fastapi, tasarim)"
                value={fTags}
                onChange={(e) => setFTags(e.target.value)}
                placeholder="Etiketler (virgülle: dark-mode, fastapi, tasarim)"
                className="w-full rounded-lg border border-hairline bg-surface px-3 py-2 text-xs text-fg"
              />
            </div>
            <div className="flex justify-end gap-2 border-t border-hairline bg-surface px-5 py-3">
              <button
                type="button"
                onClick={() => setModalOpen(false)}
                className="rounded-lg border border-hairline px-3.5 py-2 text-xs text-fg-2"
              >
                Vazgeç
              </button>
              <button
                type="button"
                onClick={handleSaveMemory}
                className="rounded-lg bg-fg px-4 py-2 text-xs font-medium text-recess"
              >
                Kaydet
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
