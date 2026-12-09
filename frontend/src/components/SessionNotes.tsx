import { useEffect, useEffectEvent, useRef, useState } from "react";
import { getNotes, readSessionAccess, saveNotes } from "../api/sessions";

export function useSessionNotes(sessionId: string) {
  const [text, setText] = useState("");
  const [revision, setRevision] = useState<number>();
  const [error, setError] = useState("");
  const [pending, setPending] = useState(false);
  const [savedText, setSavedText] = useState("");
  const [attempt, setAttempt] = useState(0);
  const inFlight = useRef(false);
  const dirty = text !== savedText;

  useEffect(() => {
    const access = readSessionAccess();
    if (access?.sessionId !== sessionId) return;
    const controller = new AbortController();
    void getNotes(access, controller.signal).then((notes) => {
      if (controller.signal.aborted) return;
      let existing = notes.text;
      if (notes.revision === 0 && access.accessSecret) {
        try { existing = window.localStorage.getItem("decision-room.notes." + sessionId) ?? existing; }
        catch { /* Browser storage may be disabled. */ }
      }
      setText(existing);
      setRevision(notes.revision);
      setSavedText(notes.text);
      setError("");
    }, () => { if (!controller.signal.aborted) setError("Could not load saved notes."); });
    return () => controller.abort();
  }, [sessionId, attempt]);

  async function persist(nextText: string) {
    const access = readSessionAccess();
    if (inFlight.current || revision === undefined || access?.sessionId !== sessionId) return false;
    inFlight.current = true;
    setPending(true);
    setError("");
    try {
      const saved = await saveNotes(access, { text: nextText, revision });
      setRevision(saved.revision);
      setText((current) => current === text ? saved.text : current);
      setSavedText(saved.text);
      return true;
    } catch (issue) {
      setError(issue instanceof Error ? issue.message : "Could not save notes.");
      return false;
    } finally {
      inFlight.current = false;
      setPending(false);
    }
  }

  const saveLatest = useEffectEvent(() => { void persist(text); });
  useEffect(() => {
    if (!dirty || pending || error || revision === undefined) return;
    const timer = window.setTimeout(() => saveLatest(), 600);
    return () => window.clearTimeout(timer);
  }, [dirty, error, pending, revision, text]);

  return {
    text, error, pending, dirty, loaded: revision !== undefined,
    update: setText,
    save: () => persist(text),
    append(note: string) {
      const next = [text.trimEnd(), note].filter(Boolean).join("\n\n");
      if (next.length > 12000) {
        setError("This note would exceed the 12,000-character limit. Shorten your notes first.");
        return Promise.resolve(false);
      }
      return persist(next);
    },
    reload() { setAttempt((previous) => previous + 1); },
  };
}

export default function SessionNotes({ notes }: { notes: ReturnType<typeof useSessionNotes> }) {
  return <div className="pane-body">
    <label className="form-field">Private notes for this simulation
      <textarea rows={8} value={notes.text} maxLength={12000} disabled={!notes.loaded}
        onChange={(event) => notes.update(event.target.value)}
        onBlur={() => { if (notes.dirty && !notes.error) void notes.save(); }} />
    </label>
    <div className="button-row">
      <button disabled={!notes.loaded || !notes.dirty || notes.pending} onClick={() => void notes.save()}>Save notes</button>
      {notes.error && <button disabled={notes.pending} onClick={notes.reload}>Reload saved notes</button>}
    </div>
    {notes.error ? <p role="alert">{notes.error}</p> : <p className="muted" role="status">
      {notes.pending ? "Saving notes…" : notes.dirty ? "Unsaved changes" : notes.loaded ? "Notes saved with this simulation." : "Loading notes…"}
    </p>}
  </div>;
}
