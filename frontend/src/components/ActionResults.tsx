import type { ReactNode } from "react";
import type { StudentView } from "../types/session";

export default function ActionResults({ results, children }: { results: StudentView["results"]; children?: ReactNode }) {
  return (
    <section className="room-pane results-pane" aria-labelledby="results-heading">
      <h2 id="results-heading">Action results</h2>
      {results.length === 0 ? <p className="muted">Decision outcomes will appear here.</p> : (
        <ol className="result-list">
          {results.map((result) => (
            <li key={result.id}>
              <h3>{result.optionLabel}</h3>
              <p>{result.explanation}</p>
              {result.effects.length > 0 && (
                <ul>{result.effects.map((effect, index) => <li key={index}>{effect}</li>)}</ul>
              )}
            </li>
          ))}
        </ol>
      )}
      {children}
    </section>
  );
}
