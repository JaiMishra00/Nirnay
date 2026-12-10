import { useEffect, useState } from "react";
import { getAssignments, getClassProgress, type Account, type ClassAssignment, type ClassStudent } from "../api/accounts";

export default function Classroom({ account }: { account: Account }) {
  const [students, setStudents] = useState<ClassStudent[]>();
  const [assignments, setAssignments] = useState<ClassAssignment[]>();
  const [assignmentsFailed, setAssignmentsFailed] = useState(false);
  const [failed, setFailed] = useState(false);
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    const controller = new AbortController();
    void getAssignments(controller.signal).then(
      (data) => { if (!controller.signal.aborted) { setAssignments(data); setAssignmentsFailed(false); } },
      () => { if (!controller.signal.aborted) setAssignmentsFailed(true); },
    );
    void getClassProgress(controller.signal).then(
      (data) => { if (!controller.signal.aborted) { setStudents(data); setFailed(false); } },
      () => { if (!controller.signal.aborted) setFailed(true); },
    );
    return () => controller.abort();
  }, [attempt]);

  const simulations = students?.flatMap((student) => student.simulations) ?? [];
  return <main className="page">
    <header className="library-heading"><div><h1>Class progress</h1><p>Class code <strong className="mono">{account.classCode}</strong></p></div>
      <button onClick={() => setAttempt((current) => current + 1)}>Refresh progress</button></header>
    <section className="library-panel" aria-label="Class assignments">
      <div className="panel-bar"><h2>Class assignments</h2><a href="/studio">Case Studio</a></div>
      <div className="dossier-body">
        {assignmentsFailed ? <p role="alert">Could not load assignments.</p> :
          !assignments ? <p role="status">Loading assignments…</p> :
            assignments.length === 0 ? <p>No cases assigned yet.</p> :
              <ul>{assignments.map((item) => <li key={item.id}>{item.title} · {item.started}/{item.enrolled} started · {item.completed} completed</li>)}</ul>}
      </div>
    </section>
    <section className="library-panel" aria-label="Class activity">
      <div className="panel-bar"><h2>Student simulations</h2></div>
      <div className="dossier-body">
        {failed ? <p role="alert">Could not load class progress.</p> : !students ? <p role="status">Loading class progress…</p> : <>
          <p>{students.length} enrolled · {simulations.length} simulations · {simulations.filter((item) => item.status === "completed").length} completed</p>
          {students.length === 0 && <p>Share the class code so students can join when they register.</p>}
          {students.map((student) => <section key={student.username} className="class-student">
            <h3>{student.username}</h3>
            {student.simulations.length === 0 && <p className="muted">No simulations started.</p>}
            {student.simulations.map((item) => <details key={item.sessionId}>
              <summary>{item.title}{item.assignmentId ? " · Class assignment" : ""} · {item.status === "completed" ? "Completed" : item.roundTitle} · {item.decisions}/{item.rounds} decisions · {item.rewinds} {item.rewinds === 1 ? "rewind" : "rewinds"}</summary>
              {item.activity.length ? <ol className="activity-list">{item.activity.map((event, index) =>
                <li key={`${event.timestamp}:${index}`}>
                  <time dateTime={event.timestamp}>{new Date(event.timestamp).toLocaleString()}</time>
                  <span>{event.roundTitle} · {event.action}{event.option ? ` · ${event.option}` : ""}{event.active ? "" : " · Earlier attempt"}</span>
                </li>)}</ol> : <p className="muted">No activity yet.</p>}
            </details>)}
          </section>)}
        </>}
      </div>
    </section>
  </main>;
}
