"""Workflow API. One question is one JSON transaction. Responses are not streamed."""

from __future__ import annotations

from fastapi import FastAPI, Header, HTTPException
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict

from workflow import open_item, read_question, record_approval, replace_draft, submit_question

app = FastAPI(title="Mortgage Servicing Workflow API")


class SubmitIn(BaseModel):
    model_config = ConfigDict(extra="ignore")

    question: str | None = None
    question_id: str | None = None


class ReplaceIn(BaseModel):
    model_config = ConfigDict(extra="ignore")

    replacement: str | None = None


@app.exception_handler(HTTPException)
def http_error(_request, exc: HTTPException) -> JSONResponse:
    body = exc.detail if isinstance(exc.detail, dict) else {"error": "forbidden"}
    return JSONResponse(status_code=exc.status_code, content=body)


def _role(value: str | None) -> str:
    if value is None or value == "":
        return "customer"
    if value not in ("customer", "representative"):
        raise HTTPException(status_code=403, detail={"error": "forbidden"})
    return value


def _require(role: str, allowed: set[str]) -> None:
    if role not in allowed:
        raise HTTPException(status_code=403, detail={"error": "forbidden"})


@app.get("/health")
def health() -> dict:
    return {"status": "live"}


@app.post("/questions")
def submit(body: SubmitIn, x_role: str | None = Header(default=None, alias="X-Role")):
    role = _role(x_role)
    _require(role, {"customer"})
    status, payload = submit_question(body.question or "", body.question_id)
    return JSONResponse(status_code=status, content=payload)


@app.get("/questions/{question_id}")
def read(question_id: str, x_role: str | None = Header(default=None, alias="X-Role")):
    role = _role(x_role)
    _require(role, {"customer"})
    status, payload = read_question(question_id)
    return JSONResponse(status_code=status, content=payload)


@app.get("/questions/{question_id}/approval")
def open_approval(question_id: str, x_role: str | None = Header(default=None, alias="X-Role")):
    role = _role(x_role)
    _require(role, {"representative"})
    status, payload = open_item(question_id)
    return JSONResponse(status_code=status, content=payload)


@app.put("/questions/{question_id}/draft")
def replace(
    question_id: str,
    body: ReplaceIn,
    x_role: str | None = Header(default=None, alias="X-Role"),
):
    role = _role(x_role)
    _require(role, {"representative"})
    status, payload = replace_draft(question_id, body.replacement or "")
    return JSONResponse(status_code=status, content=payload)


@app.post("/questions/{question_id}/approval")
def approve(question_id: str, x_role: str | None = Header(default=None, alias="X-Role")):
    role = _role(x_role)
    _require(role, {"representative"})
    status, payload = record_approval(question_id)
    return JSONResponse(status_code=status, content=payload)
