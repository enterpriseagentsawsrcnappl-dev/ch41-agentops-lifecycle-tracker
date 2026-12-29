# AgentOps Lifecycle Tracker (ch41)

A tracker for internal agents as they move through five stages: design, build, release, operate and retire.
Each stage has a checklist. Evidence attached to an agent satisfies an item. Promotion is blocked while any
item for the current stage is open, and only a platform lead can promote. A tracking assistant drafts a
readiness summary that cites every checklist item, but it has no promote permission. All agents are synthetic.

## Architecture

```
X-Role header ──> authorize(role, action)   deny by default
                 agent-owner: register, attach evidence, read
                 platform-lead: all of the above + promote, summary, history
                 tracker-assistant: read, checklist, summary  (no promote)
                 auditor: read, history, checklist

tools.py
  CHECKLISTS per stage (design, build, release, operate, retire)
  promote(): next stage only; PromotionBlocked while the current stage has open items; records actor and decision
  history(): every transition with from, to, actor, time and decision
  tracker_rows(): every agent with stage and open-item count
agent.py: TrackingAssistant (plain loop) builds the readiness summary; asserts every item is cited
aws.py (not used by tests): Step Functions start_execution for the stage flow, CloudWatch metric shape
Store: MemoryStore (tests) / PostgresStore (compose)
```

The stage flow is a plain state check in `tools.py`, not a LangGraph graph and not Step Functions. No
approval graph is needed for a single promotion decision, so LangGraph is not used here.

## Endpoints

Swagger UI: http://localhost:19041/docs (OpenAPI at `/openapi.json`). All routes except health need `X-Role`.

| Method | Path | Role | Purpose |
|---|---|---|---|
| GET | `/health/live`, `/health/ready` | none | probes |
| GET | `/v1/agents` | read | tracker: every agent with stage and open items |
| POST | `/v1/agents` | agent-owner, platform-lead | register an agent (starts in design, 201) |
| POST | `/v1/agents/{id}/evidence` | agent-owner, platform-lead | attach evidence for a checklist item (201; 422 for an unknown item) |
| GET | `/v1/agents/{id}/checklist` | checklist | status for the current stage |
| POST | `/v1/agents/{id}/promotions` | platform-lead | promote one stage (409 `promotion_blocked` while items are open) |
| GET | `/v1/agents/{id}/readiness-summary` | summary | summary citing every checklist item |
| GET | `/v1/agents/{id}/history` | history | full stage history with actor and decision |

Errors use `{"code", "message"}`: 401 `unauthenticated`, 403 `forbidden`, 404 `not_found`, 409 `promotion_blocked`, 422.

## MCP tools

`python -m app.mcp_server` (stdio). Each tool takes `role`.

| Tool | Permission | Purpose |
|---|---|---|
| `agents.list` | read | tracker rows |
| `checklist.check` | checklist | checklist for an agent's current stage |
| `readiness.summary` | summary | readiness summary |
| `promotion.request` | promote | promote an agent (platform lead only) |

## Architecture and flow diagrams

Short forms are below. Full versions are in `docs/`.

```mermaid
flowchart LR
    Client["HTTP client"] --> API["app/main.py routes"]
    Host["MCP host"] --> MCP["app/mcp_server.py tools"]
    API --> Tools["app/tools.py lifecycle rules"]
    MCP --> Tools
    MCP --> Assistant["app/agent.py TrackingAssistant"]
    Assistant --> Tools
    Tools --> Store["app/store.py Store"]
```

```mermaid
sequenceDiagram
    participant C as Client
    participant API as app/main.py
    participant T as app/tools.py
    C->>API: POST /v1/agents/{id}/promotions (platform-lead)
    API->>T: promote(role, agent_id, decision)
    T-->>API: PromotionBlocked or updated agent
    API-->>C: 409 promotion_blocked or 200 AgentOut
```

```mermaid
stateDiagram-v2
    [*] --> Design
    Design --> Build: promote, items evidenced
    Build --> Release: promote, items evidenced
    Release --> Operate: promote, items evidenced
    Operate --> Retire: promote, items evidenced
    Design --> Design: blocked while items open
    Build --> Build: blocked while items open
    Release --> Release: blocked while items open
    Operate --> Operate: blocked while items open
```

```mermaid
sequenceDiagram
    participant Host as MCP host
    participant Srv as app/mcp_server.py
    participant T as app/tools.py
    Host->>Srv: promotion.request (role, agent_id, decision)
    Srv->>T: promote, which calls authorize(promote)
    T-->>Srv: allowed, PromotionBlocked, or PermissionError
    Srv-->>Host: agent or tool error
```

- [Architecture](docs/architecture.md)
- [Request flow](docs/request-flow.md)
- [Agentic flow](docs/agentic-flow.md)
- [MCP and agent invocations](docs/mcp-agent-invocations.md)

## Run with Docker Compose

```
docker compose up --build
curl -H 'X-Role: tracker-assistant' http://localhost:19041/v1/agents
curl -X POST -H 'X-Role: platform-lead' -H 'Content-Type: application/json' \
  -d '{"decision":"Approved"}' http://localhost:19041/v1/agents/AGT-002/promotions   # 409 until evidence is attached
```

Postgres (pgvector image; no vector columns are needed) listens on port 25041. The demo database
password in `docker-compose.yml` is local only.

## Tests

```
python -m pytest -q tests/unit --cov=app --cov-report=term
```

Measured: **29 passed**. Line coverage of `app/`: **85%** overall; **89%** excluding `app/aws.py`
(AWS adapter, excluded by convention; no unit tests).

Acceptance criteria covered by tests:
- promotion is blocked when evidence is missing (`test_promotion_is_blocked_when_evidence_is_missing`)
- readiness summary cites each checklist item (`test_readiness_summary_cites_every_checklist_item`)
- history shows every stage change with the actor (`test_history_shows_every_stage_change_with_actor`)
- tracker shows 200+ agents in under 2 seconds, offline (`test_tracker_shows_many_agents_quickly`)
- safety: only the platform lead can promote; the assistant cannot (`test_only_platform_lead_can_promote_and_assistant_cannot`, `test_assistant_cannot_promote`); unknown checklist items are rejected; unknown roles are denied

## Docker verification (measured)

- `GET /health/live` returned `{"status":"ok"}`.
- `GET /v1/agents` (tracker-assistant) returned four agents, with `AGT-002` at `release` and 1 open item.
- `POST /v1/agents/AGT-002/promotions` (platform-lead) returned 409 `promotion_blocked`: `open checklist items: platform-approval-record`.
- `GET /v1/agents/AGT-002/readiness-summary` cited all three release items (two evidenced, one open).

## Not exercised

- `app/aws.py`: Step Functions (`start_execution` for the stage flow) and the CloudWatch metric shape are not called by tests or by the compose check.
- Amazon DynamoDB (agent records) and Amazon S3 (evidence): the store is the local record store; evidence URIs are strings, not objects that are read.
- Amazon Bedrock (readiness summary wording): the summary is a deterministic template.
- AWS Lambda and Amazon CloudWatch dashboards are not implemented.
- The Step Functions stage flow is a plain state check, not a deployed state machine.
