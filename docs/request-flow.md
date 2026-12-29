# Request Flow: Promotion Request

This sequence follows a promotion request at `POST /v1/agents/{id}/promotions` from the HTTP call through the role check, the open-item check and the transition record. The same `promote` function runs for the `promotion.request` MCP tool. A caller without the `promote` action gets 403, and a stage with open checklist items gets 409 `promotion_blocked` with nothing written.

```mermaid
sequenceDiagram
    participant Client as HTTP client
    participant API as app/main.py
    participant Tools as app/tools.py
    participant Store as Store
    Client->>API: POST /v1/agents/AGT-002/promotions (X-Role platform-lead)
    API->>Tools: require("promote") calls authorize
    alt role lacks promote
        API-->>Client: 403 forbidden
    else allowed
        API->>Tools: promote(store, role, agent_id, decision)
        Tools->>Store: get agent record
        Tools->>Tools: open_items for the current stage
        alt open checklist items remain
            Tools-->>API: PromotionBlocked
            API-->>Client: 409 promotion_blocked with item names
        else none open
            Tools->>Store: put agent with next stage
            Tools->>Store: put transition (from, to, actor, at, decision)
            Tools-->>API: updated agent
            API-->>Client: 200 AgentOut
        end
    end
```
