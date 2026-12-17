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
      <div className="flex flex-wrap items-start justify-between gap-4 border-b border-white/[0.08] pb-5">
        <div>
          <h1 className="text-2xl font-medium tracking-tight text-[#F4F5F7]">Brain Hafıza Gezgini</h1>
          <p className="mt-1 text-sm text-[#9CA3AF]">
            SQLite + FTS5 (TR/EN normalize) çapraz proje hafızası ve memory_links ilişki grafiği
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <div className="flex rounded-lg border border-white/[0.08] bg-[#101216] p-1">
            <button
              type="button"
              onClick={() => setViewMode("list")}
              className={`rounded-md px-3 py-1 text-xs ${
                viewMode === "list" ? "bg-[#171A20] text-[#F4F5F7]" : "text-[#9CA3AF]"
              }`}
            >
              Liste ({memories.length})
            </button>
            <button
              type="button"
              onClick={() => setViewMode("graph")}
              className={`inline-flex items-center gap-1.5 rounded-md px-3 py-1 text-xs ${
                viewMode === "graph" ? "bg-[#171A20] text-[#38BDF8]" : "text-[#9CA3AF]"
              }`}
            >
              <Network className="h-3.5 w-3.5" strokeWidth={1.5} />
              İlişki Grafiği ({graph.edges.length})
            </button>
          </div>

          <button
            type="button"
            onClick={() => openCreateModal()}
            className="inline-flex items-center gap-1.5 rounded-lg bg-[#F4F5F7] px-3.5 py-2 text-xs font-medium text-[#090A0C] hover:bg-white"
          >
            <Plus className="h-3.5 w-3.5" strokeWidth={1.5} />
            Yeni Kayıt
          </button>

          <button
            type="button"
            onClick={handleExport}
            className="inline-flex items-center gap-1.5 rounded-lg border border-white/[0.12] bg-[#101216] px-3 py-2 text-xs text-[#D1D5DB] hover:bg-[#171A20]"
          >
            <Download className="h-3.5 w-3.5" strokeWidth={1.5} />
            Yedekle
          </button>

          <label className="inline-flex cursor-pointer items-center gap-1.5 rounded-lg border border-white/[0.12] bg-[#101216] px-3 py-2 text-xs text-[#D1D5DB] hover:bg-[#171A20]">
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
          <Search className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-[#6B7280]" strokeWidth={1.5} />
          <input
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === "Enter") loadMemories(query, catFilter);
            }}
            placeholder="FTS5 ara (Türkçe/İngilizce, parçalı eşleşme — örn. tasarim, auth)..."
            className="w-full rounded-lg border border-white/[0.08] bg-[#101216] py-2 pl-9 pr-3 text-xs text-[#F4F5F7] focus:border-[#38BDF8] focus:outline-none"
          />
        </div>
        <select
          aria-label="Kategori filtresi"
          value={catFilter}
          onChange={(e) => {
            setCatFilter(e.target.value);
            loadMemories(query, e.target.value);
          }}
          className="rounded-lg border border-white/[0.08] bg-[#101216] px-3 py-2 text-xs text-[#D1D5DB]"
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
          className="rounded-lg border border-white/[0.12] bg-[#171A20] px-4 py-2 text-xs text-[#F4F5F7] hover:bg-white/[0.1]"
        >
          Ara
        </button>
      </div>

      {viewMode === "graph" ? (
        <div className="grid grid-cols-1 gap-4 lg:grid-cols-12">
          <div className="rounded-xl border border-white/[0.08] bg-[#0B0C0F] p-4 lg:col-span-8">
            {graph.nodes.length === 0 ? (
              <div className="flex h-80 items-center justify-center text-xs text-[#6B7280]">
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
                        fill="#9CA3AF"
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
                        fill={isSel ? "#38BDF8" : "#171A20"}
                        stroke={isSel ? "#F4F5F7" : "rgba(255,255,255,0.22)"}
                        strokeWidth={1.5}
                      />
                      <text
                        x={p.x}
                        y={p.y + 3}
                        textAnchor="middle"
                        fill={isSel ? "#090A0C" : "#F4F5F7"}
                        fontSize="10"
                        fontFamily="monospace"
                      >
                        #{node.id}
                      </text>
                      <text
                        x={p.x}
                        y={p.y + 30}
                        textAnchor="middle"
                        fill="#D1D5DB"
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

          <div className="rounded-xl border border-white/[0.08] bg-[#101216] p-4 space-y-4 lg:col-span-4">
            <h2 className="text-sm font-medium text-[#F4F5F7]">Düğüm & Bağlantı Yönetimi</h2>
            {!selected ? (
              <p className="text-xs text-[#6B7280]">İncelemek veya yeni bağlantı eklemek için grafikten bir düğüm seçin.</p>
            ) : (
              <div className="space-y-3 text-xs">
                <div>
                  <span className="font-mono text-[#38BDF8]">#{selected.id}</span>{" "}
                  <span className="font-medium text-[#F4F5F7]">{selected.title}</span>
                  <p className="mt-1 text-[#9CA3AF]">{selected.summary}</p>
                </div>

                <div className="border-t border-white/[0.08] pt-3 space-y-2">
                  <p className="font-medium text-[#D1D5DB] flex items-center gap-1.5">
                    <Link2 className="h-3.5 w-3.5" strokeWidth={1.5} />
                    Yeni İlişki Ekle
                  </p>
                  <select
                    aria-label="Hedef hafıza"
                    value={linkTargetId}
                    onChange={(e) => setLinkTargetId(e.target.value)}
                    className="w-full rounded-lg border border-white/[0.08] bg-[#0B0C0F] px-2.5 py-1.5 text-xs text-[#F4F5F7]"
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
                    className="w-full rounded-lg border border-white/[0.08] bg-[#0B0C0F] px-2.5 py-1.5 font-mono text-xs text-[#F4F5F7]"
                  >
                    {RELATIONS.map((r) => (
                      <option key={r} value={r}>
                        {r}
                      </option>
                    ))}
                  </select>
                  <input
                    value={linkNote}
                    onChange={(e) => setLinkNote(e.target.value)}
                    placeholder="İlişki notu (opsiyonel)"
                    className="w-full rounded-lg border border-white/[0.08] bg-[#0B0C0F] px-2.5 py-1.5 text-xs text-[#F4F5F7]"
                  />
                  <button
                    type="button"
                    disabled={!linkTargetId}
                    onClick={handleAddLink}
                    className="w-full rounded-lg bg-[#F4F5F7] py-1.5 text-xs font-medium text-[#090A0C] disabled:opacity-40"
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
              <div className="rounded-xl border border-white/[0.08] bg-[#101216] p-8 text-center text-xs text-[#6B7280]">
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
                      ? "border-[#38BDF8]/40 bg-[#171A20]"
                      : "border-white/[0.08] bg-[#101216] hover:border-white/[0.16]"
                  }`}
                >
                  <div className="flex items-center justify-between gap-2 font-mono text-[11px]">
                    <span className="text-[#38BDF8]">{m.project_name}</span>
                    <span className="text-[#6B7280]">{m.category}</span>
                  </div>
                  <div className="mt-1 text-sm font-medium text-[#F4F5F7]">{m.title}</div>
                  {m.summary && <p className="mt-1 line-clamp-2 text-xs text-[#9CA3AF]">{m.summary}</p>}
                </button>
              ))
            )}
          </div>

          <div className="rounded-xl border border-white/[0.08] bg-[#101216] p-5 lg:col-span-7">
            {!selected ? (
              <div className="flex h-64 items-center justify-center text-xs text-[#6B7280]">
                Detayları, kod parçasını ve bağlantıları görmek için soldan bir kayıt seçin.
              </div>
            ) : (
              <div className="space-y-4">
                <div className="flex items-start justify-between gap-4 border-b border-white/[0.08] pb-3">
                  <div>
                    <div className="flex items-center gap-2 font-mono text-xs text-[#6B7280]">
                      <span>#{selected.id}</span>
                      <span>·</span>
                      <span className="text-[#38BDF8]">{selected.project_name}</span>
                      <span>·</span>
                      <span>{selected.category}</span>
                    </div>
                    <h2 className="mt-1 text-base font-medium text-[#F4F5F7]">{selected.title}</h2>
                  </div>
                  <div className="flex items-center gap-2">
                    <button
                      type="button"
                      onClick={() => openCreateModal(selected)}
                      className="rounded-lg border border-white/[0.1] px-2.5 py-1.5 text-xs text-[#D1D5DB] hover:bg-white/[0.06]"
                    >
                      Düzenle
                    </button>
                    <button
                      type="button"
                      onClick={() => handleDelete(selected.id)}
                      aria-label="Sil"
                      className="rounded-lg border border-[#EF4444]/30 p-1.5 text-[#F87171] hover:bg-[#EF4444]/15"
                    >
                      <Trash2 className="h-3.5 w-3.5" strokeWidth={1.5} />
                    </button>
                  </div>
                </div>

                {selected.summary && <p className="text-xs text-[#D1D5DB]">{selected.summary}</p>}
                {selected.content && (
                  <p className="whitespace-pre-wrap text-xs leading-relaxed text-[#9CA3AF]">{selected.content}</p>
                )}

                {selected.code_snippet && (
                  <div>
                    <div className="mb-1.5 flex items-center justify-between">
                      <span className="text-xs font-medium text-[#9CA3AF]">Kod Parçası</span>
                      <button
                        type="button"
                        onClick={() => navigator.clipboard.writeText(selected.code_snippet)}
                        className="inline-flex items-center gap-1 text-xs text-[#38BDF8] hover:underline"
                      >
                        <Copy className="h-3 w-3" strokeWidth={1.5} />
                        Kopyala
                      </button>
                    </div>
                    <pre className="max-h-56 overflow-auto rounded-lg border border-white/[0.06] bg-[#0B0C0F] p-3.5 font-mono text-[11px] text-[#E5E7EB]">
                      {selected.code_snippet}
                    </pre>
                  </div>
                )}

                {selected.tags.length > 0 && (
                  <div className="flex flex-wrap gap-1.5">
                    {selected.tags.map((t) => (
                      <span
                        key={t}
                        className="rounded border border-white/[0.08] bg-[#0B0C0F] px-2 py-0.5 font-mono text-[11px] text-[#9CA3AF]"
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
          <div className="w-full max-w-xl rounded-xl border border-white/[0.12] bg-[#0B0C0F] overflow-hidden">
            <div className="flex items-center justify-between border-b border-white/[0.08] px-5 py-4">
              <h2 className="text-sm font-medium text-[#F4F5F7]">
                {editId ? `Kayıt Düzenle (#${editId})` : "Yeni Hafıza Kaydı"}
              </h2>
              <button type="button" onClick={() => setModalOpen(false)} aria-label="Kapat" className="text-[#6B7280]">
                <X className="h-4 w-4" strokeWidth={1.5} />
              </button>
            </div>
            <div className="p-5 space-y-3 max-h-[75vh] overflow-y-auto">
              <div className="grid grid-cols-2 gap-3">
                <input
                  value={fProject}
                  onChange={(e) => setFProject(e.target.value)}
                  placeholder="Proje adı"
                  className="rounded-lg border border-white/[0.08] bg-[#101216] px-3 py-2 text-xs text-[#F4F5F7]"
                />
                <select
                  value={fCategory}
                  onChange={(e) => setFCategory(e.target.value)}
                  className="rounded-lg border border-white/[0.08] bg-[#101216] px-3 py-2 text-xs text-[#F4F5F7]"
                >
                  {CATEGORIES.map((c) => (
                    <option key={c} value={c}>
                      {c}
                    </option>
                  ))}
                </select>
              </div>
              <input
                value={fTitle}
                onChange={(e) => setFTitle(e.target.value)}
                placeholder="Başlık"
                className="w-full rounded-lg border border-white/[0.08] bg-[#101216] px-3 py-2 text-xs text-[#F4F5F7]"
              />
              <input
                value={fSummary}
                onChange={(e) => setFSummary(e.target.value)}
                placeholder="Kısa özet (1-2 cümle)"
                className="w-full rounded-lg border border-white/[0.08] bg-[#101216] px-3 py-2 text-xs text-[#F4F5F7]"
              />
              <textarea
                rows={3}
                value={fContent}
                onChange={(e) => setFContent(e.target.value)}
                placeholder="Detaylı açıklama veya mimari karar"
                className="w-full rounded-lg border border-white/[0.08] bg-[#101216] p-3 text-xs text-[#F4F5F7]"
              />
              <textarea
                rows={4}
                value={fCode}
                onChange={(e) => setFCode(e.target.value)}
                placeholder="Kod parçası (opsiyonel)"
                className="w-full rounded-lg border border-white/[0.08] bg-[#101216] p-3 font-mono text-xs text-[#F4F5F7]"
              />
              <input
                value={fTags}
                onChange={(e) => setFTags(e.target.value)}
                placeholder="Etiketler (virgülle: dark-mode, fastapi, tasarim)"
                className="w-full rounded-lg border border-white/[0.08] bg-[#101216] px-3 py-2 text-xs text-[#F4F5F7]"
              />
            </div>
            <div className="flex justify-end gap-2 border-t border-white/[0.08] bg-[#101216] px-5 py-3">
              <button
                type="button"
                onClick={() => setModalOpen(false)}
                className="rounded-lg border border-white/[0.1] px-3.5 py-2 text-xs text-[#9CA3AF]"
              >
                Vazgeç
              </button>
              <button
                type="button"
                onClick={handleSaveMemory}
                className="rounded-lg bg-[#F4F5F7] px-4 py-2 text-xs font-medium text-[#090A0C]"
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
