import uuid
import asyncio
from pathlib import Path

from tool_manager.manager import ToolManager
from utils.args_loader import parse_args
from utils.yaml_loader import load_yaml
from utils.config_loader.loader import load_config
from utils.error import SystemInitError


async def main(argv=None) -> int:
    args = parse_args(argv)
    if args.command == "init":
        return args.func()

    # Check whether the system has completed initialization.
    spath = Path(__file__).resolve().parent / "utils" / "config_loader" / "structure.py"
    if not spath.exists():
        raise SystemInitError("System not initialized. Please run 'python . init' first.")

    config = load_config(args)

    from agent import TestAgent

    run_id = uuid.uuid4().hex
    agent = TestAgent(config)
    tool_manager = ToolManager()
    async with tool_manager.lifespan():
        cases = load_yaml(args.file)
        reports = await agent.run(cases, tool_manager, run_id=run_id)
        print(reports)


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
