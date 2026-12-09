import { useEffect, useRef, useState } from "react";
import { ApiError } from "../api/client";
import {
  interpretStrategy, submitDecision, type InterpretStrategyRequest,
  type StrategyMapping, type SubmitDecisionRequest,
} from "../api/decisions";
import { getSession, readSessionAccess } from "../api/sessions";
import type { StudentView } from "../types/session";

type Command =
  | { kind: "interpret"; payload: InterpretStrategyRequest }
  | { kind: "submit"; payload: SubmitDecisionRequest }
  | { kind: "refresh" };

interface DecisionDialogProps {
  view: StudentView;
  onViewChange: (view: StudentView) => void;
  onClose: () => void;
}

export default function DecisionDialog({ view, onViewChange, onClose }: DecisionDialogProps) {
  const dialog = useRef<HTMLDialogElement>(null);
  const inFlight = useRef<AbortController>(null);
  const [mode, setMode] = useState<"option" | "strategy">("option");
  const [choice, setChoice] = useState<{ roundId: string; optionId: string }>();
  const [strategy, setStrategy] = useState("");
  const [rationale, setRationale] = useState("");
  const [proposal, setProposal] = useState<{ revision: number; mapping: StrategyMapping }>();
  const [pending, setPending] = useState<Command["kind"]>();
  const [retry, setRetry] = useState<Command>();
  const [issue, setIssue] = useState("");
  const round = view.currentRound;
  const mapping = proposal?.revision === view.revision ? proposal.mapping : undefined;
  const proposedOption = mapping?.status === "mapped"
    ? round.options.find((option) => option.id === mapping.optionId) : undefined;
  const chosenOption = choice?.roundId === round.id ? choice.optionId : undefined;
  const locked = Boolean(pending || retry) || view.status === "completed";

  useEffect(() => {
    const element = dialog.current;
    element?.showModal();
    return () => {
      inFlight.current?.abort();
      element?.close();
    };
  }, []);

  async function run(command: Command) {
    if (inFlight.current) return;
    const access = readSessionAccess();
    if (access?.sessionId !== view.sessionId) {
      setIssue("This session is no longer active in this browser. Reopen it from the Case Library.");
      return;
    }
    const controller = new AbortController();
    inFlight.current = controller;
    setPending(command.kind);
    setRetry(undefined);
    setIssue("");

    const refresh = async () => {
      setPending("refresh");
      setChoice(undefined);
      setProposal(undefined);
      try {
        const updated = await getSession(access, signalFor(10000));
        if (controller.signal.aborted) return;
        onViewChange(updated);
        if (updated.status === "completed") onClose();
        else setIssue("Session refreshed. Review the current round before making a decision.");
      } catch {
        if (controller.signal.aborted) return;
        setIssue("Could not refresh the session. Try again before making a decision.");
        setRetry({ kind: "refresh" });
      }
    };

    function signalFor(timeout: number) {
      return AbortSignal.any([controller.signal, AbortSignal.timeout(timeout)]);
    }

    try {
      if (command.kind === "refresh") {
        await refresh();
      } else if (command.kind === "interpret") {
        setProposal(undefined);
        const mapping = await interpretStrategy(access, command.payload, signalFor(130000));
        if (!controller.signal.aborted) setProposal({ revision: command.payload.expectedRevision, mapping });
      } else {
        const { view: updated } = await submitDecision(access, command.payload, signalFor(130000));
        if (controller.signal.aborted) return;
        onViewChange(updated);
        onClose();
      }
    } catch (error) {
      if (controller.signal.aborted) return;
      if (error instanceof ApiError && ["stale_revision", "stale_proposal", "session_completed"].includes(error.code ?? "")) {
        await refresh();
      } else if (!(error instanceof ApiError) || error.code === "command_pending" || (error.status >= 500 && !error.code)) {
        setRetry(command);
        setIssue("The server did not confirm the outcome. Retry this request to check its status.");
      } else {
        setIssue(error.message);
      }
    } finally {
      inFlight.current = null;
      if (!controller.signal.aborted) setPending(undefined);
    }
  }

  function commandFields() {
    return { requestId: crypto.randomUUID(), expectedRevision: view.revision };
  }

  function confirm() {
    const optionId = mode === "option" ? chosenOption : proposedOption?.id;
    if (locked || !optionId || !rationale.trim()) return;
    void run({
      kind: "submit",
      payload: {
        ...commandFields(),
        roundId: round.id,
        optionId,
        rationale: rationale.trim(),
        ...(mode === "strategy" && mapping?.status === "mapped" ? { proposalId: mapping.proposalId } : {}),
      },
    });
  }

  return (
    <dialog ref={dialog} className="room-pane" aria-labelledby="decision-heading"
      style={{ width: "min(34rem, 88vw)", maxHeight: "85vh", overflow: "auto" }}
      onCancel={(event) => {
        event.preventDefault();
        if (!inFlight.current) onClose();
      }}>
      <h2 id="decision-heading">Make a decision</h2>
      <p>{round.title}</p>
      <form onSubmit={(event) => { event.preventDefault(); confirm(); }}>
        <fieldset disabled={locked}>
          <legend>Decision method</legend>
          <label>
            <input type="radio" name="method" checked={mode === "option"} onChange={() => setMode("option")} />
            {" "}Choose an option
          </label>
          {" "}
          <label>
            <input type="radio" name="method" checked={mode === "strategy"} onChange={() => setMode("strategy")} />
            {" "}Write a strategy
          </label>
        </fieldset>
        {mode === "option" ? (
          <fieldset disabled={locked}>
            <legend>Published options</legend>
            {round.options.map((option) => (
              <div key={option.id}>
                <label>
                  <input type="radio" name="option" value={option.id} checked={chosenOption === option.id}
                    onChange={() => setChoice({ roundId: round.id, optionId: option.id })} />
                  {" "}{option.label}
                </label>
                <p className="muted">{option.description}</p>
              </div>
            ))}
          </fieldset>
        ) : (
          <div>
            <div className="composer">
              <label htmlFor="decision-strategy">Strategy</label>
              <textarea id="decision-strategy" rows={3} maxLength={2000} value={strategy} disabled={locked}
                onChange={(event) => {
                  setStrategy(event.target.value);
                  setProposal(undefined);
                  setIssue("");
                }} />
              <button type="button" disabled={locked || !strategy.trim()} onClick={() => void run({
                kind: "interpret", payload: { ...commandFields(), strategy: strategy.trim() },
              })}>Match strategy</button>
            </div>
            <div role="status">
              {proposedOption && <p>Proposed option <strong>{proposedOption.label}</strong>. {proposedOption.description}</p>}
              {mapping?.status === "ambiguous" && <p>Your strategy matches more than one option. Revise it or choose an option directly.</p>}
              {mapping?.status === "unsupported" && <p>Your strategy did not match a published option. Revise it or choose an option directly.</p>}
              {proposal && !mapping && <p>The session changed. Match the strategy again before confirming.</p>}
            </div>
          </div>
        )}
        <div className="composer">
          <label htmlFor="decision-rationale">Rationale</label>
          <textarea id="decision-rationale" rows={3} maxLength={2000} value={rationale} disabled={locked}
            style={{ gridColumn: "1 / -1" }}
            onChange={(event) => setRationale(event.target.value)} />
        </div>
        {pending && <p role="status">
          {pending === "submit" && "Saving decision…"}
          {pending === "interpret" && "Matching strategy…"}
          {pending === "refresh" && "Refreshing session…"}
        </p>}
        {issue && <p role="alert">{issue}</p>}
        <div className="button-row" style={{ marginTop: "0.75rem" }}>
          <button type="button" disabled={Boolean(pending)} onClick={onClose}>Cancel</button>
          {retry ? (
            <button type="button" className="primary-button" onClick={() => void run(retry)}>
              {retry.kind === "refresh" ? "Retry refresh" : "Retry request"}
            </button>
          ) : (
            <button type="submit" className="primary-button"
              disabled={locked || !rationale.trim() || !(mode === "option" ? chosenOption : proposedOption)}>
              {mode === "strategy" ? "Confirm proposed option" : "Confirm decision"}
            </button>
          )}
        </div>
      </form>
    </dialog>
  );
}
