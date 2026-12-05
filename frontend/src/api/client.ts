async function requestJson(path: `/${string}`, options?: RequestInit): Promise<unknown> {
  const response = await fetch(`/api${path}`, options);
  if (!response.ok) {
    throw new Error(`API request failed (HTTP ${response.status}).`);
  }
  return response.json();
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
