export async function requestJson<T = unknown>(
  path: `/${string}`,
  options?: RequestInit,
  accessSecret?: string,
): Promise<T> {
  const headers = new Headers(options?.headers);
  headers.set("Accept", "application/json");
  if (accessSecret) headers.set("Authorization", `Bearer ${accessSecret}`);
  const response = await fetch(`/api${path}`, { ...options, headers });
  if (!response.ok) {
    throw new ApiError(response.status);
  }
  return response.json();
}

export class ApiError extends Error {
  constructor(readonly status: number) {
    super(`API request failed (HTTP ${status}).`);
  }
}

export async function checkApiHealth(signal?: AbortSignal): Promise<void> {
  const data = await requestJson("/health", { signal, cache: "no-store" });
  if (
    typeof data !== "object" ||
    data === null ||
    !("status" in data) ||
    data.status !== "ok"
  ) {
    throw new Error("Unexpected API health response.");
  }
}
