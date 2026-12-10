CREATE TABLE IF NOT EXISTS case_drafts (
    id TEXT PRIMARY KEY NOT NULL,
    revision INTEGER NOT NULL CHECK (revision >= 0),
    status TEXT NOT NULL,
    source_version_id TEXT REFERENCES case_versions(id),
    professor_inputs_json TEXT NOT NULL CHECK (json_valid(professor_inputs_json)),
    candidate_json TEXT CHECK (json_valid(candidate_json))
);

CREATE TABLE IF NOT EXISTS case_versions (
    id TEXT PRIMARY KEY NOT NULL,
    case_id TEXT NOT NULL,
    version INTEGER NOT NULL CHECK (version > 0),
    schema_version INTEGER NOT NULL CHECK (schema_version > 0),
    content_json TEXT NOT NULL CHECK (json_valid(content_json)),
    source_draft_id TEXT REFERENCES case_drafts(id),
    approved_revision INTEGER CHECK (approved_revision >= 0),
    CHECK ((source_draft_id IS NULL) = (approved_revision IS NULL)),
    UNIQUE (case_id, version),
    UNIQUE (source_draft_id, approved_revision)
);

CREATE TRIGGER IF NOT EXISTS case_versions_prevent_update
BEFORE UPDATE ON case_versions
BEGIN
    SELECT RAISE(ABORT, 'published case versions are immutable');
END;

CREATE TRIGGER IF NOT EXISTS case_versions_prevent_delete
BEFORE DELETE ON case_versions
BEGIN
    SELECT RAISE(ABORT, 'published case versions are immutable');
END;

CREATE TABLE IF NOT EXISTS sessions (
    id TEXT PRIMARY KEY NOT NULL,
    secret_hash TEXT NOT NULL,
    case_version_id TEXT NOT NULL REFERENCES case_versions(id),
    active_branch_id TEXT NOT NULL,
    revision INTEGER NOT NULL CHECK (revision >= 0),
    -- Insert the session and its first branch in the same transaction.
    FOREIGN KEY (active_branch_id, id) REFERENCES branches(id, session_id)
        DEFERRABLE INITIALLY DEFERRED
);

CREATE TRIGGER IF NOT EXISTS sessions_prevent_case_version_change
BEFORE UPDATE OF case_version_id ON sessions
WHEN NEW.case_version_id <> OLD.case_version_id
BEGIN
    SELECT RAISE(ABORT, 'a session case version is pinned');
END;

CREATE TABLE IF NOT EXISTS branches (
    id TEXT PRIMARY KEY NOT NULL,
    session_id TEXT NOT NULL REFERENCES sessions(id),
    parent_checkpoint_id TEXT REFERENCES round_checkpoints(id),
    state_json TEXT NOT NULL CHECK (json_valid(state_json)),
    UNIQUE (id, session_id)
);

CREATE TABLE IF NOT EXISTS round_checkpoints (
    id TEXT PRIMARY KEY NOT NULL,
    branch_id TEXT NOT NULL REFERENCES branches(id),
    case_version_id TEXT NOT NULL REFERENCES case_versions(id),
    round_id TEXT NOT NULL,
    snapshot_json TEXT NOT NULL CHECK (json_valid(snapshot_json)),
    event_cursor INTEGER NOT NULL CHECK (event_cursor >= 0),
    UNIQUE (branch_id, round_id)
);

CREATE TABLE IF NOT EXISTS events (
    id TEXT PRIMARY KEY NOT NULL,
    branch_id TEXT NOT NULL REFERENCES branches(id),
    sequence INTEGER NOT NULL CHECK (sequence > 0),
    round_id TEXT NOT NULL,
    type TEXT NOT NULL CHECK (type IN (
        'student_message', 'stakeholder_reply', 'decision_committed', 'round_opened'
    )),
    payload_json TEXT NOT NULL CHECK (json_valid(payload_json)),
    timestamp TEXT NOT NULL,
    UNIQUE (branch_id, sequence)
);

CREATE TABLE IF NOT EXISTS commands (
    scope_type TEXT NOT NULL CHECK (scope_type IN ('session', 'draft')),
    scope_id TEXT NOT NULL,
    request_id TEXT NOT NULL,
    request_hash TEXT NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('pending', 'succeeded', 'failed')),
    result_json TEXT CHECK (json_valid(result_json)),
    error_json TEXT CHECK (json_valid(error_json)),
    PRIMARY KEY (scope_type, scope_id, request_id)
);

CREATE TABLE IF NOT EXISTS model_usage (
    id TEXT PRIMARY KEY NOT NULL,
    scope_type TEXT NOT NULL,
    scope_id TEXT NOT NULL,
    request_id TEXT NOT NULL,
    operation TEXT NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('reserved', 'reconciled', 'uncertain', 'released')),
    reserved_microusd INTEGER NOT NULL CHECK (reserved_microusd >= 0),
    actual_microusd INTEGER CHECK (actual_microusd >= 0),
    input_tokens INTEGER CHECK (input_tokens >= 0),
    output_tokens INTEGER CHECK (output_tokens >= 0),
    FOREIGN KEY (scope_type, scope_id, request_id)
        REFERENCES commands(scope_type, scope_id, request_id)
);

CREATE INDEX IF NOT EXISTS branches_by_session ON branches(session_id);
CREATE INDEX IF NOT EXISTS model_usage_by_command
    ON model_usage(scope_type, scope_id, request_id);

CREATE TABLE IF NOT EXISTS classroom_accounts (
    id TEXT PRIMARY KEY NOT NULL,
    username TEXT UNIQUE NOT NULL,
    password_hash TEXT NOT NULL,
    role TEXT NOT NULL CHECK (role IN ('student', 'professor')),
    class_code TEXT UNIQUE,
    professor_id TEXT REFERENCES classroom_accounts(id)
);

CREATE TABLE IF NOT EXISTS classroom_logins (
    token_hash TEXT PRIMARY KEY NOT NULL,
    account_id TEXT NOT NULL REFERENCES classroom_accounts(id),
    expires_at INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS draft_owners (
    draft_id TEXT PRIMARY KEY NOT NULL REFERENCES case_drafts(id),
    account_id TEXT NOT NULL REFERENCES classroom_accounts(id)
);

CREATE TABLE IF NOT EXISTS session_owners (
    session_id TEXT PRIMARY KEY NOT NULL REFERENCES sessions(id),
    account_id TEXT NOT NULL REFERENCES classroom_accounts(id)
);

CREATE TABLE IF NOT EXISTS session_notes (
    session_id TEXT PRIMARY KEY NOT NULL REFERENCES sessions(id),
    text TEXT NOT NULL,
    revision INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS rewind_events (
    branch_id TEXT PRIMARY KEY NOT NULL REFERENCES branches(id),
    from_branch_id TEXT NOT NULL REFERENCES branches(id),
    timestamp TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS session_owners_by_account ON session_owners(account_id);
CREATE INDEX IF NOT EXISTS classroom_students ON classroom_accounts(professor_id);

CREATE TABLE IF NOT EXISTS class_assignments (
    id TEXT PRIMARY KEY NOT NULL,
    professor_id TEXT NOT NULL REFERENCES classroom_accounts(id),
    case_version_id TEXT NOT NULL REFERENCES case_versions(id),
    UNIQUE (professor_id, case_version_id)
);

CREATE TABLE IF NOT EXISTS assignment_sessions (
    assignment_id TEXT NOT NULL REFERENCES class_assignments(id),
    student_id TEXT NOT NULL REFERENCES classroom_accounts(id),
    session_id TEXT NOT NULL UNIQUE REFERENCES sessions(id),
    PRIMARY KEY (assignment_id, student_id)
);
