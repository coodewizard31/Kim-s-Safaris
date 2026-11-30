"""Identify a retried public request without exposing the record's current status."""

from hashlib import sha256
from json import dumps

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError


def request_digest(payload):
    serialized = dumps(payload.model_dump(mode="json"), sort_keys=True, separators=(",", ":"))
    return sha256(serialized.encode()).hexdigest()


def prior_request(db, model, key, digest):
    if key is None:
        return None
    record = db.scalar(select(model).where(model.request_key == key))
    if record is not None and record.request_digest != digest:
        raise HTTPException(status_code=409, detail="Request key already used with different details")
    return record


def save_request(db, record, failure_message):
    key, digest = record.request_key, record.request_digest
    db.add(record)
    try:
        db.commit()
        db.refresh(record)
        return record
    except IntegrityError:
        db.rollback()
        replay = prior_request(db, type(record), key, digest)
        if replay is not None:
            return replay
    except Exception:
        db.rollback()
    raise HTTPException(status_code=500, detail=failure_message)
