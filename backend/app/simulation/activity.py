import sqlite3


def read_session_events(connection: sqlite3.Connection, session_id: str) -> tuple[sqlite3.Row, ...]:
    return tuple(connection.execute(
        """SELECT e.id, e.branch_id, e.sequence, e.round_id, e.type, e.timestamp,
                  CASE WHEN e.type = 'decision_committed' THEN json_extract(e.payload_json, '$.optionId') END AS option_id,
                  CASE WHEN e.type = 'stakeholder_reply' THEN json_extract(e.payload_json, '$.stakeholderId') END AS stakeholder_id
           FROM events AS e JOIN branches AS b ON b.id = e.branch_id WHERE b.session_id = ?
           ORDER BY e.timestamp, b.rowid, e.sequence""",
        (session_id,),
    ))
