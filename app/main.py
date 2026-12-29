"""HTTP API for the AgentOps lifecycle tracker. Swagger UI at /docs, OpenAPI at /openapi.json.

The caller's role comes from the X-Role header set by the gateway, never from the body.
"""

from __future__ import annotations

from typing import Any

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from app import mcp_server
from app.agent import TrackingAssistant
from app.config import Settings, get_settings
from app.seed import seed
from app.store import Store, build_store
from app.tools import (PromotionBlocked, attach_evidence, authorize, checklist_status, history, promote,
                       register_agent, tracker_rows)

app = FastAPI(
    title="AgentOps Lifecycle Tracker (ch41)",
    version="0.1.0",
    description="Tracks each internal agent through design, build, release, operate and retire. Checks the stage "
                "checklist against attached evidence, blocks promotion while items are open, drafts a readiness "
                "summary, and keeps the full history. The tracking assistant cannot promote. "
                "PRD: PRD-CH41-AGENTOPS-LIFECYCLE-TRACKER.",
)


class ErrorOut(BaseModel):
    code: str
    message: str


class AgentIn(BaseModel):
    name: str = Field(min_length=3, max_length=60, examples=["invoice-helper-bot"])
    owner: str = Field(min_length=2, max_length=60, examples=["team-finance"])


class AgentOut(BaseModel):
    id: str
    name: str
    owner: str
    stage: str


class TrackerRowOut(AgentOut):
    open_items: int


class EvidenceIn(BaseModel):
    item_key: str = Field(min_length=3, max_length=60, examples=["security-review"])
    uri: str = Field(min_length=3, max_length=300, examples=["s3://synthetic-evidence/AGT-009/security.pdf"])


class EvidenceOut(BaseModel):
    id: str
    agent_id: str
    item_key: str
    uri: str
    attached_by: str


class ChecklistRowOut(BaseModel):
    item: str
    status: str = Field(description="evidenced or open")
    evidence_uri: str | None


class PromotionIn(BaseModel):
    decision: str = Field(min_length=3, max_length=200, examples=["Approved after release review"])


class TransitionOut(BaseModel):
    id: str
    agent_id: str
    from_stage: str | None = Field(alias="from")
    to: str
    actor: str
    at: str
    decision: str

    model_config = {"populate_by_name": True}


class ReadinessOut(BaseModel):
    text: str
    open_items: list[str]
    trace: list[str]


_state: dict[str, Any] = {}


def get_store() -> Store:
    return _state["store"]


def get_role(request: Request) -> str:
    role = request.headers.get("X-Role")
    if not role:
        raise HTTPException(status_code=401, detail={"code": "unauthenticated", "message": "X-Role header is required"})
    return role


def require(action: str):
    def check(role: str = Depends(get_role)) -> str:
        try:
            authorize(role, action)
        except PermissionError as exc:
            raise HTTPException(status_code=403, detail={"code": "forbidden", "message": str(exc)}) from exc
        return role
    return check


def not_found(what: str) -> HTTPException:
    return HTTPException(status_code=404, detail={"code": "not_found", "message": f"{what} not found"})


@app.on_event("startup")
def startup() -> None:
    settings: Settings = get_settings()
    store = build_store(settings.database_url)
    seed(store)
    _state["store"] = store
    mcp_server.bind(store)


@app.exception_handler(HTTPException)
async def http_error(request: Request, exc: HTTPException) -> JSONResponse:
    detail = exc.detail if isinstance(exc.detail, dict) else {"code": "error", "message": str(exc.detail)}
    return JSONResponse(status_code=exc.status_code, content=detail)


@app.get("/health/live", tags=["health"], summary="Liveness probe")
def live() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/health/ready", tags=["health"], summary="Readiness probe")
def ready() -> dict[str, Any]:
    s = get_settings()
    return {"status": "ok", "store": "postgres" if s.database_url else "memory"}


@app.get("/v1/agents", response_model=list[TrackerRowOut], tags=["tracker"],
         summary="Tracker: every agent with its stage and open checklist items",
         responses={401: {"model": ErrorOut}, 403: {"model": ErrorOut}})
def list_agents(role: str = Depends(require("read"))) -> list[TrackerRowOut]:
    return [TrackerRowOut(**r) for r in tracker_rows(get_store())]


@app.post("/v1/agents", response_model=AgentOut, status_code=201, tags=["agents"],
          summary="Register a new agent (starts in design)",
          responses={401: {"model": ErrorOut}, 403: {"model": ErrorOut}})
def create_agent(body: AgentIn, role: str = Depends(require("register"))) -> AgentOut:
    agent = register_agent(get_store(), role, body.name, body.owner)
    return AgentOut(**agent)


@app.post("/v1/agents/{agent_id}/evidence", response_model=EvidenceOut, status_code=201, tags=["agents"],
          summary="Attach evidence for a checklist item",
          responses={401: {"model": ErrorOut}, 403: {"model": ErrorOut}, 404: {"model": ErrorOut}, 422: {"model": ErrorOut}})
def add_evidence(agent_id: str, body: EvidenceIn, role: str = Depends(require("attach_evidence"))) -> EvidenceOut:
    try:
        record = attach_evidence(get_store(), role, agent_id, body.item_key, body.uri)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail={"code": "unknown_item", "message": str(exc)}) from exc
    if record is None:
        raise not_found("agent")
    return EvidenceOut(**record)


@app.get("/v1/agents/{agent_id}/checklist", response_model=list[ChecklistRowOut], tags=["agents"],
         summary="Checklist status for the agent's current stage",
         responses={401: {"model": ErrorOut}, 403: {"model": ErrorOut}, 404: {"model": ErrorOut}})
def checklist(agent_id: str, role: str = Depends(require("checklist"))) -> list[ChecklistRowOut]:
    rows = checklist_status(get_store(), role, agent_id)
    if rows is None:
        raise not_found("agent")
    return [ChecklistRowOut(**r) for r in rows]


@app.post("/v1/agents/{agent_id}/promotions", response_model=AgentOut, tags=["agents"],
          summary="Promote the agent to the next stage (platform lead; blocked while checklist items are open)",
          responses={401: {"model": ErrorOut}, 403: {"model": ErrorOut}, 404: {"model": ErrorOut},
                     409: {"model": ErrorOut}, 422: {"model": ErrorOut}})
def promote_agent(agent_id: str, body: PromotionIn, role: str = Depends(require("promote"))) -> AgentOut:
    try:
        agent = promote(get_store(), role, agent_id, body.decision)
    except PromotionBlocked as exc:
        raise HTTPException(status_code=409, detail={"code": "promotion_blocked",
                                                     "message": f"open checklist items: {', '.join(exc.open_items)}"}) from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail={"code": "invalid_transition", "message": str(exc)}) from exc
    if agent is None:
        raise not_found("agent")
    return AgentOut(**agent)


@app.get("/v1/agents/{agent_id}/readiness-summary", response_model=ReadinessOut, tags=["agents"],
         summary="Readiness summary that cites every checklist item",
         responses={401: {"model": ErrorOut}, 403: {"model": ErrorOut}, 404: {"model": ErrorOut}})
def readiness(agent_id: str, role: str = Depends(require("summary"))) -> ReadinessOut:
    report = TrackingAssistant(get_store()).readiness(role, agent_id)
    if report is None:
        raise not_found("agent")
    return ReadinessOut(text=report.text, open_items=report.open_items, trace=report.trace)


@app.get("/v1/agents/{agent_id}/history", response_model=list[TransitionOut], tags=["agents"],
         summary="Full stage history with actor and decision",
         responses={401: {"model": ErrorOut}, 403: {"model": ErrorOut}})
def agent_history(agent_id: str, role: str = Depends(require("history"))) -> list[TransitionOut]:
    return [TransitionOut(**t) for t in history(get_store(), role, agent_id)]
