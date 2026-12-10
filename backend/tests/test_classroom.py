from uuid import uuid4

from fastapi.testclient import TestClient

from app.cases.seed import seed_case
from app.main import create_app


def register(client, username, role, class_code=""):
    response = client.post("/api/account/register", json={
        "username": username, "password": "fixture-password", "role": role, "classCode": class_code,
    })
    assert response.status_code == 201
    return response.json()


def test_class_scope_rewind_and_resume_after_restart(tmp_path, monkeypatch):
    monkeypatch.setenv("DECISION_ROOM_MODEL_MODE", "fake")
    database = tmp_path / "classroom.sqlite"
    seed_case(database)
    app = create_app(database)
    professor, student, outsider = (TestClient(app) for _ in range(3))
    classroom = register(professor, "teacher", "professor")
    register(student, "learner", "student", classroom["classCode"])
    register(outsider, "other-teacher", "professor")
    assert student.get("/api/account/class").status_code == 403
    assert student.post("/api/drafts").status_code == 403
    assert outsider.get("/api/account/class").json() == []
    draft = professor.post("/api/drafts", data={
        "requestId": str(uuid4()), "sourceVersionId": "price-of-growth-v1",
        "learningObjectives": "Weigh trade-offs", "dilemma": "Expand production?",
    })
    assert draft.status_code == 201
    assert outsider.get(f"/api/drafts/{draft.json()['id']}").status_code == 404

    started = student.post("/api/sessions", json={"caseVersionId": "price-of-growth-v1"}).json()
    url = f"/api/sessions/{started['sessionId']}"
    revision = started["view"]["revision"]
    choice = {"requestId": str(uuid4()), "expectedRevision": revision, "roundId": "production-choice",
              "optionId": "add-second-shift", "rationale": "Use dedicated inspection."}
    decision = student.post(f"{url}/decisions", json=choice)
    assert decision.status_code == 200
    view = decision.json()["view"]
    assert any("Add a second shift" in entry["action"] for entry in view["activity"])
    assert student.put(f"{url}/notes", json={"text": "Private reflection", "revision": 0}).status_code == 200
    assert student.put(f"{url}/notes", json={"text": "Conflicting tab", "revision": 0}).status_code == 409
    assert professor.get(f"{url}/notes").status_code == 401

    result = student.post(f"{url}/rewind", json={
        "requestId": str(uuid4()), "expectedRevision": view["revision"],
        "checkpointId": started["view"]["checkpoints"][0]["id"],
    })
    assert result.status_code == 200
    assert result.json()["results"] == []
    history = result.json()["activity"]
    assert history[-1]["action"] == "Rewound to round opening"
    assert any("Add a second shift" in event["action"] and not event["active"] for event in history)
    assert student.post(f"{url}/decisions", json=choice).status_code == 409
    assert student.post("/api/account/logout").status_code == 204
    assert student.get(url, headers={"Authorization": "Bearer " + started["accessSecret"]}).status_code == 401

    with TestClient(create_app(database)) as returning_student:
        assert returning_student.post("/api/account/login", json={
            "username": "learner", "password": "fixture-password",
        }).status_code == 200
        assert returning_student.get("/api/account/simulations").json()[0]["sessionId"] == started["sessionId"]
        assert returning_student.get(url).json() == result.json()
        assert returning_student.get(f"{url}/notes").json()["text"] == "Private reflection"

    monitor = professor.get("/api/account/class")
    assert monitor.status_code == 200
    simulation = monitor.json()[0]["simulations"][0]
    assert simulation["rewinds"] == 1
    assert any(event["option"] == "Add a second shift" and not event["active"] for event in simulation["activity"])
    assert "Private reflection" not in monitor.text
    assert "Use dedicated inspection" not in monitor.text


def test_guest_progress_can_be_linked_to_an_account(tmp_path, monkeypatch):
    monkeypatch.setenv("DECISION_ROOM_MODEL_MODE", "fake")
    database = tmp_path / "classroom.sqlite"
    seed_case(database)
    client = TestClient(create_app(database))
    guest = client.post("/api/sessions", json={"caseVersionId": "price-of-growth-v1"}).json()
    url = f"/api/sessions/{guest['sessionId']}"
    headers = {"Authorization": "Bearer " + guest["accessSecret"]}
    assert client.get(url, headers=headers).status_code == 200
    register(client, "returning", "student")
    assert client.post(f"{url}/claim", headers=headers).status_code == 204
    assert client.post(f"{url}/claim").status_code == 204
    assert client.get(url).json() == guest["view"]


def test_class_assignment_is_scoped_and_reuses_the_students_own_session(tmp_path, monkeypatch):
    monkeypatch.setenv("DECISION_ROOM_MODEL_MODE", "fake")
    database = tmp_path / "assignments.sqlite"
    seed_case(database)
    app = create_app(database)
    professor, alice, bob, outsider = (TestClient(app) for _ in range(4))
    teacher = register(professor, "teacher", "professor")
    register(alice, "alice", "student", teacher["classCode"])
    register(bob, "bob", "student", teacher["classCode"])
    register(outsider, "outsider", "student")

    source = professor.post("/api/drafts", data={
        "requestId": str(uuid4()), "sourceVersionId": "price-of-growth-v1",
        "learningObjectives": "Weigh trade-offs", "dilemma": "Should the company add capacity?",
    }).json()
    draft_route = f"/api/drafts/{source['id']}"
    generated = professor.post(f"{draft_route}/generate", json={
        "requestId": str(uuid4()), "expectedRevision": 0,
    }).json()
    published = professor.post(f"{draft_route}/publish", json={
        "requestId": str(uuid4()), "expectedRevision": generated["revision"],
    }).json()
    case = {"caseVersionId": published["caseVersionId"]}
    route = "/api/account/assignments"
    assert alice.post(route, json=case).status_code == 403
    assignment = professor.post(route, json=case).json()
    assert professor.post(route, json=case).json() == assignment
    assert outsider.get(route).json() == []
    assert alice.get(route).json() == [assignment]

    launch = {**case, "assignmentId": assignment["id"]}
    assert outsider.post("/api/sessions", json=launch).status_code == 404
    assert alice.post("/api/sessions", json={**launch, "caseVersionId": "price-of-growth-v1"}).status_code == 404
    started = alice.post("/api/sessions", json=launch).json()
    assert alice.post("/api/sessions", json=launch).json() == started
    second = bob.post("/api/sessions", json=launch).json()
    assert second["sessionId"] != started["sessionId"]
    assert alice.get(f"/api/sessions/{second['sessionId']}").status_code == 401
    assert alice.get(route).json()[0]["sessionId"] == started["sessionId"]

    url = f"/api/sessions/{started['sessionId']}"
    view = started["view"]
    for _ in range(2):
        committed = alice.post(f"{url}/decisions", json={
            "requestId": str(uuid4()), "expectedRevision": view["revision"],
            "roundId": view["currentRound"]["id"], "optionId": view["currentRound"]["options"][0]["id"],
            "rationale": "Compare the outcomes.",
        })
        assert committed.status_code == 200, committed.text
        view = committed.json()["view"]
    assert alice.get(route).json()[0]["status"] == "completed"
    assert professor.get(route).json() == [{**assignment, "enrolled": 2, "started": 2, "completed": 1}]
    assert professor.get("/api/account/class").json()[0]["simulations"][0]["assignmentId"] == assignment["id"]
