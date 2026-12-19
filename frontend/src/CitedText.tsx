import type { Source } from "./types";

/** Renders [n] markers as buttons. A marker with no matching source is called out, never linked. */
export function CitedText({ text, sources, onCite }: { text: string; sources: Source[]; onCite: (n: number) => void }) {
  return (
    <div className="draft-text">
      {text.split(/(\[\d{1,2}\])/).map((part, i) => {
        const n = Number(/^\[(\d+)\]$/.exec(part)?.[1]);
        if (!n) return part;
        const source = sources.find((s) => s.n === n);
        return source ? (
          <button
            key={i}
            type="button"
            className="cite"
            aria-label={`Source ${n}: ${source.article}, ${source.section}`}
            onClick={() => onCite(n)}
          >
            {n}
          </button>
        ) : (
          <mark key={i} title="No such source">
            {part}
          </mark>
        );
      })}
    </div>
  );
}
