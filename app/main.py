from contextlib import asynccontextmanager
from datetime import datetime, timezone

from fastapi import FastAPI, Depends, HTTPException, status
from sqlalchemy.orm import Session
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy import insert as core_insert

from app.database import Base, engine, get_db
from app.models import CallEvent, CallState, STATUS_PRIORITY
from app.schemas import WebhookEvent, CallStateResponse

UNKNOWN_STATUS_PRIORITY = 0
_IS_SQLITE = engine.dialect.name == "sqlite"


@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(bind=engine)
    yield


app = FastAPI(title="Bolna Webhook Service", lifespan=lifespan)


@app.post("/webhook", status_code=status.HTTP_200_OK)
def receive_webhook(event: WebhookEvent, db: Session = Depends(get_db)):
    priority = STATUS_PRIORITY.get(event.status, UNKNOWN_STATUS_PRIORITY)

    # --- Dedup: insert event only if event_id is new ---
    if _IS_SQLITE:
        # SQLite: use INSERT OR IGNORE via prefix
        stmt = (
            core_insert(CallEvent)
            .values(
                event_id=event.event_id,
                call_id=event.call_id,
                status=event.status,
                timestamp=event.timestamp,
                metadata_=event.metadata,
            )
            .prefix_with("OR IGNORE")
        )
    else:
        stmt = (
            pg_insert(CallEvent)
            .values(
                event_id=event.event_id,
                call_id=event.call_id,
                status=event.status,
                timestamp=event.timestamp,
                metadata_=event.metadata,
            )
            .on_conflict_do_nothing(index_elements=["event_id"])
        )

    result = db.execute(stmt)

    if result.rowcount == 0:
        return {"accepted": False, "reason": "duplicate event_id"}

    # --- Ordering: only advance state if incoming priority >= current ---
    existing = db.query(CallState).filter(CallState.call_id == event.call_id).first()

    if existing is None:
        db.add(CallState(
            call_id=event.call_id,
            status=event.status,
            status_priority=priority,
            last_event_id=event.event_id,
            last_event_timestamp=event.timestamp,
            updated_at=datetime.now(timezone.utc),
        ))
    elif priority >= existing.status_priority:
        existing.status = event.status
        existing.status_priority = priority
        existing.last_event_id = event.event_id
        existing.last_event_timestamp = event.timestamp
        existing.updated_at = datetime.now(timezone.utc)

    db.commit()
    return {"accepted": True}


@app.get("/calls/{call_id}", response_model=CallStateResponse)
def get_call_state(call_id: str, db: Session = Depends(get_db)):
    state = db.query(CallState).filter(CallState.call_id == call_id).first()
    if not state:
        raise HTTPException(status_code=404, detail="Call not found")
    return state
