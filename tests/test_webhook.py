import pytest
from fastapi.testclient import TestClient

from app.database import Base, engine
from app.main import app

client = TestClient(app)


@pytest.fixture(autouse=True)
def reset_db():
    Base.metadata.create_all(bind=engine)
    yield
    Base.metadata.drop_all(bind=engine)


def post_event(event_id, call_id, status, timestamp):
    return client.post("/webhook", json={
        "event_id": event_id,
        "call_id": call_id,
        "status": status,
        "timestamp": timestamp,
        "metadata": {},
    })


# ── Duplicate handling ────────────────────────────────────────────────────────

def test_duplicate_event_is_ignored():
    payload = dict(event_id="evt_1", call_id="call_A", status="initiated",
                   timestamp="2024-01-15T10:00:00Z", metadata={})
    r1 = client.post("/webhook", json=payload)
    r2 = client.post("/webhook", json=payload)

    assert r1.json()["accepted"] is True
    assert r2.json()["accepted"] is False
    assert r2.json()["reason"] == "duplicate event_id"


def test_duplicate_does_not_change_state():
    post_event("evt_1", "call_A", "in-progress", "2024-01-15T10:05:00Z")
    post_event("evt_1", "call_A", "in-progress", "2024-01-15T10:05:00Z")  # dup

    state = client.get("/calls/call_A").json()
    assert state["status"] == "in-progress"
    assert state["last_event_id"] == "evt_1"


# ── Out-of-order handling ─────────────────────────────────────────────────────

def test_out_of_order_completed_before_initiated():
    """completed arrives first, then initiated — state must stay completed."""
    post_event("evt_2", "call_B", "completed", "2024-01-15T10:10:00Z")
    post_event("evt_1", "call_B", "initiated",  "2024-01-15T10:00:00Z")

    state = client.get("/calls/call_B").json()
    assert state["status"] == "completed"


def test_out_of_order_in_progress_after_completed():
    """in-progress arrives after completed — state must stay completed."""
    post_event("evt_3", "call_C", "completed",   "2024-01-15T10:10:00Z")
    post_event("evt_4", "call_C", "in-progress", "2024-01-15T10:05:00Z")

    state = client.get("/calls/call_C").json()
    assert state["status"] == "completed"


def test_normal_progression():
    post_event("evt_5", "call_D", "initiated",   "2024-01-15T10:00:00Z")
    post_event("evt_6", "call_D", "ringing",     "2024-01-15T10:01:00Z")
    post_event("evt_7", "call_D", "in-progress", "2024-01-15T10:02:00Z")
    post_event("evt_8", "call_D", "completed",   "2024-01-15T10:10:00Z")

    state = client.get("/calls/call_D").json()
    assert state["status"] == "completed"


def test_get_unknown_call_returns_404():
    r = client.get("/calls/nonexistent")
    assert r.status_code == 404
