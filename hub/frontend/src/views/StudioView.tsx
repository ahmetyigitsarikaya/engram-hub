import { useEffect, useState } from "react";
import { Play, Plus, Server, Trash2, Wrench } from "lucide-react";
import { apiFetch } from "../api";

interface McpServerEntry {
  command?: string;
  args?: string[];
  env?: Record<string, string>;
  url?: string;
}

interface Props {
  repoRoot: string;
  onActivity: (title: string, fn: () => Promise<string | void>) => Promise<void>;
}

export function StudioView({ repoRoot, onActivity }: Props) {
  const [servers, setServers] = useState<Record<string, McpServerEntry>>({});
  const [mcpPath, setMcpPath] = useState("");
  const [selectedServer, setSelectedServer] = useState("agent-brain");
  const [action, setAction] = useState<"initialize" | "tools/list" | "tools/call">("tools/list");
  const [toolName, setToolName] = useState("list_memories");
  const [argsJson, setArgsJson] = useState('{"limit": 10}');
  const [playOutput, setPlayOutput] = useState<{
    ok: boolean;
    latency_ms: number;
    response: unknown;
    stderr: string;
  } | null>(null);
  const [playBusy, setPlayBusy] = useState(false);

  // Add MCP server mini-form
  const [newMcpId, setNewMcpId] = useState("");
  const [newMcpCmd, setNewMcpCmd] = useState("");
  const [newMcpArgs, setNewMcpArgs] = useState("");

  // Visual Tool Runner
  const [toolPath, setToolPath] = useState(repoRoot || ".");
  const [scannerResult, setScannerResult] = useState<{
    project_name: string;
    total_files: number;
    tech_stack: string[];
    entrypoints: string[];
    tree: string[];
  } | null>(null);
  const [auditResult, setAuditResult] = useState<{
    files_scanned: number;
    score: number;
    counts: Record<string, number>;
    findings: Array<{ file: string; line: number; rule: string; severity: string; message: string }>;
  } | null>(null);
  const [toolBusy, setToolBusy] = useState(false);

  async function loadMcp() {
    const res = await apiFetch<{ mcp_config_path: string; servers: Record<string, McpServerEntry> }>(
      "/api/mcp/servers",
    );
    setServers(res.servers || {});
    setMcpPath(res.mcp_config_path);
    const keys = Object.keys(res.servers || {});
    if (keys.length > 0 && !res.servers[selectedServer]) {
      setSelectedServer(keys[0]);
    }
  }

  useEffect(() => {
    loadMcp();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  useEffect(() => {
    if (repoRoot && toolPath === ".") setToolPath(repoRoot);
  }, [repoRoot, toolPath]);

  async function runPlayground() {
    setPlayBusy(true);
    setPlayOutput(null);
    try {
      let parsedArgs: Record<string, unknown> = {};
      if (action === "tools/call" && argsJson.trim()) {
        parsedArgs = JSON.parse(argsJson);
      }
      const res = await apiFetch<{
        ok: boolean;
        latency_ms: number;
        response: unknown;
        stderr: string;
      }>("/api/mcp/playground", {
        method: "POST",
        body: JSON.stringify({
          server_id: selectedServer,
          action,
          tool_name: action === "tools/call" ? toolName : undefined,
          arguments: parsedArgs,
        }),
      });
      setPlayOutput(res);
    } catch (err) {
      setPlayOutput({
        ok: false,
        latency_ms: 0,
        response: { error: err instanceof Error ? err.message : "Test başarısız" },
        stderr: "",
      });
    } finally {
      setPlayBusy(false);
    }
  }

  async function handleAddMcp() {
    if (!newMcpId.trim() || !newMcpCmd.trim()) return;
    await onActivity(`MCP sunucusu ekleniyor: ${newMcpId}`, async () => {
      await apiFetch("/api/mcp/servers", {
        method: "POST",
        body: JSON.stringify({
          id: newMcpId.trim(),
          command: newMcpCmd.trim(),
          args: newMcpArgs.split(" ").map((s) => s.trim()).filter(Boolean),
          env: {},
        }),
      });
      setNewMcpId("");
      setNewMcpCmd("");
      setNewMcpArgs("");
      await loadMcp();
      return "mcp_config.json güncellendi.";
    });
  }

  async function handleDeleteMcp(id: string) {
    await onActivity(`MCP sunucusu siliniyor: ${id}`, async () => {
      await apiFetch(`/api/mcp/servers/${encodeURIComponent(id)}`, { method: "DELETE" });
      await loadMcp();
      return `${id} kaldırıldı.`;
    });
  }

  async function runProjectScanner() {
    setToolBusy(true);
    setAuditResult(null);
    try {
      const res = await apiFetch<typeof scannerResult>("/api/tools/run/project-scanner", {
        method: "POST",
        body: JSON.stringify({ target_path: toolPath, max_depth: 3 }),
      });
      setScannerResult(res);
    } catch (err) {
      await onActivity("Project Scanner Hatası", async () => {
        throw err;
      });
    } finally {
      setToolBusy(false);
    }
  }

  async function runFrontendAuditor() {
    setToolBusy(true);
    setScannerResult(null);
    try {
      const res = await apiFetch<typeof auditResult>("/api/tools/run/frontend-auditor", {
        method: "POST",
        body: JSON.stringify({ target_path: toolPath }),
      });
      setAuditResult(res);
    } catch (err) {
      await onActivity("Frontend Auditor Hatası", async () => {
        throw err;
      });
    } finally {
      setToolBusy(false);
    }
  }

  const serverKeys = Object.keys(servers);

  return (
    <div className="space-y-6">
      <div className="border-b border-white/[0.08] pb-5">
        <h1 className="text-2xl font-medium tracking-tight text-[#F4F5F7]">Tools & MCP Studio</h1>
        <p className="mt-1 text-sm text-[#9CA3AF]">
          Canlı MCP stdio test alanı, mcp_config.json yönetimi ve görsel proje tarayıcı / denetleyici
        </p>
      </div>

      {/* Top row: MCP Servers + Live Playground */}
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-12">
        {/* Configured MCP Servers */}
        <div className="rounded-xl border border-white/[0.08] bg-[#101216] p-5 space-y-4 lg:col-span-5">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2">
              <Server className="h-4 w-4 text-[#9CA3AF]" strokeWidth={1.5} />
              <h2 className="text-sm font-medium text-[#F4F5F7]">MCP Sunucuları</h2>
            </div>
            <span className="font-mono text-[11px] text-[#6B7280] tabular-nums">{serverKeys.length} kayıtlı</span>
          </div>

          <p className="truncate font-mono text-[11px] text-[#6B7280]" title={mcpPath}>
            {mcpPath}
          </p>

          <div className="space-y-2">
            {serverKeys.length === 0 ? (
              <p className="text-xs text-[#6B7280]">Henüz kayıtlı MCP sunucusu yok.</p>
            ) : (
              serverKeys.map((id) => (
                <div
                  key={id}
                  className="flex items-center justify-between gap-2 rounded-lg border border-white/[0.08] bg-[#0B0C0F] px-3 py-2.5"
                >
                  <div className="min-w-0">
                    <div className="font-mono text-xs font-medium text-[#F4F5F7]">{id}</div>
                    <div className="truncate font-mono text-[11px] text-[#6B7280]">
                      {servers[id].command} {(servers[id].args || []).join(" ")}
                    </div>
                  </div>
                  <button
                    type="button"
                    onClick={() => handleDeleteMcp(id)}
                    aria-label={`${id} sil`}
                    className="rounded p-1.5 text-[#6B7280] hover:bg-[#EF4444]/15 hover:text-[#F87171]"
                  >
                    <Trash2 className="h-3.5 w-3.5" strokeWidth={1.5} />
                  </button>
                </div>
              ))
            )}
          </div>

          <div className="border-t border-white/[0.08] pt-3 space-y-2">
            <p className="text-xs font-medium text-[#9CA3AF]">Yeni Stdio MCP Ekle</p>
            <div className="grid grid-cols-2 gap-2">
              <input
                value={newMcpId}
                onChange={(e) => setNewMcpId(e.target.value)}
                placeholder="ID (örn. my-mcp)"
                className="rounded-lg border border-white/[0.08] bg-[#0B0C0F] px-2.5 py-1.5 text-xs text-[#F4F5F7]"
              />
              <input
                value={newMcpCmd}
                onChange={(e) => setNewMcpCmd(e.target.value)}
                placeholder="Komut (python / npx)"
                className="rounded-lg border border-white/[0.08] bg-[#0B0C0F] px-2.5 py-1.5 text-xs text-[#F4F5F7]"
              />
            </div>
            <div className="flex gap-2">
              <input
                value={newMcpArgs}
                onChange={(e) => setNewMcpArgs(e.target.value)}
                placeholder="Argümanlar (boşlukla ayrılmış)"
                className="flex-1 rounded-lg border border-white/[0.08] bg-[#0B0C0F] px-2.5 py-1.5 text-xs text-[#F4F5F7]"
              />
              <button
                type="button"
                onClick={handleAddMcp}
                className="inline-flex items-center gap-1 rounded-lg border border-white/[0.12] bg-[#171A20] px-3 py-1.5 text-xs text-[#F4F5F7] hover:bg-white/[0.1]"
              >
                <Plus className="h-3.5 w-3.5" strokeWidth={1.5} />
                Ekle
              </button>
            </div>
          </div>
        </div>

        {/* Live MCP Playground */}
        <div className="rounded-xl border border-white/[0.08] bg-[#101216] p-5 space-y-4 lg:col-span-7">
          <div className="flex items-center justify-between">
            <h2 className="text-sm font-medium text-[#F4F5F7]">Canlı MCP Playground</h2>
            {playOutput && (
              <span
                className={`font-mono text-xs tabular-nums ${
                  playOutput.ok ? "text-[#4ADE80]" : "text-[#F87171]"
                }`}
              >
                {playOutput.ok ? "OK" : "ERROR"} · {playOutput.latency_ms} ms
              </span>
            )}
          </div>

          <div className="grid grid-cols-1 gap-2 sm:grid-cols-3">
            <select
              aria-label="MCP sunucusu"
              value={selectedServer}
              onChange={(e) => setSelectedServer(e.target.value)}
              className="rounded-lg border border-white/[0.08] bg-[#0B0C0F] px-3 py-2 text-xs text-[#F4F5F7]"
            >
              {serverKeys.map((k) => (
                <option key={k} value={k}>
                  {k}
                </option>
              ))}
            </select>

            <select
              aria-label="MCP JSON-RPC metodu"
              value={action}
              onChange={(e) => setAction(e.target.value as "initialize" | "tools/list" | "tools/call")}
              className="rounded-lg border border-white/[0.08] bg-[#0B0C0F] px-3 py-2 font-mono text-xs text-[#F4F5F7]"
            >
              <option value="initialize">initialize</option>
              <option value="tools/list">tools/list</option>
              <option value="tools/call">tools/call</option>
            </select>

            <button
              type="button"
              disabled={playBusy || serverKeys.length === 0}
              onClick={runPlayground}
              className="inline-flex items-center justify-center gap-1.5 rounded-lg bg-[#F4F5F7] px-3.5 py-2 text-xs font-medium text-[#090A0C] hover:bg-white disabled:opacity-50"
            >
              <Play className="h-3.5 w-3.5" strokeWidth={1.5} />
              {playBusy ? "Çalışıyor..." : "İsteği Gönder"}
            </button>
          </div>

          {action === "tools/call" && (
            <div className="grid grid-cols-1 gap-2 sm:grid-cols-3">
              <input
                value={toolName}
                onChange={(e) => setToolName(e.target.value)}
                placeholder="Araç adı (örn. search_memory)"
                className="rounded-lg border border-white/[0.08] bg-[#0B0C0F] px-3 py-2 font-mono text-xs text-[#F4F5F7]"
              />
              <input
                value={argsJson}
                onChange={(e) => setArgsJson(e.target.value)}
                placeholder='{"query": "dark"}'
                className="sm:col-span-2 rounded-lg border border-white/[0.08] bg-[#0B0C0F] px-3 py-2 font-mono text-xs text-[#F4F5F7]"
              />
            </div>
          )}

          <pre className="h-64 overflow-auto rounded-lg border border-white/[0.06] bg-[#0B0C0F] p-3.5 font-mono text-[11px] leading-relaxed text-[#D1D5DB]">
            {playOutput
              ? JSON.stringify(playOutput.response, null, 2)
              : "// Bir sunucu ve metod seçip 'İsteği Gönder' butonuna basın."}
          </pre>
        </div>
      </div>

      {/* Bottom row: Visual Tool Runner (Project Scanner & Frontend Auditor) */}
      <div className="rounded-xl border border-white/[0.08] bg-[#101216] p-5 space-y-4">
        <div className="flex items-center gap-2">
          <Wrench className="h-4 w-4 text-[#9CA3AF]" strokeWidth={1.5} />
          <h2 className="text-sm font-medium text-[#F4F5F7]">Görsel Araç Çalıştırıcı</h2>
        </div>

        <div className="flex flex-wrap gap-2">
          <input
            value={toolPath}
            onChange={(e) => setToolPath(e.target.value)}
            placeholder="Proje veya frontend klasör yolu (örn. C:\Users\...\my-app)"
            className="flex-1 min-w-[260px] rounded-lg border border-white/[0.08] bg-[#0B0C0F] px-3 py-2 font-mono text-xs text-[#F4F5F7]"
          />
          <button
            type="button"
            disabled={toolBusy}
            onClick={runProjectScanner}
            className="rounded-lg border border-white/[0.12] bg-[#171A20] px-3.5 py-2 text-xs font-medium text-[#F4F5F7] hover:bg-white/[0.1] disabled:opacity-50"
          >
            Project Scanner Çalıştır
          </button>
          <button
            type="button"
            disabled={toolBusy}
            onClick={runFrontendAuditor}
            className="rounded-lg border border-white/[0.12] bg-[#171A20] px-3.5 py-2 text-xs font-medium text-[#38BDF8] hover:bg-white/[0.1] disabled:opacity-50"
          >
            Frontend Auditor Çalıştır
          </button>
        </div>

        {scannerResult && (
          <div className="grid grid-cols-1 gap-4 md:grid-cols-12 rounded-lg border border-white/[0.06] bg-[#0B0C0F] p-4">
            <div className="space-y-2 md:col-span-5 text-xs">
              <div className="font-medium text-[#F4F5F7]">
                {scannerResult.project_name} ({scannerResult.total_files} dosya)
              </div>
              <div className="flex flex-wrap gap-1.5">
                {scannerResult.tech_stack.map((t) => (
                  <span
                    key={t}
                    className="rounded border border-white/[0.1] bg-[#171A20] px-2 py-0.5 font-mono text-[11px] text-[#D1D5DB]"
                  >
                    {t}
                  </span>
                ))}
              </div>
              <div className="pt-2">
                <p className="text-[#6B7280] mb-1">Giriş noktaları</p>
                <div className="font-mono text-[11px] text-[#9CA3AF] space-y-0.5">
                  {scannerResult.entrypoints.slice(0, 8).map((e) => (
                    <div key={e}>{e}</div>
                  ))}
                </div>
              </div>
            </div>
            <pre className="max-h-56 overflow-auto font-mono text-[11px] text-[#9CA3AF] md:col-span-7">
              {scannerResult.tree.join("\n")}
            </pre>
          </div>
        )}

        {auditResult && (
          <div className="space-y-3 rounded-lg border border-white/[0.06] bg-[#0B0C0F] p-4">
            <div className="flex flex-wrap items-center justify-between gap-2 text-xs font-mono tabular-nums">
              <span className="text-[#F4F5F7]">
                Taranan: {auditResult.files_scanned} dosya · Skor:{" "}
                <strong className={auditResult.score >= 85 ? "text-[#4ADE80]" : "text-[#FBBF24]"}>
                  {auditResult.score}/100
                </strong>
              </span>
              <span className="text-[#9CA3AF]">
                critical={auditResult.counts.critical} · warning={auditResult.counts.warning} · info=
                {auditResult.counts.info}
              </span>
            </div>
            {auditResult.findings.length === 0 ? (
              <p className="text-xs text-[#4ADE80]">Hiçbir AI-slop, erişilebilirlik veya SEO ihlali bulunmadı.</p>
            ) : (
              <div className="max-h-56 overflow-y-auto space-y-2">
                {auditResult.findings.map((f, i) => (
                  <div key={`${f.file}-${f.line}-${i}`} className="rounded border border-white/[0.08] bg-[#101216] p-2.5 text-xs">
                    <div className="flex justify-between font-mono text-[11px]">
                      <span className="text-[#F4F5F7]">
                        {f.rule} — {f.file}:{f.line}
                      </span>
                      <span className="uppercase text-[#F59E0B]">{f.severity}</span>
                    </div>
                    <p className="mt-1 text-[#9CA3AF]">{f.message}</p>
                  </div>
                ))}
              </div>
            )}
          </div>
        )}
      </div>
    </div>
  );
}
