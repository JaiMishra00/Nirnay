import { useEffect, useRef, useState } from "react";
import { readSessionAccess } from "../api/sessions";
import { downloadTranscript } from "../api/transcripts";

export default function CompletionPanel({ sessionId }: { sessionId: string }) {
  const [pending, setPending] = useState(false);
  const [error, setError] = useState("");
  const inFlight = useRef<AbortController>(null);
  const heading = useRef<HTMLHeadingElement>(null);

  useEffect(() => {
    heading.current?.focus();
    return () => inFlight.current?.abort();
  }, []);

  async function download() {
    if (inFlight.current) return;
    const access = readSessionAccess();
    if (access?.sessionId !== sessionId) {
      setError("This session is no longer active in this browser. Reopen it from the Case Library.");
      return;
    }
    const controller = new AbortController();
    inFlight.current = controller;
    setPending(true);
    setError("");
    try {
      const file = await downloadTranscript(access, AbortSignal.any([controller.signal, AbortSignal.timeout(10000)]));
      if (controller.signal.aborted) return;
      const url = URL.createObjectURL(file);
      const link = document.createElement("a");
      link.href = url;
      link.download = "decision-room-transcript.md";
      link.click();
      window.setTimeout(() => URL.revokeObjectURL(url), 1000);
    } catch (error) {
      if (controller.signal.aborted) return;
      setError(error instanceof Error && error.name === "Error"
        ? error.message : "Could not download the transcript. Try again.");
    } finally {
      inFlight.current = null;
      if (!controller.signal.aborted) setPending(false);
    }
  }

  return (
    <section aria-labelledby="completion-heading">
      <h3 id="completion-heading" ref={heading} tabIndex={-1}>Simulation complete</h3>
      <button className="primary-button" type="button" disabled={pending} onClick={() => void download()}>
        {pending ? "Preparing transcript…" : "Download transcript"}
      </button>
      {error && <p role="alert">{error}</p>}
    </section>
  );
}
