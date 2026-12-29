"""Readiness summary drafter. Deterministic template: every checklist item is named, so nothing is hidden.

No LLM adapter is included. A model may draft prose later, but the tracker checks that every item still appears.
"""

from __future__ import annotations

from typing import Any


def draft_readiness(name: str, stage: str, rows: list[dict[str, Any]]) -> str:
    done = [r["item"] for r in rows if r["status"] == "evidenced"]
    open_ = [r["item"] for r in rows if r["status"] == "open"]
    lines = [f"{name} is in stage '{stage}'."]
    lines += [f"- {r['item']}: {r['status']}" + (f" ({r['evidence_uri']})" if r["evidence_uri"] else "") for r in rows]
    lines.append(f"{len(done)} evidenced, {len(open_)} open." if rows else "No checklist for this stage.")
    return "\n".join(lines)
