# Bolna Webhook Service

Accepts call-status webhook events from telephony providers and returns the current state of any call — correctly handling duplicates and out-of-order delivery.

---

## Quick Start (one command)

```bash
docker-compose up --build
```

Service is available at `http://localhost:8000`.  
Interactive docs: `http://localhost:8000/docs`

---

## API

### POST /webhook
Accepts a webhook event.

```json
{
  "event_id": "evt_abc123",
  "call_id": "call_xyz",
  "status": "completed",
  "timestamp": "2024-01-15T10:30:00Z",
  "metadata": {}
}
```

Possible statuses: `initiated` → `ringing` → `in-progress` → `completed` / `failed`

**Response (new event):**
```json
{ "accepted": true }
```

**Response (duplicate):**
```json
{ "accepted": false, "reason": "duplicate event_id" }
```

### GET /calls/{call_id}
Returns the current state of a call.

```json
{
  "call_id": "call_xyz",
  "status": "completed",
  "last_event_id": "evt_abc123",
  "last_event_timestamp": "2024-01-15T10:30:00Z",
  "updated_at": "2024-01-15T10:30:01Z"
}
```

---

## Running Tests

Tests use SQLite — no Docker needed.

```bash
pip install -r requirements.txt
pytest tests/ -v
```

---

## Key Decisions

### How duplicates are handled
Each event carries a unique `event_id`. The `call_events` table has a `UNIQUE` constraint on `event_id`. On insert, `ON CONFLICT DO NOTHING` silently drops the duplicate and returns `rowcount=0`, which the app uses to return an early `accepted: false` response. The call state is never touched.

### How out-of-order events are handled
Each status is assigned a numeric priority:

| Status      | Priority |
|-------------|----------|
| initiated   | 1        |
| ringing     | 2        |
| in-progress | 3        |
| completed   | 4        |
| failed      | 4        |

`call_states` stores the current highest-priority status. The upsert uses a `WHERE status_priority <= incoming_priority` condition, so a late-arriving lower-priority event (e.g. `initiated` after `completed`) is silently ignored at the DB level.

### Data model
Two tables:
- `call_events` — immutable append-only log of every unique event received (useful for auditing/replay).
- `call_states` — one row per `call_id` holding the current state (fast O(1) lookup).

---

## Known Gaps / What I'd Do With More Time

1. **Tie-breaking at equal priority**: if two events share the same priority (e.g. two `completed` events with different timestamps), the current logic keeps whichever arrived first. With more time I'd add a secondary `WHERE` on `last_event_timestamp` to prefer the later wall-clock time.
2. **Auth**: the `/webhook` endpoint has no authentication. A shared secret / HMAC signature check would be the first thing to add.
3. **Async DB**: swap `psycopg2` + sync SQLAlchemy for `asyncpg` + async SQLAlchemy to avoid blocking the event loop under load.
4. **Pagination on event history**: expose `GET /calls/{call_id}/events` to return the full ordered event log for a call.
