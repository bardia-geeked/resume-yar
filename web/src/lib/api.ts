const TOKEN_KEY = "resumeyar_token";

export function getToken(): string | null {
  return localStorage.getItem(TOKEN_KEY);
}

export function setToken(token: string) {
  localStorage.setItem(TOKEN_KEY, token);
}

export function clearToken() {
  localStorage.removeItem(TOKEN_KEY);
}

export class ApiError extends Error {
  status: number;
  constructor(status: number, message: string) {
    super(message);
    this.status = status;
  }
}

export async function api<T>(path: string, init: RequestInit = {}): Promise<T> {
  const token = getToken();
  const headers = new Headers(init.headers);
  if (!headers.has("Content-Type") && init.body) {
    headers.set("Content-Type", "application/json");
  }
  if (token) headers.set("Authorization", `Bearer ${token}`);
  const res = await fetch(path, { ...init, headers });
  if (!res.ok) {
    let detail = "خطایی رخ داد";
    try {
      const data = await res.json();
      detail = data.detail || detail;
    } catch {
      /* ignore */
    }
    throw new ApiError(res.status, typeof detail === "string" ? detail : "خطایی رخ داد");
  }
  if (res.status === 204) return undefined as T;
  return res.json() as Promise<T>;
}

export type TokenResponse = { access_token: string; token_type: string };
export type Usage = {
  spent_usd_today: number;
  daily_cap_usd: number;
  remaining_usd_today: number;
  runs_last_hour: number;
  rate_limit_per_hour: number;
};

export type LlmSettings = {
  configured: boolean;
  source: "user" | "server" | "unconfigured";
  has_api_key: boolean;
  api_key_masked?: string | null;
  base_url: string;
  model: string;
  model_strong: string;
  using_user_settings: boolean;
};

export type LlmSettingsUpdate = {
  api_key?: string;
  base_url?: string;
  model?: string;
  model_strong?: string;
  clear_api_key?: boolean;
};

export type LlmSettingsTest = {
  api_key?: string;
  base_url?: string;
  model?: string;
};

export type User = { id: number; email: string; usage?: Usage; llm?: LlmSettings };

export function signup(email: string, password: string) {
  return api<TokenResponse>("/api/auth/signup", {
    method: "POST",
    body: JSON.stringify({ email, password }),
  });
}

export function login(email: string, password: string) {
  return api<TokenResponse>("/api/auth/login", {
    method: "POST",
    body: JSON.stringify({ email, password }),
  });
}

export function me() {
  return api<User>("/api/auth/me");
}

export function getLlmSettings() {
  return api<LlmSettings>("/api/settings/llm");
}

export function updateLlmSettings(body: LlmSettingsUpdate) {
  return api<LlmSettings>("/api/settings/llm", {
    method: "PUT",
    body: JSON.stringify(body),
  });
}

export function resetLlmSettings() {
  return api<LlmSettings>("/api/settings/llm", {
    method: "DELETE",
  });
}

export function testLlmSettings(body?: LlmSettingsTest) {
  return api<{ ok: boolean; model: string; message: string }>("/api/settings/llm/test", {
    method: "POST",
    body: JSON.stringify(body || {}),
  });
}

export async function downloadSamplePdf() {
  const token = getToken();
  const res = await fetch("/api/pdf/sample", {
    headers: token ? { Authorization: `Bearer ${token}` } : {},
  });
  if (!res.ok) throw new ApiError(res.status, "دانلود PDF ناموفق بود");
  const blob = await res.blob();
  const url = URL.createObjectURL(blob);
  window.open(url, "_blank");
}

export async function downloadResumePdf(jobId: number) {
  const token = getToken();
  const res = await fetch(`/api/jobs/${jobId}/resume.pdf`, {
    headers: token ? { Authorization: `Bearer ${token}` } : {},
  });
  if (!res.ok) throw new ApiError(res.status, "دانلود رزومه ناموفق بود");
  const blob = await res.blob();
  const url = URL.createObjectURL(blob);
  window.open(url, "_blank");
}
