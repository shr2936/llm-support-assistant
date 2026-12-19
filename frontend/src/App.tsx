import { useEffect, useState } from "react";
import { getHealth } from "./api";
import { DraftView } from "./DraftView";
import { QualityView } from "./QualityView";
import { ReviewView } from "./ReviewView";
import type { Health } from "./types";

const VIEWS = { draft: "Draft", review: "Review queue", quality: "Quality" } as const;
type View = keyof typeof VIEWS;

export function App() {
  const [view, setView] = useState<View>("draft");
  const [health, setHealth] = useState<Health | null>(null);
  const [offline, setOffline] = useState(false);

  useEffect(() => {
    getHealth().then(setHealth, () => setOffline(true));
  }, []);

  return (
    <>
      <header>
        <h1>LLM support assistant</h1>
        <nav aria-label="Views">
          {(Object.keys(VIEWS) as View[]).map((key) => (
            <button key={key} type="button" aria-current={view === key ? "page" : undefined} onClick={() => setView(key)}>
              {VIEWS[key]}
            </button>
          ))}
        </nav>
        {health && (
          <span className="provider">
            {health.provider_label} · {health.chunks} sections · synthetic data
          </span>
        )}
      </header>
      <main>
        {offline && <p role="alert">Cannot reach the API. Is the backend running?</p>}
        {/* The draft view stays mounted so switching tabs does not abort or lose a draft. */}
        <div hidden={view !== "draft"}>
          <DraftView />
        </div>
        {view === "review" && <ReviewView />}
        {view === "quality" && <QualityView />}
      </main>
    </>
  );
}
