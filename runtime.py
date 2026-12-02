import json
from pydantic import BaseModel
from typing import Any, Awaitable, Callable
from tool_manager.manager import ToolManager
from model.llm import LLM
from messages import Messages

# from core.prompts.error import PARSE_LLM_RESPONSE_ERROR, RESULT_HANDLER_ERROR, ACTION_EMPTY_ERROR, ACTION_HANDLER_ERROR
# from core.structure import ReAct, AgentPayload, ActionPayload

ActionHandler = Callable[[str, str], Awaitable[Any]]
ResultHandler = Callable[[str, str], Awaitable[Any]]


class RunTime:
    def __init__(self, max_loops: int = 5):
        self.max_loops = max_loops

    async def run(
        self,
        model: LLM,
        messages: Messages,
        tool_manager: ToolManager,
        *,
        result_handler: ResultHandler,
        action_handler: ActionHandler,
        caller: str = "TestAgent",
    ) -> BaseModel:
        available_tools = tool_manager.get_available_tools_definition()

        for i in range(self.max_loops):
            response = await model.response_context(messages.messages, tools=available_tools)
            messages.add_assistant_message(response)

            # Handle results from the LLM response
            if not response.tool_calls:
                result = await result_handler(response.content)
                return result

            # Handle action from the LLM response
            for tc in response.tool_calls:
                observation = await action_handler(tc)
                messages.add_tool_result_message(tc.id, tc.function.name, observation)

        # raise Exception("[任务步数不足]很遗憾未能完成任务!")
