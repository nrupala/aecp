"""Flink SQL Gateway REST driver (Flink 1.20).

Endpoints used, all on the SQL Gateway at 127.0.0.1:8085 unless noted:
- POST /v1/sessions
- POST /v1/sessions/{sessionHandle}/statements
- GET  /v1/sessions/{sessionHandle}/operations/{operationHandle}/status
- GET  /v1/sessions/{sessionHandle}/operations/{operationHandle}/result/{token}
- GET  /jobs on the JobManager at 127.0.0.1:8082
"""
from __future__ import annotations

import json
import time
import urllib.error
import urllib.request

GW = "http://127.0.0.1:8085"
JM = "http://127.0.0.1:8082"


def _req(method: str, path: str, payload: dict | None = None, timeout: int = 30):
    """Send a JSON request to the Flink SQL Gateway and return the decoded response, or an error dict holding the HTTP code and body on HTTPError."""
    data = json.dumps(payload).encode() if payload is not None else None
    r = urllib.request.Request(
        GW + path, data=data, method=method,
        headers={"Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(r, timeout=timeout) as resp:
            body = resp.read()
            return json.loads(body) if body else {}
    except urllib.error.HTTPError as e:
        return {"_error": e.code, "_body": e.read().decode(errors="replace")}


def open_session() -> str:
    """Open a Flink SQL Gateway session and return its session handle."""
    return _req("POST", "/v1/sessions")["sessionHandle"]


def submit(sid: str, statement: str) -> dict:
    """Submit a SQL statement within a session and return the gateway response."""
    return _req("POST", f"/v1/sessions/{sid}/statements", {"statement": statement})


def status(sid: str, op: str) -> dict:
    """Fetch the status of an operation within a session from the Flink SQL Gateway."""
    return _req("GET", f"/v1/sessions/{sid}/operations/{op}/status")


def result(sid: str, op: str, token: int = 0) -> dict:
    """Fetch one result page, selected by token, for an operation within a session."""
    return _req("GET", f"/v1/sessions/{sid}/operations/{op}/result/{token}")


def jobs() -> list[dict]:
    """Return the Flink JobManager's job list, or an empty list on any error."""
    try:
        with urllib.request.urlopen(f"{JM}/jobs", timeout=10) as r:
            return json.loads(r.read()).get("jobs", [])
    except Exception:  # noqa: BLE001
        return []


def running_job() -> dict | None:
    """Return the first listed job whose status is RUNNING, or None when no job is running."""
    for j in jobs():
        if j.get("status") == "RUNNING":
            return j
    return None


def submit_insert(sid: str, statement: str, timeout: int = 60) -> str:
    """Submit a statement, poll its status until it finishes or errors, and return the running job's id when one appears, otherwise done."""
    op = submit(sid, statement)
    opid = op.get("operationHandle", op)
    deadline = time.time() + timeout
    while time.time() < deadline:
        s = status(sid, opid)
        if s.get("status") == "FINISHED":
            break
        if s.get("status") in ("ERROR", "CANCELED"):
            raise RuntimeError(f"insert {s}")
        if running_job():
            return running_job()["id"]
        time.sleep(2)
    return running_job()["id"] if running_job() else "done"
