"""MCP Code Mode for public schemas and a fixed synthetic fixture."""

from typing import Any

from mcp.server.fastmcp import FastMCP
from pydantic import ValidationError

from .rules.reconciliation import FIELDS, FieldRef, Observation, RulePlan, evaluate


server = FastMCP("Verifret rule authoring")

_FIXTURE = (
    Observation(ref=FieldRef(side="exporter", field="gross_weight"), value="1040", evidence="synthetic:1", confirmed=True),
    Observation(ref=FieldRef(side="importer", field="net_weight"), value="960", evidence="synthetic:2", confirmed=True),
    Observation(ref=FieldRef(side="importer", field="packaging_weight"), value="40", evidence="synthetic:3", confirmed=True),
    Observation(ref=FieldRef(side="exporter", field="stamp_present"), value="absent", evidence="synthetic:4", confirmed=True),
    Observation(ref=FieldRef(side="exporter", field="signature_present"), value="present", evidence="synthetic:5", confirmed=True),
)


@server.tool(structured_output=True)
def search_tools(topic: str = "reconciliation") -> dict[str, Any]:
    """Discover the public rule language. Use generic topics and field names only."""
    if topic.strip().casefold() not in {"reconciliation", "rules", "fields", "schema"}:
        return {"status": "unknown_topic", "topics": ["reconciliation", "rules", "fields", "schema"]}
    return {"fields": FIELDS, "plan_schema": RulePlan.model_json_schema(), "executor": "synthetic_fixture_only"}


@server.tool(structured_output=True)
def execute(plan: dict[str, Any]) -> dict[str, Any]:
    """Test a declarative rule program on Verifret's built-in synthetic fixture."""
    try:
        program = RulePlan.model_validate(plan)
    except ValidationError:
        return {"status": "invalid_plan", "action": "See search_tools for the public schema"}
    return {
        "status": "tested_on_synthetic_fixture",
        "findings": [{"check": result.check, "status": result.status} for result in evaluate(program, _FIXTURE)],
    }


if __name__ == "__main__":
    server.run(transport="stdio")
