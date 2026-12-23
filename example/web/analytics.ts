// Example frontend module: reads VITE_ANALYTICS_URL.
const endpoint = import.meta.env.VITE_ANALYTICS_URL;

export function track(event: string): void {
  if (!endpoint) return;
  void fetch(endpoint, { method: "POST", body: JSON.stringify({ event }) });
}
