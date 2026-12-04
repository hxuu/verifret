"""Public MCP rule schema and fixed synthetic fixture."""

import logging
from typing import Any

import anyio
from mcp.server import Server
from mcp.server.stdio import stdio_server
from mcp.types import Tool
from pydantic import ValidationError

from .rules.reconciliation import FIELDS, FieldRef, Observation, RulePlan, evaluate

server = Server("Verifret rule authoring")
_TOPICS = ("reconciliation", "rules", "fields", "schema")
_PLAN_SCHEMA = RulePlan.model_json_schema()

_FIXTURE = (
    Observation(ref=FieldRef(side="exporter", field="gross_weight"), value="1040", evidence="synthetic:1", confirmed=True),
    Observation(ref=FieldRef(side="importer", field="net_weight"), value="960", evidence="synthetic:2", confirmed=True),
    Observation(ref=FieldRef(side="importer", field="packaging_weight"), value="40", evidence="synthetic:3", confirmed=True),
    Observation(ref=FieldRef(side="exporter", field="stamp_present"), value="absent", evidence="synthetic:4", confirmed=True),
    Observation(ref=FieldRef(side="exporter", field="signature_present"), value="present", evidence="synthetic:5", confirmed=True),
    Observation(ref=FieldRef(side="importer", field="domiciliation_date"), value="2026-01-05", evidence="synthetic:6", confirmed=True),
    Observation(ref=FieldRef(side="exporter", field="transport_issue_date"), value="2026-01-06", evidence="synthetic:7", confirmed=True),
)


@server.list_tools()
async def list_tools() -> list[Tool]:
    return [
        Tool(
            name="search_tools", description="Discover the public typed rule language.",
            inputSchema={
                "type": "object", "properties": {"topic": {"type": "string", "enum": _TOPICS}},
                "additionalProperties": False,
            },
        ),
        Tool(
            name="execute", description="Test a declarative rule plan against the fixed synthetic fixture.",
            inputSchema={
                "type": "object", "properties": {"plan": {"$ref": "#/$defs/RulePlan"}},
                "required": ["plan"], "additionalProperties": False,
                "$defs": {**_PLAN_SCHEMA["$defs"], "RulePlan": {
                    key: value for key, value in _PLAN_SCHEMA.items() if key != "$defs"
                }},
            },
        ),
    ]


@server.call_tool(validate_input=False)
async def call_tool(name: str, arguments: dict[str, Any]) -> dict[str, Any]:
    # SDK validation errors can include the full rejected argument. Return fixed errors at this boundary.
    if name == "search_tools":
        topic = arguments.get("topic", "reconciliation")
        if set(arguments) - {"topic"} or not isinstance(topic, str) or topic not in _TOPICS:
            return {"status": "unknown_topic", "topics": _TOPICS}
        return {"fields": FIELDS, "plan_schema": _PLAN_SCHEMA, "executor": "synthetic_fixture_only"}
    if name != "execute":
        return {"status": "unknown_tool"}
    invalid = {"status": "invalid_plan", "action": "See search_tools for the public schema"}
    if set(arguments) != {"plan"} or not isinstance(arguments["plan"], dict):
        return invalid
    try:
        program = RulePlan.model_validate(arguments["plan"])
    except ValidationError:
        return invalid
    return {
        "status": "tested_on_synthetic_fixture",
        "findings": [{"check": item.check, "status": item.status} for item in evaluate(program, _FIXTURE)],
    }


async def serve() -> None:
    # The SDK can log the contents of invalid protocol envelopes while validating requests.
    logging.disable(logging.CRITICAL)
    async with stdio_server() as (incoming, outgoing):
        await server.run(incoming, outgoing, server.create_initialization_options())


if __name__ == "__main__":
    anyio.run(serve)
