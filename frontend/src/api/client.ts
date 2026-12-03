const BASE_URL = import.meta.env.VITE_API_URL ?? "http://localhost:8000";

export function getApiKey(): string {
  return localStorage.getItem("study_brain_api_key") ?? "";
}

export function setApiKey(key: string): void {
  localStorage.setItem("study_brain_api_key", key);
}

export async function apiFetch<T>(
  path: string,
  options: RequestInit = {}
): Promise<T> {
  const headers = new Headers(options.headers);
  const key = getApiKey();
  if (key) {
    headers.set("X-API-Key", key);
  }
  if (!(options.body instanceof FormData) && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }

  const res = await fetch(`${BASE_URL}${path}`, { ...options, headers });
  if (!res.ok) {
    const text = await res.text();
    throw new Error(`API ${res.status}: ${text}`);
  }
  return res.json() as Promise<T>;
}
