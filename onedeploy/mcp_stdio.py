"""Host-scoped MCP access to passive discovery, local plans and journal receipts."""
import asyncio
import json

from jsonschema import Draft202012Validator

from . import __version__, config, core, discovery
from .cli import envelope, machine_schema, resolution_error
from .errors import OnedeployError


def serve(root, *, state_dir=None, allow_dirty=False):
    try:
        from mcp import types
        from mcp.server import Server
        from mcp.server.stdio import stdio_server
    except ModuleNotFoundError:
        raise OnedeployError("unsupported_capability", "Install the onedeploy[mcp] extra to use the stdio server.") from None

    root = core._no_symlink(root)
    if not root.is_dir():
        raise OnedeployError("invalid_config", "The MCP root must be an existing project directory.")
    if state_dir is not None:
        state_dir = core._no_symlink(state_dir)
        if not state_dir.is_dir():
            raise OnedeployError("invalid_config", "The MCP receipt directory must already exist.")

    provider = {"type": "string", "enum": ["railway", "daytona", "modal"]}
    source = {"provider": provider, "answers": discovery.answers_schema()}
    result_schema = machine_schema("result")
    tools = {}
    server = Server("onedeploy", version=__version__,
                    instructions="Inspect one local project. Deployment requires separate operator approval through the host CLI.")

    def tool(command, description, properties, required):
        def add(handler):
            schema = {"type": "object", "properties": properties, "required": required, "additionalProperties": False}
            definition = types.Tool(name=command, description=description, inputSchema=schema, outputSchema=result_schema,
                                    annotations=types.ToolAnnotations(readOnlyHint=True, openWorldHint=False))
            tools[command] = (definition, Draft202012Validator(schema), handler)
            return handler
        return add

    @tool("discover", "Passively discover a general deployment profile in the host-selected checkout.", {"provider": provider}, ["provider"])
    def discover(provider):
        return discovery.discover(root, provider)

    @tool("resolve", "Resolve a profile using nonsecret typed answers and freshly discovered source.", source, ["provider"])
    def resolve(provider, answers=None):
        return discovery.resolve(discover(provider), answers)

    @tool("plan", "Preview an offline, non-executable plan without resolving credentials or saving a plan file.", source, ["provider"])
    def plan(provider, answers=None):
        profile = resolve(provider, answers)
        manifest, project = discovery.validate_profile(profile)
        result = core._make_plan(manifest, project, None, allow_dirty=allow_dirty, read_only=True)
        result["normalized_profile"] = profile
        result["id"] = core._plan_id(result)
        return result

    if state_dir is not None:
        @tool("status", "Read a local deployment receipt for this project without provider access.",
              {"deployment_id": {"type": "string", "pattern": "^[a-f0-9]{64}$"}}, ["deployment_id"])
        def status(deployment_id):
            return core.status_receipt(deployment_id, state_dir=state_dir, source_root=root)

    kinds = ["manifest", "discovery", "profile", "intent", "answers", "resolution", "result", "progress", "error"]

    @tool("schema", "Return the schema shared by the shell CLI and MCP tools.",
          {"kind": {"type": "string", "enum": kinds}}, ["kind"])
    def schema(kind):
        return config.schema() if kind == "manifest" else machine_schema(kind)

    @server.list_tools()
    async def list_tools():
        return [definition for definition, _, _ in tools.values()]

    @server.call_tool(validate_input=False)
    async def call_tool(name, arguments):
        try:
            if name not in tools:
                raise OnedeployError("unsupported_capability", "This tool is outside the local MCP capability set.")
            _, validator, handler = tools[name]
            if not validator.is_valid(arguments):
                raise OnedeployError("invalid_config", "Use the declared arguments and supply nonsecret values only.")
            payload = envelope(name, result=await asyncio.to_thread(handler, **arguments))
        except OnedeployError as error:
            payload = envelope(name, error=resolution_error(error, "resolve" if name == "plan" else name))
        except Exception:
            error = OnedeployError("internal_error", "Local inspection failed.")
            payload = envelope(name, error=error.to_dict())
        return types.CallToolResult(
            structuredContent=payload, content=[types.TextContent(type="text", text=json.dumps(payload))],
            isError=payload["error"] is not None,
        )

    async def run():
        async with stdio_server() as (read_stream, write_stream):
            await server.run(read_stream, write_stream, server.create_initialization_options())

    asyncio.run(run())
