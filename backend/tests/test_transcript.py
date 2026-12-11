import json
from uuid import uuid4

from fastapi.testclient import TestClient

from app.cases.seed import seed_case
from app.main import create_app
from app.models.fake import FakeReplyModel
from app.models.schemas import invalid_reply
from app.storage.database import connect, write_transaction


def test_transcript_requires_authorized_completed_session_and_exports_public_history(tmp_path, monkeypatch):
    monkeypatch.setenv("DECISION_ROOM_MODEL_MODE", "fake")
    database = tmp_path / "transcript.sqlite"
    seed_case(database)
    private_note = "INTERNAL-TEACHING-NOTE"
    with connect(database) as connection, write_transaction(connection):
        connection.execute(
            "INSERT INTO case_drafts (id, revision, status, source_version_id, professor_inputs_json) "
            "VALUES (?, 0, 'review', ?, ?)",
            ("teacher-copy", "price-of-growth-v1", json.dumps({"teachingNotes": private_note})),
        )

    model = FakeReplyModel()
    app = create_app(database, reply_model=model)
    with TestClient(app) as client:
        def start_room():
            response = client.post("/api/sessions", json={"caseVersionId": "price-of-growth-v1"})
            assert response.status_code == 201
            room = response.json()
            return f"/api/sessions/{room['sessionId']}", {"Authorization": f"Bearer {room['accessSecret']}"}

        path, headers = start_room()
        _, other_headers = start_room()
        report = f"{path}/transcript"
        assert client.get(report).status_code == 401
        incomplete = client.get(report, headers=headers)
        assert incomplete.status_code == 409
        assert incomplete.json()["detail"]["code"] == "session_incomplete"

        def send(route, revision, **data):
            response = client.post(f"{path}/{route}", headers=headers, json={
                "requestId": str(uuid4()), "expectedRevision": revision, **data,
            })
            assert response.status_code == 200
            return response.json()

        send("messages", 0, stakeholderId="operations", text="What limits capacity?")
        send("messages", 1, stakeholderId="finance", text="How costly is production?")

        def reject(_):
            raise invalid_reply()

        model.respond = reject
        send("messages", 2, stakeholderId="strategy", text="What about overtime?")
        send("decisions", 3, roundId="production-choice", optionId="add-second-shift",
             rationale="Improve delivery.\n# Other heading\n<script>bad()</script>")
        proposal = send("interpret", 4, strategy="Cap orders at verified output")
        completed = send("decisions", 4, roundId="market-response", optionId=proposal["optionId"],
                         proposalId=proposal["proposalId"], rationale="Protect dealer commitments.")
        assert completed["view"]["status"] == "completed"
        assert client.get(report, headers=other_headers).status_code == 401

        response = client.get(report, headers=headers)
        assert response.status_code == 200
        assert response.headers["content-type"] == "text/markdown; charset=utf-8"
        assert response.headers["content-disposition"] == 'attachment; filename="decision-room-transcript.md"'
        assert response.headers["cache-control"] == "no-store"
        transcript = response.text
        assert transcript == client.get(report, headers=headers).text
        assert "**Stakeholders consulted:** Luca Moretti, Maya Sen\n" in transcript
        assert "**Case evidence · stakeholder reply unavailable:** Second\\-shift pilot estimate" in transcript
        production, market = transcript.split("### Market response")
        expected = [
            "### Production choice", "What limits capacity", "How costly is production",
            "**Decision:** Add a second shift", "Improve delivery", r"\# Other heading",
            "Capacity \\+12\\%", "Waitlist −4 weeks",
        ]
        indices = [production.index(part) for part in expected]
        assert indices == sorted(indices)
        expected = [
            "**Decision:** Cap orders at verified output", "**Proposed strategy:** Cap orders at verified output",
            "**Rationale:** Protect dealer commitments", "**Outcome:**",
        ]
        indices = [market.index(part) for part in expected]
        assert indices == sorted(indices)
        for excluded in (private_note, headers["Authorization"], "<script>", "\n# Other heading", "Grade"):
            assert excluded not in transcript
