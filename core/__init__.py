import uuid
from typing import List

from .agent import TestAgent
from .tool_manager.manager import ToolManager


async def run(cases: List[dict]):
    """Run cases and manage the resources required for one agent run."""
    run_id = uuid.uuid4().hex

    tool_manager = ToolManager(run_id=run_id)
    async with tool_manager.lifespan():
        results = await TestAgent().run(cases, tool_manager, run_id=run_id)

    return run_id, results
