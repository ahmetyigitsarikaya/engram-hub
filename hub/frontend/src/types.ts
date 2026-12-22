export type NavSection = "overview" | "ides" | "audit" | "store" | "skills" | "studio" | "brain" | "cloud" | "settings";

export interface HubCloudSpace {
  id: string;
  kind: "personal" | "team" | "company" | "policy";
  slug: string;
  name: string;
  memory_count: number;
  link_count: number;
  permission?: string;
}

export interface HubCloudStatus {
  connected: boolean;
  mode_choice: "unselected" | "local_only" | "cloud_connected";
  cloud_url: string;
  account_email: string;
  local_counts: {
    total_local_memories: number;
    total_local_links: number;
    synced_memories: number;
    pending_memories: number;
    quota_paused_memories: number;
  };
  remote: {
    reachable: boolean;
    offline_message?: string;
    user?: {
      id: number;
      email: string;
      display_name: string;
      role: string;
      personal_space_id: string;
    };
    entitlements?: {
      plan?: {
        slug: string;
        name: string;
      } | null;
      entitlements: Record<string, number | boolean | string>;
      usage?: {
        memories_used: number;
        links_used: number;
        devices_used: number;
      };
      override_note?: string;
    };
    spaces?: HubCloudSpace[];
    roaming?: {
      active_profile: string;
      installed_packages: Array<{ id?: string; name?: string; version?: string }>;
      disabled_skills: string[];
      revision: number;
    };
  } | null;
}

export interface ActivityItem {
  id: string;
  title: string;
  detail?: string;
  status: "running" | "success" | "error";
  timestamp: string;
}

export interface DoctorCheck {
  name: string;
  ok: boolean;
  detail: string;
}

export interface DoctorReport {
  ok: boolean;
  installed_version?: string;
  repo_version?: string;
  checks: DoctorCheck[];
}

export interface OverviewData {
  version: string;
  repo_root: string;
  antigravity_installed: boolean;
  install_state: Record<string, unknown> | null;
  counts: {
    skills_total: number;
    skills_active: number;
    workflows: number;
    tools: number;
    mcp_servers: number;
    memories: number;
    links: number;
  };
  brain_stats: {
    db_path: string;
    total_memories: number;
    total_links: number;
    by_category: Record<string, number>;
    by_project: Record<string, number>;
  };
}

export interface TelemetryData {
  total_memories: number;
  total_links: number;
  total_blueprints: number;
  total_audit_runs: number;
  average_audit_score: number | null;
  audit_severity_totals: Record<string, number>;
  categories: Record<string, number>;
  top_memories: Array<{
    id: number;
    project_name: string;
    title: string;
    category: string;
    usage_count: number;
    updated_at: string;
  }>;
  recent_audits: Array<{
    project_name: string;
    mode: string;
    score: number;
    created_at: string;
  }>;
}

export interface SecurityFinding {
  file: string;
  line: number;
  rule: string;
  severity: "critical" | "high" | "medium" | "low";
  category: string;
  message: string;
  snippet: string;
}

export interface SecurityReport {
  risk_level: "SAFE" | "REVIEW" | "WARNING";
  badge: string;
  risk_score: number;
  has_executable_code: boolean;
  files_scanned: number;
  file_tree: string[];
  counts: Record<string, number>;
  findings: SecurityFinding[];
  preview_markdown: string;
}

export interface CatalogPackage {
  id: string;
  name: string;
  type: "skill" | "tool" | "mcp_server" | "workflow";
  version: string;
  author: string;
  description: string;
  tags: string[];
  license: string;
  antigravity_compatible: boolean;
  trust_tier: "official" | "verified_community" | "community";
  execution_type: "prompt_only" | "python_cli" | "mcp_stdio";
  source: {
    kind: "builtin" | "github";
    path?: string;
    repo?: string;
    branch?: string;
    subpath?: string;
    raw_url?: string;
    mcp_command?: string;
    mcp_args?: string[];
  };
  requirements?: string[];
  homepage?: string;
  installed?: boolean;
  enabled?: boolean;
  estimated_size_kb?: number;
}

export interface CatalogBundle {
  id: string;
  name: string;
  type: "bundle";
  description: string;
  tags: string[];
  package_ids: string[];
  trust_tier: string;
  estimated_size_kb?: number;
}

export interface BundleInstallResponse {
  ok: boolean;
  bundle_id: string;
  mode?: "sync" | "background";
  activated_packages?: string[];
  already_running?: boolean;
  job?: DownloadJob;
}

export interface DownloadFailure {
  package_id: string;
  name: string;
  error: string;
}

export interface DownloadJob {
  job_id: string;
  bundle_id: string;
  bundle_name: string;
  kind: string;
  status: "queued" | "running" | "completed" | "completed_with_errors" | "failed";
  started_at: string;
  finished_at: string | null;
  total: number;
  completed: number;
  installed: number;
  skipped: number;
  failed: number;
  estimated_size_kb: number;
  downloaded_bytes: number;
  downloaded_kb: number;
  percent: number;
  current_package_id?: string;
  current_package_name?: string;
  error?: string | null;
  failures: DownloadFailure[];
  failures_total: number;
  elapsed_seconds?: number;
}

export interface DownloadStatusResponse {
  active: DownloadJob | null;
  last: DownloadJob | null;
  checked_at: string;
}

export interface CatalogResponse {
  schema_version: number;
  updated_at: string;
  packages: CatalogPackage[];
  bundles: CatalogBundle[];
  registries: Array<{ source: string; status: string; count?: number; error?: string }>;
}

export interface SkillSummary {
  id: string;
  name: string;
  description: string;
  priority: string;
  triggers: string[];
  enabled: boolean;
  origin: "official" | "custom";
  files: string[];
  lines: number;
  approx_tokens?: number;
  health_status?: "ok" | "warn";
}

export interface WorkflowItem {
  id: string;
  name: string;
  description: string;
  content: string;
}

export interface MemoryLink {
  id: number;
  direction: "outgoing" | "incoming";
  source_id: number;
  target_id: number;
  relation: string;
  note: string;
  peer_id: number;
  peer_title: string;
  peer_project: string;
}

export interface MemoryItem {
  id: number;
  project_name: string;
  title: string;
  category: string;
  tags: string[];
  summary: string;
  content: string;
  code_snippet: string;
  source_files: string[];
  usage_count: number;
  created_at: string;
  updated_at: string;
  links?: MemoryLink[];
}

export interface GraphData {
  nodes: Array<{
    id: number;
    title: string;
    project_name: string;
    category: string;
    tags: string[];
    usage_count: number;
  }>;
  edges: Array<{
    source_id: number;
    target_id: number;
    relation: string;
    note: string;
  }>;
}

export interface HubConfig {
  github_repo: string;
  branch: string;
  api_base: string;
  raw_base: string;
  github_token: string;
  has_github_token: boolean;
  extra_registries: string[];
}

export interface ReleaseInfo {
  configured: boolean;
  offline: boolean;
  github_repo?: string;
  local_version: string;
  latest_version: string;
  update_available: boolean;
  changelog: string;
  release_url: string;
  message?: string;
}
