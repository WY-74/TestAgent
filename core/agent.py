import json
from langfuse import get_client
from typing import List, Callable
from openai.types.chat import ChatCompletionMessageFunctionToolCall

from .tool_manager.manager import ToolManager
from .model.llm import LLM
from .messages import Messages
from .runtime import RunTime
from .prompts.loader import load_system_prompt, load_user_prompt


class TestAgentError(Exception): ...


class TestAgent:
    def __init__(self):
        self.model = LLM()
        self.messages = Messages()
        self.runner = RunTime()

    async def run(self, cases: List[dict], tool_manager: ToolManager, *, run_id: str, **kwargs):
        self._init_messages()
        results = []

        for case in cases:
            ((case_id, detail),) = case.items()
            self.messages.add_message("system", f"CaseId: {case_id}")
            self.messages.add_message("user", load_user_prompt(case_detail=detail))

            with get_client().start_as_current_observation(
                as_type="span",
                name="agent.main",
                input={"query": case},
            ) as span:
                result = await self.runner.run(
                    self.model,
                    self.messages,
                    tool_manager,
                    result_handler=self._handle_result(case_id),
                    action_handler=self._handle_action(tool_manager),
                )
                span.update(output=result)

            results.append(result)
            self.messages.reset_messages()

        return results

    def _init_messages(self) -> None:
        system_prompt = load_system_prompt()
        self.messages.add_message("system", system_prompt)

    def _handle_action(self, tool_manager: ToolManager) -> Callable:
        async def handler(tc: ChatCompletionMessageFunctionToolCall):
            # try:
            args = json.loads(tc.function.arguments or "{}")
            # except json.JSONDecodeError:
            #     return json.dumps({"error": f"Error parsing arguments. Please re-check the format and return."}, ensure_ascii=False)

            result = await tool_manager.call_mcp_tool(tc.function.name, args)
            return result

        return handler

    def _handle_result(self, case_id: str) -> Callable:
        async def handler(result):
            try:
                result = json.loads(result)
            except json.JSONDecodeError as e:
                raise TestAgentError("Error parsing result. Please re-check the format and return.")

            result["case_id"] = case_id
            return json.dumps(result, ensure_ascii=False)

        return handler
