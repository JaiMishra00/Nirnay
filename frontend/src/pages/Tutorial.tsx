import { useEffect, useRef, useState } from "react";
import { createPortal } from "react-dom";
import { setScriptedTransport } from "../api/client";
import type { StudentView } from "../types/session";
import CaseLibrary from "./CaseLibrary";
import CaseStudio from "./CaseStudio";
import DecisionRoom from "./DecisionRoom";
import { createTutorialTransport, publishedTitle, question, rationale } from "./tutorialData";
import "./tutorial.css";

type Page = "library" | "room" | "studio";
type Fill = [selector: string, value: string];
type Step = {
  caption: string;
  selector: string;
  text?: string;
  fill?: Fill[];
  read?: boolean;
  download?: boolean;
  library?: boolean;
};
const button = (text: string, caption: string, extras?: Partial<Step>): Step =>
  ({ selector: "button", text, caption, ...extras });
const radio = (selector: string, caption: string): Step => ({ selector, caption });
const titleField = 'label:has(span) input';
const steps: Step[] = [
  button("The price of growth", "Choose the fictional automaker case from the Case Library."),
  button("Start simulation", "Read the dossier. As acting CEO, can you cut the wait for a car and protect craftsmanship?"),
  button("Stakeholders", "Open the stakeholder roster. Different roles bring different priorities and evidence."),
  button("Luca Moretti", "Choose Luca, who leads Operations.", { selector: '[data-speaker="operations"] button' }),
  button("Discuss in boardroom", "Send the prewritten question to Operations and invite a second stakeholder to respond.",
    { fill: [[".chat-section textarea", question]] }),
  { selector: '.chat-timeline [data-speaker="operations"] button[aria-label^="Open"]',
    caption: "Operations makes the case for expansion. Finance challenges its cost. Open the evidence behind the proposal." },
  button("Close evidence", "Check the conditions behind the forecast. The pilot needs funded training and an inspection lead."),
  radio('input[value="add-second-shift"]', "Choose the second shift and commit to the staffing and inspection conditions."),
  button("Confirm decision", "Read the prewritten rationale, then commit. Nirnay applies the case’s published rules.",
    { fill: [["#decision-rationale", rationale.expand]] }),
  { selector: ".result-list", read: true, caption: "Capacity rises from 100 to 112 and the quoted wait drops from 12 to 8 weeks." },
  button("Evidence", "Open the case evidence. A new round can release information based on your earlier decision."),
  { selector: ".evidence-list summary", text: "Second-shift inspection review",
    caption: "Open the inspection review unlocked by adding the second shift." },
  button("Activity log", "Open the activity log to revisit the same decision from its original checkpoint."),
  button("Rewind", "Open the rewind dialog. Earlier attempts remain visible in the activity log.",
    { selector: ".room-pane [aria-label='Simulation activity'] button" }),
  button("Confirm rewind", "Rewind to Production choice and try a different branch.",
    { fill: [[".rewind-dialog select", "production-choice"]] }),
  radio('input[value="keep-single-shift"]', "Choose one shift on the new branch and narrow dealer allocations."),
  button("Confirm decision", "Commit the alternative and compare what happens.",
    { fill: [["#decision-rationale", rationale.conserve]] }),
  { selector: ".result-list", read: true, caption: "One shift keeps capacity at 100 and brings the wait down to 11 weeks. Two shifts brought it to 8 weeks with more staffing and inspection commitments." },
  button("Decision", "Open the second-round decision to set the dealer allocation policy."),
  { selector: 'label:has(input[name="method"])', text: "Write a strategy",
    caption: "Use the free-text strategy option to propose your own plan." },
  button("Match strategy", "Match the prewritten strategy to an approved option. You retain final control.",
    { fill: [["#decision-strategy", "Cap orders at the rate of inspected deliveries."]] }),
  button("Confirm proposed option", "Review the mapped option and rationale, then confirm it.",
    { fill: [["#decision-rationale", rationale.market]] }),
  button("Download transcript", "Download the record of decisions, rationales, and outcomes from this branch. The abandoned expansion decision stays in the activity log.",
    { download: true }),
  button("Case Studio", "Switch to the professor’s workspace. A professor can start from a text PDF or an existing case.", { selector: ".site-nav button" }),
  { selector: 'label:has(input[name="source"])', text: "Copy a published case",
    caption: "Copy the curated case as a starting point for a new classroom version." },
  button("Save intake", "Save the prefilled dilemma and learning objective with the source case.",
    { fill: [
      [".studio-body fieldset:nth-of-type(2) label:nth-of-type(1) textarea", "How can Valdoro expand output and maintain inspection quality?"],
      [".studio-body fieldset:nth-of-type(2) label:nth-of-type(2) textarea", "Use cited evidence to compare two capacity decisions."],
    ] }),
  button("Generate draft", "Generate the editable draft. The professor reviews the materials before publication."),
  { selector: ".studio-preview", read: true, caption: "The renamed case now appears in the Student preview. Check what students will see before saving.",
    fill: [[titleField, publishedTitle]] },
  button("Save edits", "Save the revised case title and prepare the draft for approval."),
  button("Approve and publish", "Publish the approved version and make it available in the demo Case Library."),
  { selector: 'a[href="/"]', text: "Open Case Library", caption: "Return to the library to find the case you published.", library: true },
  button(publishedTitle, "Open the newly published case’s dossier."),
];

function stepTarget(step: Step) {
  const modal = document.querySelector("dialog[open]");
  return Array.from(document.querySelectorAll<HTMLElement>(step.selector)).find((element) => {
    if (!element.getClientRects().length || element.matches(":disabled") || element.closest("[hidden]")) return false;
    if (modal && !modal.contains(element)) return false;
    if (step.text === "Luca Moretti") return element.querySelector("strong")?.textContent === step.text;
    return !step.text || element.textContent?.trim() === step.text ||
      (step.text === "Evidence" && /^Evidence\s*\d+$/.test(element.textContent?.trim() ?? ""));
  });
}

function setInput(input: HTMLInputElement | HTMLTextAreaElement | HTMLSelectElement, value: string) {
  const prototype = Object.getPrototypeOf(input);
  Object.getOwnPropertyDescriptor(prototype, "value")?.set?.call(input, value);
  input.dispatchEvent(new Event(input instanceof HTMLSelectElement ? "change" : "input", { bubbles: true }));
}

function pause() {
  return new Promise<void>((resolve) => window.setTimeout(resolve, 25));
}

async function prepare(step: Step, signal: AbortSignal) {
  const deadline = Date.now() + 4000;
  for (const [selector, value] of step.fill ?? []) {
    let field: HTMLInputElement | HTMLTextAreaElement | HTMLSelectElement | null = null;
    while (!(field = document.querySelector(selector)) && Date.now() < deadline && !signal.aborted) await pause();
    signal.throwIfAborted();
    if (!field) throw new Error("A scripted input is unavailable.");
    setInput(field, value);
    await pause();
  }
  let element: HTMLElement | undefined;
  while (!(element = stepTarget(step)) && Date.now() < deadline && !signal.aborted) await pause();
  signal.throwIfAborted();
  if (!element) throw new Error("The next dashboard control is unavailable.");
  return element;
}

export default function Tutorial() {
  const [page, setPage] = useState<Page>("library");
  const [view, setView] = useState<StudentView | null>(null);
  const [index, setIndex] = useState(0);
  const [key, setKey] = useState(0);
  const [target, setTarget] = useState<HTMLElement>();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const run = useRef<AbortController>(null);
  const replaying = useRef(false);
  const advancing = useRef(false);

  useState(() => setScriptedTransport(createTutorialTransport()));
  const step = steps[index];

  function startRoom(initial: StudentView) {
    setView(initial);
    setPage("room");
  }

  function advance() {
    if (advancing.current) return;
    advancing.current = true;
    window.setTimeout(() => {
      setTarget(undefined);
      setIndex((current) => current === index ? current + 1 : current);
    }, 0);
  }

  useEffect(() => {
    advancing.current = false;
    if (!step || busy) return;
    const controller = new AbortController();
    void prepare(step, controller.signal).then(setTarget, () => {
      if (!controller.signal.aborted) setError("The next control could not be loaded. Go back or restart the demo.");
    });
    return () => controller.abort();
  }, [step, key, busy]);

  useEffect(() => {
    if (!target || busy) return;
    target.classList.add("tutorial-spotlight");
    const focusTarget = target instanceof HTMLLabelElement ? target.control ?? target : target;
    if (step?.read) target.tabIndex = -1;
    focusTarget.scrollIntoView({ block: "nearest", inline: "nearest" });
    focusTarget.focus({ preventScroll: true });
    return () => {
      target.classList.remove("tutorial-spotlight");
      if (step?.read) target.removeAttribute("tabindex");
    };
  }, [target, step, busy]);

  useEffect(() => {
    function guideClick(event: MouseEvent) {
      const clicked = event.target;
      if (replaying.current || !(clicked instanceof Element) || clicked.closest(".tutorial-guide")) return;
      if (!step) {
        if (clicked.closest("a, button, input, select, summary")) {
          event.preventDefault();
          event.stopPropagation();
        }
        return;
      }
      const control = target instanceof HTMLLabelElement ? target.control : target;
      const label = control instanceof HTMLInputElement ? control.labels?.[0] : null;
      if (label?.contains(clicked) && !control?.contains(clicked)) return;
      if ((target?.contains(clicked) || control?.contains(clicked)) && !step.read && !busy && !advancing.current) {
        if (step.library) {
          event.preventDefault();
          setPage("library");
        }
        advance();
      } else if (clicked.closest("a, button, input, select, summary, label")) {
        event.preventDefault();
        event.stopPropagation();
      }
    }
    function guardModal(event: Event) {
      if (document.querySelector("dialog[open]")) {
        event.preventDefault();
        event.stopPropagation();
      }
    }
    document.addEventListener("click", guideClick, true);
    document.addEventListener("cancel", guardModal, true);
    function guardInput(event: Event) {
      if (event.isTrusted && (event.target instanceof HTMLInputElement || event.target instanceof HTMLTextAreaElement)) {
        event.preventDefault();
      }
    }
    document.addEventListener("beforeinput", guardInput, true);
    return () => {
      document.removeEventListener("click", guideClick, true);
      document.removeEventListener("cancel", guardModal, true);
      document.removeEventListener("beforeinput", guardInput, true);
    };
  }, [step, target, busy]);

  async function restore(destination: number) {
    run.current?.abort();
    const controller = new AbortController();
    run.current = controller;
    replaying.current = true;
    setBusy(true);
    setError("");
    setTarget(undefined);
    setScriptedTransport(createTutorialTransport());
    setPage("library");
    setView(null);
    setKey((value) => value + 1);
    try {
      await pause();
      for (const previous of steps.slice(0, destination)) {
        if (previous.read && !previous.fill) continue;
        const element = await prepare(previous, controller.signal);
        if (previous.library) setPage("library");
        else if (!previous.download && !previous.read) element.click();
        await pause();
      }
      setIndex(destination);
    } catch {
      if (!controller.signal.aborted) {
        setIndex(0);
        setPage("library");
        setKey((value) => value + 1);
        setScriptedTransport(createTutorialTransport());
        setError("The previous step could not be restored. The demo restarted in the Case Library.");
      }
    } finally {
      if (!controller.signal.aborted) {
        replaying.current = false;
        setBusy(false);
      }
    }
  }

  const panel = <aside className="tutorial-guide" aria-label="Guided demo">
    <div>
      <strong>Guided demo · scripted data</strong>
      <p aria-live="polite">{busy ? "Restoring the dashboard…" : error || step?.caption ||
        "You’ve completed the demo. You used evidence to make a decision, compared alternatives with rewind, and published a case from the professor’s workspace."}</p>
      <small>{step && `Step ${index + 1} of ${steps.length}`}</small>
    </div>
    <div className="button-row">
      {step?.read && <button type="button" className="primary-button" disabled={busy || !target} onClick={advance}>Continue</button>}
      <button type="button" disabled={index === 0 || busy} onClick={() => void restore(index - 1)}>Back</button>
      <button type="button" disabled={busy} onClick={() => void restore(0)}>Restart</button>
    </div>
  </aside>;
  const dialog = target?.closest("dialog[open]");
  return <>
    <header className="site-header">
      <div className="site-header-inner">
        <span className="brand">Nirnay</span>
        <nav className="site-nav" aria-label="Main navigation">
          <button type="button" aria-current={page === "library" ? "page" : undefined} onClick={() => setPage("library")}>Case Library</button>
          <button type="button" aria-current={page === "studio" ? "page" : undefined} onClick={() => setPage("studio")}>Case Studio</button>
        </nav>
      </div>
    </header>
    {dialog ? createPortal(panel, dialog) : panel}
    <div className="tutorial-dashboard" key={key}>
      {page === "library" ? <CaseLibrary account={null} onStart={startRoom} /> :
        page === "studio" ? <CaseStudio onStart={startRoom} /> : <DecisionRoom initialView={view} />}
    </div>
  </>;
}
