import os
import json
from pathlib import Path
from typing import List, Dict, Any, TypedDict
from mcp.client.stdio import stdio_client
from mcp import ClientSession, StdioServerParameters, Tool
from contextlib import AsyncExitStack, asynccontextmanager


class MCP(TypedDict):
    session: ClientSession
    tool: Tool


class ToolManager:
    def __init__(self, run_id: str):
        self.run_id = run_id
        self.sessions: Dict = {}  # MCPServer and SkillServer
        self.mcp: Dict[str, MCP] = {}  # MCPServerName.ToolName -> {"session": ..., "tool": ...}
        self.skill = {}

    def _resolve_env_value(self, value: Any) -> str:
        if not isinstance(value, str):
            return str(value)

        if value.startswith("${") and value.endswith("}"):
            return os.environ.get(value[2:-1], "")
        return value

    def _load_mcp_config(self):
        _map = Path(__file__).resolve().parent / "mcp.json"

        mcp = json.loads(_map.read_text(encoding="utf-8"))
        for name, cfg in mcp.items():
            if "env" in cfg and cfg["env"] != {}:
                env = {}
                for key, value in cfg.get("env", {}).items():
                    env[key] = self._resolve_env_value(value)
                mcp[name]["env"] = env

        return mcp

    def _load_skill_config(self):
        _map = Path(__file__).resolve().parent / "skill.json"

        return json.loads(_map.read_text(encoding="utf-8"))

    @asynccontextmanager
    async def _open_mcp_session(self, cfg: Dict):
        params = StdioServerParameters(
            command=cfg["command"],
            args=cfg.get("args", []),
            env={**os.environ, **cfg.get("env", {}), "RUN_ID": self.run_id},
        )

        async with stdio_client(params) as (read_stream, write_stream):
            async with ClientSession(read_stream, write_stream) as session:
                await session.initialize()
                yield session

    async def _mcp_register(self, name: str, cfg: Dict, stack: AsyncExitStack):
        session = await stack.enter_async_context(self._open_mcp_session(cfg))
        self.sessions[name] = session

        tools = await session.list_tools()
        for tool in tools.tools:
            self.mcp[f"{name}-{tool.name}"] = {"session": name, "tool": tool}

    def _skill_register(self, name: str, cfg: Dict):
        return

    @asynccontextmanager
    async def lifespan(self):
        mcp = self._load_mcp_config()

        async with AsyncExitStack() as stack:
            for name, cfg in mcp.items():
                await self._mcp_register(name, cfg, stack)

            yield self

    def get_available_tools_definition(self) -> List[dict]:
        tools = []
        for name, tool in self.mcp.items():
            tools.append(
                {
                    "type": "function",
                    "function": {
                        "name": name,
                        "description": tool["tool"].description,
                        "parameters": tool["tool"].input_schema,
                    },
                }
            )
        return tools

    async def call_mcp_tool(self, tool_full_name: str, args: dict[str, Any]):
        mcp: MCP = self.mcp.get(tool_full_name)
        session: ClientSession = self.sessions[mcp["session"]]
        result = await session.call_tool(mcp["tool"].name, args)

        parts = []
        for item in result.content:
            if getattr(item, "type", None) == "text":
                parts.append(item.text)
            else:
                parts.append(str(item))
        return "".join(parts)
