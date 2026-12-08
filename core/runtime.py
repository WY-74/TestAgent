import json
from pydantic import BaseModel, ValidationError
from typing import Any, Awaitable, Callable

from .tool_manager.manager import ToolManager
from .model.llm import LLM
from .messages import Messages
from utils.error import RunTimeError

ActionHandler = Callable[[str, str], Awaitable[Any]]
ResultHandler = Callable[[str, str], Awaitable[Any]]


class RunTimeResult(BaseModel):
    result: str
    reason: str


class RunTime:
    def __init__(self):
        self.max_loops = 20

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

                try:
                    _ = RunTimeResult.model_validate_json(result)
                except (json.JSONDecodeError, ValidationError) as e:
                    messages.add_message("user", f"Error parsing result: {str(e)}")
                    continue

                return result

            # Handle action from the LLM response
            for tc in response.tool_calls:
                observation = await action_handler(tc)
                messages.add_tool_result_message(tc.id, tc.function.name, observation)

        raise RunTimeError("Exceeded max_loops")
