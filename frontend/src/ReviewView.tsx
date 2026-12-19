import { useCallback, useEffect, useState } from "react";
import { getPending, submitReview } from "./api";
import { CitedText } from "./CitedText";
import { Sources, useCitation } from "./Sources";
import type { Decision, Draft } from "./types";

const REASONS = {
  wrong_source: "Wrong source",
  inaccurate: "Inaccurate",
  incomplete: "Incomplete",
  tone: "Tone",
  missing_article: "Missing article",
  other: "Other",
};

export function ReviewView() {
  const [queue, setQueue] = useState<Draft[] | null>(null);
  const [selected, setSelected] = useState<number | null>(null);
  const [error, setError] = useState("");

  const refresh = useCallback(async () => {
    try {
      setQueue(await getPending());
    } catch (failure) {
      setError((failure as Error).message);
    }
  }, []);

  useEffect(() => {
    void refresh();
  }, [refresh]);

  if (!queue) return <p role={error ? "alert" : "status"}>{error || "Loading..."}</p>;
  const current = queue.find((d) => d.id === selected) ?? queue[0];

  return (
    <div className="columns">
      <section className="card">
        <h2>Waiting for review ({queue.length})</h2>
        {queue.length === 0 && <p>The queue is empty.</p>}
        <ul className="queue">
          {queue.map((d) => (
            <li key={d.id}>
              <button type="button" aria-current={d.id === current.id} onClick={() => setSelected(d.id)}>
                #{d.id} {d.subject}
                {d.abstained && <span className="tag">no draft</span>}
              </button>
            </li>
          ))}
        </ul>
        {error && <p role="alert">{error}</p>}
      </section>
      {current && (
        <ReviewItem
          key={current.id}
          item={current}
          onDecide={async (decision, text, reason) => {
            setError("");
            try {
              await submitReview(current.id, decision, text, reason);
            } catch (failure) {
              setError((failure as Error).message);
            }
            await refresh();
          }}
        />
      )}
    </div>
  );
}

function ReviewItem({
  item,
  onDecide,
}: {
  item: Draft;
  onDecide: (decision: Decision, text: string, reason: string) => Promise<void>;
}) {
  const [text, setText] = useState(item.draft);
  const [reason, setReason] = useState("");
  const [busy, setBusy] = useState(false);
  const { active, cite } = useCitation();
  const changed = text.trim() !== "" && text.trim() !== item.draft;

  async function decide(decision: Decision) {
    setBusy(true);
    await onDecide(decision, text, reason);
    setBusy(false);
  }

  return (
    <article className="card" aria-label={`Draft ${item.id}`}>
      <h2>{item.subject}</h2>
      <p className="ticket-body">{item.body}</p>
      {item.abstained ? (
        <p className="status abstained">
          The assistant did not draft a reply. Approve to confirm that was right, or write the reply and save it.
        </p>
      ) : (
        <>
          <h3>Proposed reply</h3>
          <CitedText text={item.draft} sources={item.sources} onCite={cite} />
        </>
      )}
      <label>
        Reply text (edit before saving)
        <textarea value={text} rows={9} maxLength={8000} onChange={(e) => setText(e.target.value)} />
      </label>
      <label>
        Problem found (optional)
        <select value={reason} onChange={(e) => setReason(e.target.value)}>
          <option value="">None</option>
          {Object.entries(REASONS).map(([value, label]) => (
            <option key={value} value={value}>
              {label}
            </option>
          ))}
        </select>
      </label>
      <div className="actions">
        <button type="button" className="primary" disabled={busy || changed} onClick={() => decide("approve")}>
          Approve
        </button>
        <button type="button" disabled={busy || !changed} onClick={() => decide("edit")}>
          Save edit
        </button>
        <button type="button" disabled={busy} onClick={() => decide("reject")}>
          Reject
        </button>
      </div>
      <Sources sources={item.sources} active={active} />
    </article>
  );
}
