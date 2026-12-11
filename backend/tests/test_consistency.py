from hashlib import sha256
from uuid import uuid4

from fastapi.testclient import TestClient

from app.api.messages import SendMessageRequest
from app.cases.seed import seed_case
from app.main import create_app
from app.models.fake import FakeReplyModel
from app.storage.commands import start_command
from app.storage.database import connect, write_transaction


def test_pending_student_command_recovers_on_restart_and_requires_new_request(tmp_path):
    database = tmp_path / "commands.sqlite"
    seed_case(database)
    with TestClient(create_app(database)) as client:
        session = client.post("/api/sessions", json={"caseVersionId": "price-of-growth-v1"}).json()
    session_id = session["sessionId"]
    request_id = str(uuid4())
    payload = {"requestId": request_id, "expectedRevision": 0, "text": "What limits capacity?"}
    # Simulate a command recorded before the discussion flag existed.
    normalized = SendMessageRequest.model_validate(payload).model_dump_json(exclude={"discuss"})
    digest = sha256(f"messages:{normalized}".encode()).hexdigest()
    with connect(database) as connection, write_transaction(connection):
        start_command(connection, "session", session_id, request_id, digest)

    model = FakeReplyModel()
    with TestClient(create_app(database, reply_model=model)) as client:
        path = f"/api/sessions/{session_id}/messages"
        headers = {"Authorization": f"Bearer {session['accessSecret']}"}
        interrupted = client.post(path, headers=headers, json=payload)
        assert interrupted.status_code == 503
        assert interrupted.json()["detail"]["code"] == "command_interrupted"
        assert not model.calls
        payload["requestId"] = str(uuid4())
        retry = client.post(path, headers=headers, json=payload)
        assert retry.status_code == 200
        assert retry.json()["view"]["revision"] == 1
        assert len(model.calls) == 1
