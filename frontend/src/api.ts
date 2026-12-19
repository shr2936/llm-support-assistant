import { readEvents, type ServerEvent } from "./sse";
import type { Decision, Draft, Health, Metrics } from "./types";

async function json<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(path, init);
  if (!response.ok) {
    const detail = (await response.json().catch(() => null))?.detail;
    throw new Error(typeof detail === "string" ? detail : `Request failed (${response.status})`);
  }
  return response.json() as Promise<T>;
}

const post = (body: unknown): RequestInit => ({
  method: "POST",
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify(body),
});

export const getHealth = () => json<Health>("/api/health");
export const getPending = () => json<Draft[]>("/api/reviews?status=pending");
export const getMetrics = () => json<Metrics>("/api/metrics");
export const submitReview = (id: number, decision: Decision, text: string, reason: string) =>
  json<Draft>(`/api/reviews/${id}`, post({ decision, text, reason: reason || null }));

export async function* streamDraft(subject: string, body: string, signal: AbortSignal): AsyncGenerator<ServerEvent> {
  const response = await fetch("/api/drafts", { ...post({ subject, body }), signal });
  if (!response.ok || !response.body) throw new Error(`Request failed (${response.status})`);
  yield* readEvents(response.body);
}
