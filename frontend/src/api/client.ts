let scriptedTransport: typeof fetch | undefined;

export function setScriptedTransport(transport: typeof fetch) {
  scriptedTransport = transport;
}

export const isScripted = () => scriptedTransport !== undefined;

export const request = (url: string, options?: RequestInit) =>
  (scriptedTransport ?? fetch)(url, options);

export async function requestJson<T = unknown>(
  path: `/${string}`,
  options?: RequestInit,
  accessSecret?: string,
): Promise<T> {
  const headers = new Headers(options?.headers);
  headers.set("Accept", "application/json");
  if (accessSecret) headers.set("Authorization", `Bearer ${accessSecret}`);
  const response = await request(`/api${path}`, { ...options, headers });
  if (!response.ok) {
    const body: unknown = await response.json().catch(() => null);
    const detail = body && typeof body === "object" && "detail" in body ? body.detail : null;
    if (detail && typeof detail === "object" && "code" in detail && "message" in detail &&
        typeof detail.code === "string" && typeof detail.message === "string") {
      const fields = "fields" in detail && Array.isArray(detail.fields)
        ? detail.fields.filter((entry) => typeof entry?.field === "string" && typeof entry?.message === "string")
        : [];
      throw new ApiError(response.status, detail.code, detail.message, fields);
    }
    throw new ApiError(response.status);
  }
  return response.status === 204 ? undefined as T : response.json();
}

export class ApiError extends Error {
  constructor(
    readonly status: number, readonly code?: string, message?: string,
    readonly fields: { field: string; message: string }[] = [],
  ) {
    super(message ?? `API request failed (HTTP ${status}).`);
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
