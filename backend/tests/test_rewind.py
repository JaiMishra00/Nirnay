from unittest.mock import Mock
from uuid import uuid4

from fastapi.testclient import TestClient

from app.cases.seed import seed_case
from app.main import create_app
from app.models.fake import FakeReplyModel


def test_rewind_uses_checkpoint_lineage_across_branches_and_transcript(tmp_path):
    database = tmp_path / "rewind.sqlite"
    seed_case(database)
    model = FakeReplyModel()
    narrator = Mock(return_value="Model explanation")
    with TestClient(create_app(database, reply_model=model, decision_narrator=narrator)) as client:
        def start():
            response = client.post("/api/sessions", json={"caseVersionId": "price-of-growth-v1"})
            assert response.status_code == 201
            session = response.json()
            return (
                f"/api/sessions/{session['sessionId']}",
                {"Authorization": f"Bearer {session['accessSecret']}"},
                session["view"],
            )

        path, headers, view = start()
        _, other_headers, other = start()
        first_opening = view["checkpoints"][0]["id"]

        def submit(action, **fields):
            return client.post(f"{path}/{action}", headers=headers, json={
                "requestId": str(uuid4()), "expectedRevision": view["revision"], **fields,
            })

        def decide(option, rationale):
            response = submit("decisions", roundId=view["currentRound"]["id"], optionId=option, rationale=rationale)
            assert response.status_code == 200
            return response.json()["view"]

        def rewind(checkpoint):
            response = submit("rewind", checkpointId=checkpoint)
            assert response.status_code == 200
            return response.json()

        rejected = submit("rewind", checkpointId=other["checkpoints"][0]["id"])
        assert rejected.json()["detail"]["code"] == "invalid_checkpoint"
        opening_branch = view["activeBranchId"]
        view = submit("messages", text="What limits capacity?", stakeholderId="operations").json()["view"]
        view = decide("add-second-shift", "Original production decision")
        second_opening = view["checkpoints"][1]["id"]
        release = view["releasedEvidence"]
        view = submit("messages", text="Abandoned market question", stakeholderId="finance").json()["view"]
        view = decide("cap-to-verified-output", "Abandoned market choice")
        assert view["status"] == "completed"

        calls = len(model.calls), narrator.call_count
        request = {"requestId": str(uuid4()), "expectedRevision": view["revision"], "checkpointId": second_opening}
        denied = client.post(f"{path}/rewind", headers=other_headers, json=request)
        assert denied.status_code == 401
        first_rewind = client.post(f"{path}/rewind", headers=headers, json=request)
        assert first_rewind.status_code == 200
        view = first_rewind.json()
        assert client.post(f"{path}/rewind", headers=headers, json=request).json() == view
        assert view["status"] == "active"
        assert view["activeBranchId"] != opening_branch
        assert view["releasedEvidence"] == release
        assert [result["optionId"] for result in view["results"]] == ["add-second-shift"]
        assert len(view["chat"]) == 2
        questions = [event for event in view["activity"] if event["action"] == "Question sent"]
        assert [event["active"] for event in questions] == [True, False]
        assert sum(event["action"] == "Round opened" and event["active"] for event in view["activity"]) == 1
        assert (len(model.calls), narrator.call_count) == calls

        view = decide("reserve-new-client-slots", "Alternate market choice")
        transcript = client.get(f"{path}/transcript", headers=headers).text
        assert "Original production decision" in transcript
        assert "Alternate market choice" in transcript
        assert "Abandoned" not in transcript

        view = rewind(first_opening)
        assert view["results"] == view["chat"] == []
        assert sum(event["action"] == "Rewound to round opening" for event in view["activity"]) == 2
        assert all(not event["active"] for event in view["activity"] if event["action"] == "Question sent")
        assert [item["id"] for item in view["checkpoints"]] == [first_opening]
        assert submit("rewind", checkpointId=second_opening).status_code == 422
        view = decide("keep-single-shift", "Reconsider production")
        new_second_opening = view["checkpoints"][1]["id"]
        view = rewind(new_second_opening)
        assert [result["optionId"] for result in view["results"]] == ["keep-single-shift"]
        assert client.get(path, headers=headers).json() == view
