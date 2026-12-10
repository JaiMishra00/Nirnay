import { useEffect, useRef, useState } from "react";
import { ApiError } from "../api/client";
import { rewindSession, type RewindCommand } from "../api/rewind";
import { getSession, readSessionAccess } from "../api/sessions";
import type { StudentView } from "../types/session";

export default function RewindDialog({ view, onViewChange, onClose }: {
  view: StudentView;
  onViewChange: (view: StudentView) => void;
  onClose: () => void;
}) {
  const dialog = useRef<HTMLDialogElement>(null);
  const inFlight = useRef(false);
  const [pending, setPending] = useState(false);
  const [selected, setSelected] = useState(view.checkpoints.at(-1)?.id ?? "");
  const [retry, setRetry] = useState<RewindCommand>();
  const [error, setError] = useState("");

  useEffect(() => {
    const element = dialog.current;
    element?.showModal();
    return () => element?.close();
  }, []);

  async function confirm() {
    if (inFlight.current || !selected) return;
    const access = readSessionAccess();
    if (access?.sessionId !== view.sessionId) {
      setError("Reopen this session from the Case Library.");
      return;
    }
    const command = retry ?? { requestId: crypto.randomUUID(), expectedRevision: view.revision, checkpointId: selected };
    inFlight.current = true;
    setPending(true);
    setError("");
    try {
      onViewChange(await rewindSession(access, command));
      onClose();
    } catch (issue) {
      if (issue instanceof ApiError && issue.code === "stale_revision") {
        try {
          const updated = await getSession(access, AbortSignal.timeout(10000));
          onViewChange(updated);
          setSelected(updated.checkpoints.at(-1)?.id ?? "");
          setRetry(undefined);
          setError("The session changed. Choose a checkpoint from the refreshed timeline.");
        } catch {
          setError("Could not refresh this session. Close the dialog and reload the room.");
        }
      } else if (!(issue instanceof ApiError) || !issue.code || issue.code === "command_pending") {
        setRetry(command);
        setError("The server did not confirm rewind. Retry this request to check its status.");
      } else {
        setRetry(undefined);
        setError(issue.message);
      }
    } finally {
      inFlight.current = false;
      setPending(false);
    }
  }

  return (
    <dialog ref={dialog} className="room-pane rewind-dialog" aria-labelledby="rewind-heading"
      onCancel={(event) => { event.preventDefault(); if (!inFlight.current) onClose(); }}>
      <h2 id="rewind-heading">Rewind to a round opening</h2>
      <p>Your room will return to this opening. The activity log will keep earlier attempts, and your private notes will carry forward.</p>
      <form onSubmit={(event) => { event.preventDefault(); void confirm(); }}>
        <label className="form-field">Round opening
          <select value={selected} disabled={pending || Boolean(retry)} onChange={(event) => setSelected(event.target.value)}>
            {view.checkpoints.map((checkpoint, index) =>
              <option key={checkpoint.id} value={checkpoint.id}>Round {index + 1} · {checkpoint.roundTitle ?? checkpoint.roundId}</option>)}
          </select>
        </label>
        {error && <p className="notice" role="alert">{error}</p>}
        <div className="button-row">
          <button type="button" disabled={pending} onClick={onClose}>Cancel</button>
          <button type="submit" className="primary-button" disabled={pending || !selected}>
            {pending ? "Rewinding…" : retry ? "Retry request" : "Confirm rewind"}
          </button>
        </div>
      </form>
    </dialog>
  );
}
