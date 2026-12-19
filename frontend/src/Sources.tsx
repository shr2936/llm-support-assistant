import { useEffect, useRef, useState } from "react";
import type { Source } from "./types";

interface Citation {
  n: number;
  click: number; // makes re-clicking the same citation scroll to it again
}

export function useCitation() {
  const [active, setActive] = useState<Citation | null>(null);
  const cite = (n: number) => setActive((previous) => ({ n, click: (previous?.click ?? 0) + 1 }));
  return { active, cite, clear: () => setActive(null) };
}

export function Sources({ sources, active }: { sources: Source[]; active: Citation | null }) {
  const items = useRef(new Map<number, HTMLLIElement>());

  useEffect(() => {
    const element = active && items.current.get(active.n);
    element?.focus();
    element?.scrollIntoView?.({ block: "nearest" });
  }, [active]);

  if (!sources.length) return null;
  return (
    <section aria-label="Sources">
      <h3>Retrieved sources</h3>
      <ol className="sources">
        {sources.map((s) => (
          <li
            key={s.id}
            tabIndex={-1}
            className={active?.n === s.n ? "active" : undefined}
            ref={(el) => {
              if (el) items.current.set(s.n, el);
              else items.current.delete(s.n);
            }}
          >
            <strong>
              [{s.n}] {s.article}: {s.section}
            </strong>
            <p>{s.text}</p>
          </li>
        ))}
      </ol>
    </section>
  );
}
