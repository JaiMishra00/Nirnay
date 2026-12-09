import type { StudentView } from "../types/session";

export default function ActionResults({ results }: { results: StudentView["results"] }) {
  return results.length === 0 ? <p className="muted">Decision outcomes will appear here.</p> : (
    <ol className="result-list" aria-label="Committed decisions">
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
  );
}
