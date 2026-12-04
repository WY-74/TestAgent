import uuid
import asyncio

from agent import TestAgent
from tool_manager.manager import ToolManager
from utils.args_loader import parse_args
from utils.yaml_loader import load_yaml, cases_format_detection


async def main(argv=None) -> int:
    args = parse_args(argv)

    # Load and validate test cases from the specified YAML file.
    cases = load_yaml(args.file)
    cases_format_detection(cases)

    run_id = uuid.uuid4().hex

    agent = TestAgent()
    tool_manager = ToolManager()
    async with tool_manager.lifespan():
        reports = await agent.run(cases, tool_manager, run_id=run_id)
        print(reports)


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
