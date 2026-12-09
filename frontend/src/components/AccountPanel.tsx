import { useState, type FormEvent } from "react";
import { authenticate, type Account, type Role } from "../api/accounts";

export default function AccountPanel({ onSignIn }: { onSignIn: (account: Account) => void }) {
  const [creating, setCreating] = useState(false);
  const [role, setRole] = useState<Role>("student");
  const [error, setError] = useState("");
  const [pending, setPending] = useState(false);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const data = new FormData(event.currentTarget);
    setPending(true);
    setError("");
    try {
      const registration = creating ? { classCode: String(data.get("classCode") ?? "") } : undefined;
      onSignIn(await authenticate(String(data.get("username")), String(data.get("password")), role, registration));
    } catch (issue) {
      setError(issue instanceof Error ? issue.message : "Could not sign in.");
    } finally {
      setPending(false);
    }
  }

  return <section className="library-panel account-panel" aria-label="Local account">
    <div className="panel-bar"><h2>{creating ? "Create account" : "Sign in"}</h2></div>
    <form className="dossier-body account-form" onSubmit={(event) => void submit(event)}>
      <label className="form-field">Username<input name="username" autoComplete="username" required minLength={3} maxLength={40} pattern="[A-Za-z0-9_.\-]+" /></label>
      <label className="form-field">Password<input name="password" type="password" autoComplete={creating ? "new-password" : "current-password"}
        required minLength={creating ? 8 : undefined} maxLength={128} /></label>
      <label className="form-field">Account type<select value={role} disabled={pending} onChange={(event) => {
        setRole(event.target.value as Role);
        setError("");
      }}>
        <option value="student">Student</option><option value="professor">Professor</option>
      </select></label>
      {creating && role === "student" && <label className="form-field">Class code (optional)<input name="classCode" maxLength={20} /></label>}
      {error && <p role="alert">{error}</p>}
      <div className="button-row">
        <button type="submit" className="primary-button" disabled={pending}>{creating ? "Create account" : "Sign in"}</button>
        <button type="button" disabled={pending} onClick={() => { setCreating(!creating); setError(""); }}>
          {creating ? "I have an account" : "Create an account"}
        </button>
      </div>
    </form>
  </section>;
}
