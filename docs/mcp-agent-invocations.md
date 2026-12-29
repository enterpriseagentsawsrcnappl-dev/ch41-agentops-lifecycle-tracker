# MCP and Agent Invocations

This sequence shows how an MCP host calls the four tools in `app/mcp_server.py`. Every tool checks its permission with `authorize` in `app/tools.py` before it reads or changes a record, so the `tracker-assistant` role can list and summarise but gets a tool error for `promotion.request`. The `readiness.summary` tool runs the `TrackingAssistant`, which checks that every checklist item is cited in the draft.

```mermaid
sequenceDiagram
    participant Host as "MCP host"
    participant Srv as "app/mcp_server.py FastMCP"
    participant Tools as "app/tools.py"
    participant Assistant as "TrackingAssistant"
    participant Store as "Store"
    Host->>Srv: agents.list (role)
    Srv->>Tools: authorize(role, read), tracker_rows
    Tools->>Store: agent and evidence records
    Srv-->>Host: tracker rows
    Host->>Srv: readiness.summary (role, agent_id)
    Srv->>Assistant: readiness(role, agent_id)
    Assistant->>Tools: authorize(role, summary), checklist_status
    Assistant->>Assistant: draft text, assert every item is cited
    Srv-->>Host: text and open_items
    Host->>Srv: promotion.request (role, agent_id, decision)
    Srv->>Tools: promote, which calls authorize(role, promote)
    alt role is not platform-lead
        Tools-->>Srv: PermissionError
        Srv-->>Host: tool error
    else platform-lead and items open
        Tools-->>Srv: PromotionBlocked
        Srv-->>Host: tool error
    else platform-lead and items evidenced
        Tools->>Store: put agent and transition records
        Srv-->>Host: updated agent
    end
```
