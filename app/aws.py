"""AWS adapters: Step Functions for the stage flow and CloudWatch for lifecycle metrics.

Used only when AGENTOPS_STAGE_STATE_MACHINE_ARN is set. Not exercised by unit tests.
"""

from __future__ import annotations

import json
from typing import Any

from app.config import Settings


class StageFlowAdapter:
    def __init__(self, settings: Settings) -> None:
        import boto3

        self._sfn = boto3.client("stepfunctions", region_name=settings.aws_region)
        self._arn = settings.stage_state_machine_arn

    def start_promotion(self, agent_id: str, from_stage: str, to_stage: str) -> str:
        resp = self._sfn.start_execution(stateMachineArn=self._arn,
                                         input=json.dumps({"agent_id": agent_id, "from": from_stage, "to": to_stage}))
        return resp["executionArn"]


def stage_counts_metric(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """CloudWatch metric data: number of agents per stage. Publishing is done by the caller."""
    counts: dict[str, int] = {}
    for row in rows:
        counts[row["stage"]] = counts.get(row["stage"], 0) + 1
    return [{"MetricName": "AgentsPerStage", "Dimensions": [{"Name": "Stage", "Value": s}], "Value": n}
            for s, n in sorted(counts.items())]
