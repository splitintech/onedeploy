"""Run the official MCP ClientSession against a real stdio server subprocess."""
import json
import sys

import pytest

mcp = pytest.importorskip("mcp")
from mcp.client.stdio import stdio_client

from onedeploy import core
from onedeploy.cli import machine_schema
from onedeploy.errors import OnedeployError
from jsonschema import validate


@pytest.mark.asyncio
async def test_read_only_mcp_journey(tmp_path):
    checkout = tmp_path / "checkout"
    checkout.mkdir()
    (checkout / "Dockerfile").write_text('FROM scratch\nEXPOSE 8000\nCMD ["demo"]\n')
    states = tmp_path / "states"
    states.mkdir(mode=0o700)
    deployment_id = "d" * 64
    state = states / f"{deployment_id}.json"
    state.write_text(json.dumps({
        "state": "succeeded", "layers": {"deployment_observed": True, "readiness_passed": False},
        "plan": {"manifest": {}, "source": {"root": str(checkout)}},
    }))
    state.chmod(0o600)

    command = mcp.StdioServerParameters(
        command=sys.executable,
        args=["-m", "onedeploy", "mcp", "--root", str(checkout), "--allow-dirty", "--state-dir", str(states)],
    )
    async with stdio_client(command) as (reader, writer), mcp.ClientSession(reader, writer) as client:
        await client.initialize()
        tools = await client.list_tools()
        assert {tool.name for tool in tools.tools} == {"discover", "resolve", "plan", "status", "schema"}
        assert all(tool.annotations.readOnlyHint for tool in tools.tools)

        async def call(name, args):
            response = await client.call_tool(name, args)
            payload = response.structuredContent
            validate(payload, machine_schema("result"))
            assert bool(response.isError) == (payload["status"] == "error")
            return payload

        discovery = await call("discover", {"provider": "railway"})
        assert discovery["result"]["status"] == "input_required"
        unsupported = await call("discover", {"provider": "modal"})
        assert unsupported["result"]["status"] == "unsupported_capability"
        missing = await call("resolve", {"provider": "railway"})
        assert missing["error"]["details"]["status"] == "input_required"
        answers = {"name": "test-app", "profile": "docker-http", "trust_code": True, "runtime": {"port": 8000},
                   "target": {"account": "a", "project": "p", "environment": "e", "service": "s"}}
        profile = await call("resolve", {"provider": "railway", "answers": answers})
        assert profile["result"]["manifest"]["target"] == answers["target"], profile
        preview = await call("plan", {"provider": "railway", "answers": answers})
        expected = preview["result"]
        assert expected["phase"] == "planned" and expected["remote_preconditions"] is None
        assert expected["config_binding"] is None
        assert not (checkout / ".onedeploy").exists()
        with pytest.raises(OnedeployError, match="Local-only preview cannot execute"):
            core.deploy(expected, approval=expected["id"])

        receipt = await call("status", {"deployment_id": deployment_id})
        assert receipt["result"]["phase"] == "executed" and "remote" not in receipt["result"]
        assert (await call("schema", {"kind": "result"}))["result"] == machine_schema("result")
        assert (await call("deploy", {"approval": expected["id"]}))["error"]["code"] == "unsupported_capability"
        foreign = state.with_name("b" * 64 + ".json")
        foreign.write_text(state.read_text().replace(str(checkout), str(tmp_path / "unrelated")))
        foreign.chmod(0o600)
        assert (await call("status", {"deployment_id": "b" * 64}))["error"]["code"] == "invalid_config"
        bad = await call("discover", {"provider": "railway", "path": "/private/value-that-must-not-echo"})
        assert bad["error"]["code"] == "invalid_config" and "value-that-must-not-echo" not in json.dumps(bad)
