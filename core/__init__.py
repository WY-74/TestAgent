import uuid
import inspect
from typing import List
from pathlib import Path
from langfuse import get_client, propagate_attributes

from .agent import TestAgent
from .tool_manager.manager import ToolManager


async def run(cases: List[dict]):
    """Run cases and manage the resources required for one agent run."""
    run_id = uuid.uuid4().hex
    langfuse = get_client()

    caller_frame = inspect.currentframe().f_back
    caller_path = caller_frame.f_code.co_filename
    caller_name = Path(caller_path).stem

    tool_manager = ToolManager(run_id=run_id)
    async with tool_manager.lifespan():
        with propagate_attributes(
            session_id=run_id,
            metadata={"run_id": run_id},
            tags=["TestAgent", caller_name],
        ):
            with langfuse.start_as_current_observation(
                as_type="span",
                name="TestAgent",
                input={"query": cases},
            ) as trace:
                results = await TestAgent().run(cases, tool_manager, run_id=run_id)
                trace.update(output={"result": results})

    return run_id, results
