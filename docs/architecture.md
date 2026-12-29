# Architecture: AgentOps Lifecycle Tracker

This diagram shows the FastAPI routes in `app/main.py`, the MCP server in `app/mcp_server.py` and the tracking assistant in `app/agent.py`, all of which call the lifecycle rules in `app/tools.py`. The `authorize` check denies by default, and only the platform lead holds the `promote` action, so the assistant can read and summarise but never move an agent. The Step Functions and CloudWatch shapes in `app/aws.py` are AWS stand-ins that no test calls.

```mermaid
flowchart LR
    Client["HTTP client (X-Role header)"] --> API["app/main.py FastAPI routes"]
    MCPHost["MCP host (stdio)"] --> MCP["app/mcp_server.py FastMCP tools"]
    API --> Tools["app/tools.py authorize, promote, checklist_status, history"]
    MCP --> Tools
    MCP --> Assistant["app/agent.py TrackingAssistant"]
    Assistant --> Tools
    Assistant --> LLM["app/llm.py draft_readiness"]
    Tools --> Store["app/store.py Store (MemoryStore or PostgresStore)"]
    Seed["app/seed.py synthetic agents"] --> Store
    Tools -. "AWS stand-in, not called" .-> AWS["app/aws.py Step Functions and CloudWatch shapes"]
```
