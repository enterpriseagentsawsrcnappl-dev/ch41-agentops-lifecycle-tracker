# Agentic Flow: Agent Lifecycle Stages

This state diagram shows the five stages an agent moves through in `app/tools.py`: design, build, release, operate and retire. Each promotion moves one step, and it is blocked while any checklist item for the current stage has no evidence. The tracking assistant in `app/agent.py` runs no state changes of its own; it only drafts a summary of the current stage.

```mermaid
stateDiagram-v2
    [*] --> Design: register agent
    Design --> Design: promotion blocked, items open
    Design --> Build: promote, items evidenced
    Build --> Build: promotion blocked, items open
    Build --> Release: promote, items evidenced
    Release --> Release: promotion blocked, items open
    Release --> Operate: promote, items evidenced
    Operate --> Operate: promotion blocked, items open
    Operate --> Retire: promote, items evidenced
    Retire --> [*]
```
