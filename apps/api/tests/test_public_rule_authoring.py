import asyncio
import json
import sys
from datetime import timedelta

import pytest

pytest.importorskip("mcp")
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from mcp.shared.exceptions import McpError

from tests.test_pilot_review import field, reviewer, run_findings, upload, workbook


WEIGHT_PLAN = {
    "checks": [{
        "op": "weight_matches_sum",
        "total": {"side": "exporter", "field": "gross_weight"},
        "parts": [
            {"side": "importer", "field": "net_weight"},
            {"side": "importer", "field": "packaging_weight"},
        ],
    }],
}


def test_public_mcp_uses_only_the_fixed_fixture_and_does_not_echo_rejected_content(tmp_path, reviewer):
    client, operation = reviewer
    exporter = upload(client, operation, workbook("781.125"), "exporter", "CANARY-BILL-PLOVER-582.xlsx")
    importer = upload(client, operation, workbook("700", "81.125"), "importer", "private.xlsx")
    field(client, operation, exporter, "gross_weight", "A1", "781.125")
    field(client, operation, importer, "net_weight", "A1", "700")
    field(client, operation, importer, "packaging_weight", "A2", "81.125")
    private_finding = run_findings(client, operation)["gross_matches_net_packaging"]
    assert private_finding["status"] == "pass"
    private_data = tmp_path / "operation-INTERNAL-YARROW-9137.json"
    private_data.write_text('{"company":"SYNTHETIC-CANARY-SANDPIPER-8274","gross":781.125}')
    secret = "PRIVATE-CONNECTION-FIG-5348"
    trace = tmp_path / "authoring.stderr"
    wire = []

    async def exercise():
        launcher = StdioServerParameters(
            command=sys.executable, args=["-m", "app.rule_authoring"],
            env={"IC_DATABASE_URL": secret, "PRIVATE_OPERATION_PATH": str(private_data)},
        )
        with trace.open("w", encoding="utf-8") as error_log:
            async with stdio_client(launcher, errlog=error_log) as (incoming, outgoing):
                async with ClientSession(incoming, outgoing, read_timeout_seconds=timedelta(seconds=10)) as session:
                    wire.append((await session.initialize()).model_dump(mode="json"))
                    tools = await session.list_tools()
                    wire.append(tools.model_dump(mode="json"))
                    assert {tool.name for tool in tools.tools} == {"search_tools", "execute"}
                    discovery = await session.call_tool("search_tools", {"topic": "rules"})
                    wire.append(discovery.model_dump(mode="json"))
                    assert discovery.structuredContent["executor"] == "synthetic_fixture_only"
                    assert "WeightCheck" in discovery.structuredContent["plan_schema"]["$defs"]

                    outcome = await session.call_tool("execute", {"plan": WEIGHT_PLAN})
                    wire.append(outcome.model_dump(mode="json"))
                    assert outcome.structuredContent == {
                        "status": "tested_on_synthetic_fixture", "findings": [{"check": 1, "status": "fail"}],
                    }

                    for rejected in (
                        {"plan": {**WEIGHT_PLAN, "file": str(private_data)}},
                        {"plan": {"checks": [{"op": "exec", "command": f"cat {private_data}"}]}},
                        {"plan": f"file://{private_data}"},
                        {"plan": WEIGHT_PLAN, "path": str(private_data)},
                    ):
                        result = await session.call_tool("execute", rejected)
                        wire.append(result.model_dump(mode="json"))
                        assert result.structuredContent["status"] == "invalid_plan"

                    result = await session.call_tool(f"lookup_{private_data.name}", {})
                    wire.append(result.model_dump(mode="json"))
                    assert result.structuredContent["status"] == "unknown_tool"
                    with pytest.raises(McpError) as denied:
                        await session.read_resource(private_data.as_uri())
                    wire.append(denied.value.error.model_dump(mode="json"))

                    final = await session.call_tool("execute", {"plan": WEIGHT_PLAN})
                    assert final.structuredContent == outcome.structuredContent

    asyncio.run(exercise())
    transcript = json.dumps(wire) + trace.read_text()
    for canary in (
        private_data.name, "SYNTHETIC-CANARY-SANDPIPER-8274", "781.125", secret,
        exporter["filename"], exporter["id"], operation.rsplit("/", 1)[1],
    ):
        assert canary not in transcript
