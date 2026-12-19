import { useEffect, useState } from "react";
import { getMetrics } from "./api";
import type { Metrics } from "./types";

const percent = (part: number, whole: number) => (whole ? `${Math.round((100 * part) / whole)}%` : "n/a");

export function QualityView() {
  const [metrics, setMetrics] = useState<Metrics | null>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    getMetrics().then(setMetrics, (failure: Error) => setError(failure.message));
  }, []);

  if (!metrics) return <p role={error ? "alert" : "status"}>{error || "Loading..."}</p>;
  const { outcomes, reviewed_drafts: reviewed, mean_edit_change: change } = metrics;

  const tiles = [
    { label: "Approved unchanged", value: percent(outcomes.approved, reviewed), note: `${outcomes.approved} of ${reviewed} reviewed drafts` },
    { label: "Abstention rate", value: percent(metrics.abstained, metrics.total), note: `${metrics.abstained} of ${metrics.total} tickets` },
    { label: "Abstentions confirmed", value: percent(metrics.abstentions_confirmed, metrics.abstentions_reviewed), note: `${metrics.abstentions_confirmed} of ${metrics.abstentions_reviewed} reviewed` },
    { label: "Text changed per edit", value: change === null ? "n/a" : `${Math.round(100 * change)}%`, note: `${outcomes.edited} edited drafts` },
    { label: "Waiting for review", value: String(metrics.pending), note: "in the queue" },
  ];

  return (
    <>
      <dl className="tiles">
        {tiles.map((t) => (
          <div key={t.label} className="card">
            <dt>{t.label}</dt>
            <dd>{t.value}</dd>
            <dd className="note">{t.note}</dd>
          </div>
        ))}
      </dl>
      <div className="columns">
        <Bars title="Review outcomes (drafts)" counts={{ Approved: outcomes.approved, Edited: outcomes.edited, Rejected: outcomes.rejected }} />
        <Bars title="Problems reported" counts={metrics.reasons} />
        <Bars title="Most cited articles" counts={metrics.cited_articles} />
      </div>
    </>
  );
}

/** Single-series bars: one hue, each row labelled with its value, so no legend or tooltip is needed. */
function Bars({ title, counts }: { title: string; counts: Record<string, number> }) {
  const entries = Object.entries(counts);
  const max = Math.max(1, ...entries.map(([, v]) => v));
  return (
    <section className="card">
      <h2>{title}</h2>
      {entries.length === 0 && <p>Nothing yet.</p>}
      <ul className="bars">
        {entries.map(([name, value]) => (
          <li key={name}>
            <span>{name.replace(/_/g, " ")}</span>
            <span className="track" aria-hidden="true">
              <span style={{ width: `${(100 * value) / max}%` }} />
            </span>
            <span>{value}</span>
          </li>
        ))}
      </ul>
    </section>
  );
}
