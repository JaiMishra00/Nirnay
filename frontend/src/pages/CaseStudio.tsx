import { useEffect, useRef, useState, type FormEvent } from "react";
import { listCases, type CaseCard } from "../api/cases";
import { ApiError, isScripted } from "../api/client";
import { getModelStatus } from "../api/messages";
import { assignCase } from "../api/accounts";
import { startSession } from "../api/sessions";
import { createDraft, generateDraft, getDraft, getStakeholderTemplates, publishDraft, saveDraft } from "../api/studio";
import CaseReview, { ProfessorEditor } from "../components/CaseReview";
import type { Candidate, Draft, DraftCommand, ProfessorFields } from "../types/studio";
import type { ModelMode, StudentView } from "../types/session";

type Operation = "generate" | "edit" | "publish";
type Attempt = { operation: Operation; payload: DraftCommand };
const initialInputs: ProfessorFields = { dilemma: "", learningObjectives: [], teachingNotes: "" };
const statusText: Record<Operation, string> = { generate: "Generating draft…", edit: "Saving changes…", publish: "Publishing case…" };

export default function CaseStudio({ onStart }: { onStart: (view: StudentView) => void }) {
  const [sourceMode, setSourceMode] = useState<"pdf" | "copy">("pdf");
  const [cases, setCases] = useState<CaseCard[]>();
  const [casesError, setCasesError] = useState(false);
  const [casesAttempt, setCasesAttempt] = useState(0);
  const [file, setFile] = useState<File>();
  const [sourceVersionId, setSourceVersionId] = useState("");
  const [draft, setDraft] = useState<Draft>();
  const [candidate, setCandidate] = useState<Candidate | null>(null);
  const [inputs, setInputs] = useState<ProfessorFields>(initialInputs);
  const [dirty, setDirty] = useState(false);
  const [pending, setPending] = useState("");
  const [error, setError] = useState("");
  const [fields, setFields] = useState<ApiError["fields"]>([]);
  const [assigned, setAssigned] = useState(false);
  const publishedId = draft?.publishedVersionId ?? "";
  const [retry, setRetry] = useState<Attempt>();
  const [editorVersion, setEditorVersion] = useState(0);
  const [ready, setReady] = useState(isScripted() || !new URLSearchParams(location.search).has("draft"));
  const [templates, setTemplates] = useState<Record<string, string>>();
  const [templateError, setTemplateError] = useState(false);
  const [templateAttempt, setTemplateAttempt] = useState(0);
  const [modelMode, setModelMode] = useState<ModelMode>();
  const running = useRef(false);
  const intakeRequest = useRef<string>(undefined);

  useEffect(() => {
    const controller = new AbortController();
    void getModelStatus(controller.signal).then(({ mode }) => {
      if (!controller.signal.aborted) setModelMode(mode);
    }, () => {});
    return () => controller.abort();
  }, []);

  useEffect(() => {
    const controller = new AbortController();
    setTemplateError(false);
    void getStakeholderTemplates(controller.signal).then(
      (items) => { if (!controller.signal.aborted) setTemplates(items); },
      () => { if (!controller.signal.aborted) setTemplateError(true); },
    );
    return () => controller.abort();
  }, [templateAttempt]);

  function applyDraft(value: Draft, reset = true) {
    setDraft(value);
    setCandidate(value.candidate);
    setInputs(value.professorInputs);
    setDirty(false);
    if (reset) setEditorVersion((version) => version + 1);
  }

  useEffect(() => {
    const id = isScripted() ? null : new URLSearchParams(location.search).get("draft");
    if (!id) return;
    const controller = new AbortController();
    void getDraft(id, controller.signal).then(
      (value) => { if (!controller.signal.aborted) { applyDraft(value); setReady(true); } },
      () => { if (!controller.signal.aborted) { setError("Could not load this draft."); setReady(true); } },
    );
    return () => controller.abort();
  }, []);

  useEffect(() => {
    if (sourceMode !== "copy") return;
    const controller = new AbortController();
    void listCases(controller.signal).then(
      (items) => {
        if (controller.signal.aborted) return;
        setCases(items);
        setSourceVersionId((previous) => previous || items[0]?.caseVersionId || "");
      },
      () => { if (!controller.signal.aborted) setCasesError(true); },
    );
    return () => controller.abort();
  }, [sourceMode, casesAttempt]);

  function showError(issue: unknown) {
    if (issue instanceof ApiError) setFields(issue.fields);
    setError(issue instanceof Error ? issue.message : "The operation failed. Try again.");
  }

  async function intake(event: FormEvent) {
    event.preventDefault();
    if (running.current || (sourceMode === "pdf" ? !file : !sourceVersionId)) return;
    running.current = true;
    setPending("Saving intake…");
    setError("");
    setFields([]);
    try {
      const form = new FormData();
      if (sourceMode === "pdf" && file) form.append("pdf", file);
      else form.append("sourceVersionId", sourceVersionId);
      intakeRequest.current ??= crypto.randomUUID();
      form.append("requestId", intakeRequest.current);
      form.append("teachingNotes", inputs.teachingNotes);
      form.append("learningObjectives", inputs.learningObjectives.join("\n"));
      form.append("dilemma", inputs.dilemma);
      const value = await createDraft(form);
      if (!isScripted()) history.replaceState(null, "", `/studio?draft=${encodeURIComponent(value.id)}`);
      applyDraft(value);
    } catch (issue) {
      showError(issue);
      if (issue instanceof ApiError && issue.status < 500) intakeRequest.current = undefined;
    } finally {
      running.current = false;
      setPending("");
    }
  }

  async function run(operation: Operation) {
    if (!draft || running.current || (operation === "edit" && !candidate)) return;
    running.current = true;
    setPending(statusText[operation]);
    setError("");
    setFields([]);
    const payload = retry?.operation === operation ? retry.payload
      : { requestId: crypto.randomUUID(), expectedRevision: draft.revision };
    try {
      if (operation === "generate") applyDraft(await generateDraft(draft.id, payload));
      if (operation === "edit" && candidate) {
        const { dilemma, learningObjectives, teachingNotes } = inputs;
        applyDraft(await saveDraft(draft.id, { ...payload, candidate, dilemma, learningObjectives, teachingNotes }), false);
      }
      if (operation === "publish") {
        const published = await publishDraft(draft.id, payload);
        applyDraft({ ...draft, status: "published", publishedVersionId: published.caseVersionId }, false);
      }
      setRetry(undefined);
    } catch (issue) {
      showError(issue);
      if (!(issue instanceof ApiError) || !issue.code || issue.code === "command_pending") setRetry({ operation, payload });
      else setRetry(undefined);
    } finally {
      running.current = false;
      setPending("");
    }
  }

  async function play() {
    if (running.current) return;
    running.current = true;
    setPending("Starting simulation…");
    try {
      const session = await startSession(publishedId);
      onStart(session.view);
    } catch (issue) {
      showError(issue);
    } finally {
      running.current = false;
      setPending("");
    }
  }

  async function assign() {
    if (running.current || !publishedId) return;
    running.current = true;
    setPending("Assigning case…");
    setError("");
    try {
      await assignCase(publishedId);
      setAssigned(true);
    } catch (issue) {
      showError(issue);
    } finally {
      running.current = false;
      setPending("");
    }
  }

  function changeInputs(value: ProfessorFields) {
    intakeRequest.current = undefined;
    setInputs(value);
    setDirty(true);
  }

  const locked = Boolean(pending || retry);
  const nonProfessorErrors = fields.filter((item) => !item.field.startsWith("professorInputs."));
  return (
    <main className="page">
      <div className="library-heading">
        <div><h1>Case Studio</h1><p className="muted">Prepare, review and publish a simulation.</p></div>
        {draft && <a className="button-link" href="/studio">Start another draft</a>}
      </div>
      {error && <div className="empty-state" role="alert">
        {error}
        {nonProfessorErrors.length > 0 && <ul>{nonProfessorErrors.map(({ field, message }, i) =>
          <li key={i}><code>{field}</code> · {message}</li>)}</ul>}
        {draft && !retry && <p><a href={location.href}>Reload draft</a></p>}
      </div>}
      {pending && <p role="status">{pending}</p>}
      {!ready ? <p role="status">Loading draft…</p> : !draft ? (
        <section className="library-panel studio-panel">
          <div className="panel-bar"><h2>Draft intake</h2></div>
          <form className="studio-body" onSubmit={(event) => void intake(event)}>
            <fieldset disabled={Boolean(pending)}>
              <legend>Source material</legend>
              <label><input type="radio" name="source" checked={sourceMode === "pdf"}
                onChange={() => { intakeRequest.current = undefined; setSourceMode("pdf"); }} /> Upload a PDF</label>{" "}
              <label><input type="radio" name="source" checked={sourceMode === "copy"}
                onChange={() => { intakeRequest.current = undefined; setSourceMode("copy"); }} /> Copy a published case</label>
              {sourceMode === "pdf" ? <label className="form-field"><span>Text-based PDF</span>
                <input type="file" accept=".pdf,application/pdf" required
                  onChange={(event) => { intakeRequest.current = undefined; setFile(event.target.files?.[0]); }} />
                <small className="muted">Up to 10 MB and 20 pages.</small>
              </label> : <label className="form-field"><span>Published case</span>
                <select value={sourceVersionId} required onChange={(event) => {
                  intakeRequest.current = undefined;
                  setSourceVersionId(event.target.value);
                }}>
                  <option value="">{cases ? "Select a case" : "Loading cases…"}</option>
                  {cases?.map((item) => <option key={item.caseVersionId} value={item.caseVersionId}>{item.title}</option>)}
                </select>
                {casesError && <button type="button" onClick={() => {
                  setCasesError(false);
                  setCasesAttempt((value) => value + 1);
                }}>Retry case list</button>}
              </label>}
            </fieldset>
            <fieldset disabled={Boolean(pending)}>
              <legend>Professor inputs</legend>
              <ProfessorEditor values={inputs} onChange={changeInputs} errors={fields} />
            </fieldset>
            <button type="submit" className="primary-button" disabled={Boolean(pending)}>Save intake</button>
          </form>
        </section>
      ) : draft.status === "intake" ? (
        <section className="library-panel studio-panel">
          <div className="panel-bar"><h2>Draft intake saved</h2></div>
          <div className="studio-body">
            {draft.sourceVersionId ? <p>This creates an editable copy of the published case.</p>
              : <p>{modelMode === "ollama" ? "Generating sends extracted PDF text and professor inputs to Ollama on this machine."
                : modelMode === "fake" ? "Draft generation runs locally using the fake model."
                : "Generating sends extracted PDF text and professor inputs to the configured model provider."}</p>}
            <button className="primary-button" disabled={Boolean(pending)} onClick={() => void run("generate")}>
              {retry ? "Check generation status" : "Generate draft"}
            </button>
          </div>
        </section>
      ) : draft.status === "published" ? (
        <section className="library-panel studio-panel">
          <div className="panel-bar"><h2>Case published</h2></div>
          <div className="studio-body">
            <p>{candidate?.title} is available in the Case Library.</p>
            <div className="button-row">
              {publishedId && <button className="primary-button" disabled={Boolean(pending)} onClick={() => void play()}>Play published case</button>}
              {publishedId && <button disabled={Boolean(pending) || assigned} onClick={() => void assign()}>
                {assigned ? "Assigned to my class" : "Assign to my class"}
              </button>}
              <a href="/">Open Case Library</a>
            </div>
          </div>
        </section>
      ) : candidate && (
        <div className="studio-grid">
          <section className="library-panel studio-panel">
            <div className="panel-bar"><h2>Review draft</h2><span className="mono muted">Revision {draft.revision}</span></div>
            <div className="studio-body">
              <fieldset disabled={locked} key={editorVersion}>
                <legend>Case editor</legend>
                {templateError && <p role="alert">Could not load stakeholder templates. <button type="button"
                  onClick={() => setTemplateAttempt((value) => value + 1)}>Retry</button></p>}
                <CaseReview templates={templates} candidate={candidate} sourcePages={draft.professorInputs.extractedPages} errors={fields}
                  onChange={(value) => { setCandidate(value); setDirty(true); }} />
                <details className="editor-group"><summary>Private professor inputs</summary>
                  <ProfessorEditor values={inputs} onChange={changeInputs} errors={fields} />
                </details>
              </fieldset>
              <div className="button-row">
                {retry ? <button className="primary-button" disabled={Boolean(pending)}
                  onClick={() => void run(retry.operation)}>Check request status</button> : <>
                  <button disabled={Boolean(pending) || !dirty} onClick={() => void run("edit")}>Save edits</button>
                  <button className="primary-button" disabled={Boolean(pending) || dirty}
                    onClick={() => void run("publish")}>Approve and publish</button>
                </>}
              </div>
              {dirty && <p className="muted">Save your edits before publishing.</p>}
            </div>
          </section>
          <section className="library-panel studio-panel studio-preview">
            <div className="panel-bar"><h2>Student preview</h2></div>
            <div className="studio-body">
              <h2>{candidate.title}</h2><p>{candidate.brief}</p><h3>Decision dilemma</h3><p>{candidate.publicDilemma}</p>
              <h3>Opening round</h3><p>{candidate.rounds[0]?.brief}</p>
              <h3>Stakeholders</h3>
              <ul>{candidate.stakeholders.map((person, index) => <li key={index}>{person.displayName} · {person.role}</li>)}</ul>
            </div>
          </section>
        </div>
      )}
    </main>
  );
}
