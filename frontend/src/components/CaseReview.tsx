import { useId, useState } from "react";
import type { Candidate, Effect, ProfessorFields, StakeholderBehavior } from "../types/studio";

function TextField({ label, value, onChange, rows, error, maxLength }: {
  label: string; value: string; onChange: (value: string) => void; rows?: number; error?: string; maxLength?: number;
}) {
  const id = useId();
  const props = {
    value, maxLength, onChange: (event: React.ChangeEvent<HTMLInputElement | HTMLTextAreaElement>) => onChange(event.target.value),
    "aria-invalid": Boolean(error), "aria-describedby": error ? id : undefined,
  };
  return <label className="form-field"><span>{label}</span>
    {rows ? <textarea {...props} rows={rows} /> : <input {...props} />}
    {error && <small className="notice" id={id}>{error}</small>}
  </label>;
}

const words = (text: string) => text.split(",").map((word) => word.trim()).filter(Boolean);
const lines = (text: string) => text.split("\n").map((line) => line.trim()).filter(Boolean);
const replaceAt = <T,>(items: T[], index: number, value: T) => items.map((item, i) => i === index ? value : item);
const removeAt = <T,>(items: T[], index: number) => items.filter((_, i) => i !== index);
const uid = () => crypto.randomUUID().slice(0, 8);

function ScalarField({ label, value, onChange }: {
  label: string; value: string | number | boolean; onChange: (value: string | number | boolean) => void;
}) {
  const kind = typeof value;
  return <div className="editor-grid">
    <label className="form-field"><span>{label} type</span>
      <select value={kind} onChange={(event) => onChange(event.target.value === "number" ? 0 : event.target.value === "boolean" ? false : "")}>
        <option value="string">Text</option><option value="number">Number</option><option value="boolean">Boolean</option>
      </select>
    </label>
    {typeof value === "boolean"
      ? <label className="form-field"><span>{label}</span><input type="checkbox" checked={value} onChange={(event) => onChange(event.target.checked)} /></label>
      : typeof value === "number"
        ? <label className="form-field"><span>{label}</span><input type="number" step="any" value={value}
            onChange={(event) => onChange(Number(event.target.value))} /></label>
        : <TextField label={label} value={value} onChange={onChange} />}
  </div>;
}

export function ProfessorEditor({ values, onChange, errors = [] }: {
  values: ProfessorFields; onChange: (values: ProfessorFields) => void;
  errors?: { field: string; message: string }[];
}) {
  const errorFor = (name: string) => errors.find((item) => item.field === `professorInputs.${name}`)?.message;
  const [objectives, setObjectives] = useState(values.learningObjectives.join("\n"));
  return <>
    <TextField label="Decision dilemma" value={values.dilemma} rows={2} error={errorFor("dilemma")}
      onChange={(dilemma) => onChange({ ...values, dilemma })} />
    <TextField label="Learning objectives (one per line)" value={objectives} rows={3}
      error={errorFor("learningObjectives")} onChange={(value) => {
        setObjectives(value);
        onChange({ ...values, learningObjectives: lines(value) });
      }} />
    <TextField label="Private teaching notes" value={values.teachingNotes} rows={3}
      onChange={(teachingNotes) => onChange({ ...values, teachingNotes })} />
  </>;
}

function ListField({ label, values, onChange }: { label: string; values: string[]; onChange: (values: string[]) => void }) {
  const [raw, setRaw] = useState(values.join(", "));
  return <TextField label={label} value={raw} onChange={(value) => { setRaw(value); onChange(words(value)); }} />;
}

const behaviorFields: [keyof StakeholderBehavior, string][] = [
  ["objectives", "Objectives"], ["startingStance", "Starting stance"], ["riskAppetite", "Risk appetite"],
  ["assertiveness", "Assertiveness"], ["opennessToPersuasion", "Openness to persuasion"], ["redLines", "Red lines"],
  ["changeMindIf", "What could change their mind"], ["relationships", "Relationships"],
  ["decisionAuthority", "Decision authority"], ["informationReveal", "When to volunteer evidence"],
];

export default function CaseReview({ candidate, onChange, errors, sourcePages, templates }: {
  candidate: Candidate; onChange: (candidate: Candidate) => void;
  errors: { field: string; message: string }[]; sourcePages: Record<string, string>;
  templates?: Record<string, string>;
}) {
  const errorFor = (field: string) => errors.find((error) => error.field === field)?.message;
  const change = (fields: Partial<Candidate>) => onChange({ ...candidate, ...fields });
  const firstRound = candidate.rounds[0]?.id ?? "";
  const firstVariable = Object.keys(candidate.initialState)[0] ?? "";
  return <>
    <TextField label="Case title" value={candidate.title} error={errorFor("title")} onChange={(title) => change({ title })} />
    <TextField label="Student brief" value={candidate.brief} rows={3} error={errorFor("brief")} onChange={(brief) => change({ brief })} />
    <TextField label="Student-facing dilemma" value={candidate.publicDilemma} rows={2} error={errorFor("publicDilemma")}
      onChange={(publicDilemma) => change({ publicDilemma })} />
    <details className="editor-group" open>
      <summary>Facts and sources ({candidate.facts.length})</summary>
      {candidate.facts.map((fact, index) => {
        const update = (fields: Partial<typeof fact>) => change({ facts: replaceAt(candidate.facts, index, { ...fact, ...fields }) });
        return <fieldset key={index}><legend>{fact.title || "Fact"}</legend>
          <div className="editor-grid">
            <TextField label="Fact ID" value={fact.id} onChange={(id) => update({ id })} />
            <TextField label="Fact title" value={fact.title} error={errorFor(`facts.${index}.title`)} onChange={(title) => update({ title })} />
            <TextField label="Source label" value={fact.source.label} error={errorFor(`facts.${index}.source.label`)}
              onChange={(label) => update({ source: { ...fact.source, label } })} />
            <label className="form-field"><span>Source page</span><input type="number" min={1} value={fact.source.page ?? ""}
              aria-invalid={Boolean(errorFor(`facts.${index}.source.page`))}
              onChange={(event) => update({ source: { ...fact.source, page: event.target.value ? Number(event.target.value) : null } })} />
              {errorFor(`facts.${index}.source.page`) && <small className="notice">{errorFor(`facts.${index}.source.page`)}</small>}
            </label>
            <label className="form-field"><span>Available from</span><select value={fact.availableFromRound}
              onChange={(event) => update({ availableFromRound: event.target.value })}>
              <option value="">Choose a round</option>
              {candidate.rounds.map((round, i) => <option value={round.id} key={i}>{round.title}</option>)}
            </select></label>
            <ListField key={fact.id} label="Keywords (comma-separated)" values={fact.keywords} onChange={(keywords) => update({ keywords })} />
          </div>
          <TextField label="Fact text" value={fact.text} rows={3} error={errorFor(`facts.${index}.text`)} onChange={(text) => update({ text })} />
          <label className="form-field"><span><input type="checkbox" checked={fact.requiresUnlock}
            onChange={(event) => update({ requiresUnlock: event.target.checked })} /> Requires a decision unlock</span></label>
          <button type="button" onClick={() => change({ facts: removeAt(candidate.facts, index) })}>Remove fact</button>
        </fieldset>;
      })}
      <button type="button" onClick={() => change({ facts: [...candidate.facts, {
        id: `fact-${uid()}`, title: "", text: "", keywords: [], source: { label: "", page: null },
        availableFromRound: firstRound, requiresUnlock: false,
      }] })}>Add fact</button>
      {Object.keys(sourcePages).length > 0 && <details className="editor-group">
        <summary>Extracted source pages</summary>
        {Object.entries(sourcePages).map(([page, text]) => <details key={page}><summary>Page {page}</summary><p>{text}</p></details>)}
      </details>}
    </details>
    <details className="editor-group">
      <summary>Stakeholders ({candidate.stakeholders.length})</summary>
      <label className="form-field"><span>Default Boardroom responder</span>
        <select value={candidate.defaultStakeholderId} onChange={(event) => change({ defaultStakeholderId: event.target.value })}>
          <option value="">Choose a stakeholder</option>
          {candidate.stakeholders.map((person, index) => <option value={person.id} key={index}>{person.displayName}</option>)}
        </select>
      </label>
      {candidate.stakeholders.map((person, index) => {
        const update = (fields: Partial<typeof person>) => change({
          stakeholders: replaceAt(candidate.stakeholders, index, { ...person, ...fields }),
        });
        return <fieldset key={index}><legend>{person.displayName || "Stakeholder"}</legend>
          <div className="editor-grid">
            <TextField label="Stakeholder ID" value={person.id} onChange={(id) => update({ id })} />
            <TextField label="Display name" value={person.displayName} onChange={(displayName) => update({ displayName })} />
            <TextField label="Role" value={person.role} onChange={(role) => update({ role })} />
            <TextField label="Portrait (optional)" value={person.portrait ?? ""} onChange={(portrait) => update({ portrait: portrait || null })} />
          </div>
          <TextField label="Persona instructions" value={person.persona} rows={2} onChange={(persona) => update({ persona })} />
          <TextField label="Public archetype" value={person.archetype ?? ""} onChange={(archetype) => update({ archetype: archetype || null })} />
          {templates && <fieldset><legend>Behavior templates</legend>
            {Object.entries(templates).map(([name, description]) => <label className="form-field" key={name}>
              <span><input type="checkbox" checked={person.templates?.includes(name) ?? false} onChange={(event) => {
                const selected = person.templates ?? [];
                update({ templates: event.target.checked ? [...selected, name] : selected.filter((item) => item !== name) });
              }} /> {name}</span>
              <small className="muted">{description}</small>
            </label>)}
          </fieldset>}
          <details className="editor-group"><summary>Case-specific behavior</summary>
            <div className="editor-grid">
              {behaviorFields.map(([key, label]) => <TextField key={key} label={label} rows={2} maxLength={320}
                value={person.behavior?.[key] ?? ""}
                onChange={(value) => update({ behavior: { ...person.behavior, [key]: value } })}
                error={errorFor(`stakeholders.${index}.behavior.${key}`)} />)}
            </div>
          </details>
          <fieldset><legend>Allowed evidence</legend>
            {candidate.facts.map((fact, factIndex) => <label className="form-field" key={factIndex}>
              <span><input type="checkbox" checked={person.evidenceIds.includes(fact.id)} onChange={(event) => update({
                evidenceIds: event.target.checked ? [...person.evidenceIds, fact.id] : person.evidenceIds.filter((id) => id !== fact.id),
              })} /> {fact.title || fact.id}</span>
            </label>)}
          </fieldset>
          <button type="button" onClick={() => change({ stakeholders: removeAt(candidate.stakeholders, index) })}>Remove stakeholder</button>
        </fieldset>;
      })}
      <button type="button" onClick={() => change({ stakeholders: [...candidate.stakeholders, {
        id: `stakeholder-${uid()}`, displayName: "", role: "", persona: "", evidenceIds: [],
      }] })}>Add stakeholder</button>
    </details>
    <details className="editor-group">
      <summary>Initial state variables</summary>
      {Object.entries(candidate.initialState).map(([name, value], index) => (
        <fieldset key={index}><legend>{name}</legend>
          <TextField label="Variable name" value={name} onChange={(next) => {
            if (next !== name && !Object.hasOwn(candidate.initialState, next)) {
              change({ initialState: Object.fromEntries(Object.entries(candidate.initialState).map(
                ([key, current]) => [key === name ? next : key, current],
              )) });
            }
          }} />
          <ScalarField label="Initial value" value={value} onChange={(next) => change({
            initialState: { ...candidate.initialState, [name]: next },
          })} />
          <button type="button" onClick={() => change({
            initialState: Object.fromEntries(Object.entries(candidate.initialState).filter(([key]) => key !== name)),
          })}>Remove variable</button>
        </fieldset>
      ))}
      <button type="button" onClick={() => change({ initialState: { ...candidate.initialState, [`variable-${uid()}`]: 0 } })}>Add variable</button>
    </details>
    <details className="editor-group">
      <summary>Rounds and decision rules ({candidate.rounds.length})</summary>
      {candidate.rounds.map((round, index) => {
        const update = (fields: Partial<typeof round>) => change({ rounds: replaceAt(candidate.rounds, index, { ...round, ...fields }) });
        return <fieldset key={index}><legend>Round {index + 1} · {round.title}</legend>
          <div className="editor-grid">
            <TextField label="Round ID" value={round.id} onChange={(id) => update({ id })} />
            <TextField label="Round title" value={round.title} onChange={(title) => update({ title })} />
          </div>
          <TextField label="Round brief" value={round.brief} rows={2} onChange={(brief) => update({ brief })} />
          {round.options.map((option, optionIndex) => {
            const setOption = (fields: Partial<typeof option>) => update({
              options: replaceAt(round.options, optionIndex, { ...option, ...fields }),
            });
            const setEffect = (effectIndex: number, effect: Effect) => setOption({
              rule: { ...option.rule, effects: replaceAt(option.rule.effects, effectIndex, effect) },
            });
            return <fieldset key={optionIndex}><legend>{option.label || "Decision option"}</legend>
              <div className="editor-grid">
                <TextField label="Option ID" value={option.id} onChange={(id) => setOption({ id })} />
                <TextField label="Option label" value={option.label} onChange={(label) => setOption({ label })} />
                <TextField label="Rule ID" value={option.rule.id} onChange={(id) => setOption({ rule: { ...option.rule, id } })} />
              </div>
              <TextField label="Option description" value={option.description} onChange={(description) => setOption({ description })} />
              <TextField label="Authored outcome" value={option.rule.fallbackExplanation} rows={2}
                onChange={(fallbackExplanation) => setOption({ rule: { ...option.rule, fallbackExplanation } })} />
              {option.rule.effects.map((effect, effectIndex) => (
                <fieldset key={effectIndex}><legend>Effect {effectIndex + 1}</legend>
                  <label className="form-field"><span>Operation</span>
                    <select value={effect.op} onChange={(event) => setEffect(effectIndex,
                      event.target.value === "unlock_fact" ? { op: "unlock_fact", factId: candidate.facts[0]?.id ?? "" } :
                        event.target.value === "increment" ? { op: "increment", variable: firstVariable, value: 0 } :
                          { op: "set", variable: firstVariable, value: candidate.initialState[firstVariable] ?? 0 })}>
                      <option value="set">Set</option><option value="increment">Increment</option><option value="unlock_fact">Unlock fact</option>
                    </select>
                  </label>
                  {effect.op === "unlock_fact" ? <label className="form-field"><span>Fact to unlock</span><select value={effect.factId}
                    onChange={(event) => setEffect(effectIndex, { ...effect, factId: event.target.value })}>
                    <option value="">Choose a fact</option>{candidate.facts.map((fact, i) => <option value={fact.id} key={i}>{fact.title}</option>)}
                  </select></label> : <>
                    <label className="form-field"><span>Target variable</span><select value={effect.variable}
                      onChange={(event) => setEffect(effectIndex, { ...effect, variable: event.target.value })}>
                      <option value="">Choose a variable</option>
                      {Object.keys(candidate.initialState).map((variable) => <option key={variable}>{variable}</option>)}
                    </select></label>
                    {effect.op === "increment" ? <label className="form-field"><span>Increment by</span>
                      <input type="number" step="any" value={effect.value} onChange={(event) => setEffect(effectIndex, { ...effect, value: Number(event.target.value) })} />
                    </label> : <ScalarField label="New value" value={effect.value}
                      onChange={(value) => setEffect(effectIndex, { ...effect, value })} />}
                  </>}
                  <button type="button" onClick={() => setOption({
                    rule: { ...option.rule, effects: removeAt(option.rule.effects, effectIndex) },
                  })}>Remove effect</button>
                </fieldset>
              ))}
              <div className="button-row">
                <button type="button" onClick={() => setOption({ rule: { ...option.rule, effects: [
                  ...option.rule.effects, { op: "set", variable: firstVariable, value: candidate.initialState[firstVariable] ?? 0 },
                ] } })}>Add effect</button>
                <button type="button" onClick={() => update({ options: removeAt(round.options, optionIndex) })}>Remove option</button>
              </div>
            </fieldset>;
          })}
          <div className="button-row">
            <button type="button" onClick={() => update({ options: [...round.options, {
              id: `option-${uid()}`, label: "", description: "",
              rule: { id: `rule-${uid()}`, fallbackExplanation: "", effects: [] },
            }] })}>Add option</button>
            <button type="button" disabled={index === 0} onClick={() => {
              const rounds = [...candidate.rounds];
              [rounds[index - 1], rounds[index]] = [rounds[index], rounds[index - 1]];
              change({ rounds });
            }}>Move round earlier</button>
            <button type="button" onClick={() => change({ rounds: removeAt(candidate.rounds, index) })}>Remove round</button>
          </div>
        </fieldset>;
      })}
      <button type="button" onClick={() => change({
        rounds: [...candidate.rounds, { id: `round-${uid()}`, title: "", brief: "", options: [] }],
      })}>Add round</button>
    </details>
  </>;
}
