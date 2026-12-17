function getSessionToken(): string {
  const meta = document.querySelector<HTMLMetaElement>('meta[name="hub-token"]');
  if (meta?.content) return meta.content;
  const fromStorage = sessionStorage.getItem("aiskillset_dev_token");
  if (fromStorage) return fromStorage;
  return (import.meta.env.VITE_HUB_TOKEN as string) || "";
}

export class HubApiError extends Error {
  constructor(
    public readonly status: number,
    message: string,
  ) {
    super(message);
    this.name = "HubApiError";
  }
}

export async function apiFetch<T>(path: string, init: RequestInit = {}): Promise<T> {
  const token = getSessionToken();
  const headers = new Headers(init.headers);
  if (token) headers.set("X-Hub-Token", token);
  if (!(init.body instanceof FormData) && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }

  const res = await fetch(path, { ...init, headers });
  const body = await res.json().catch(() => null);
  if (!res.ok) {
    const msg =
      body?.detail?.message ||
      body?.error?.message ||
      (typeof body?.detail === "string" ? body.detail : null) ||
      `HTTP ${res.status}`;
    throw new HubApiError(res.status, msg);
  }
  return body as T;
}
