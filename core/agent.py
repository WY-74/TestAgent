import json
from typing import List, Callable
from openai.types.chat import ChatCompletionMessageFunctionToolCall

from .tool_manager.manager import ToolManager
from .model.llm import LLM
from .messages import Messages
from .runtime import RunTime
from .prompts.loader import load_system_prompt, load_user_prompt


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
            self.messages.add_message("system", f"CaseId: {case_id};")
            self.messages.add_message("user", load_user_prompt(case_detail=detail))

            try:
                result = await self.runner.run(
                    self.model,
                    self.messages,
                    tool_manager,
                    result_handler=self._handle_result(case_id),
                    action_handler=self._handle_action(tool_manager),
                )
            except Exception as e:
                result = json.dumps({"status": "FAIL", "case_id": case_id, "reason": str(e)})

            results.append(result)
            self.messages.reset_messages()

        return results

    def _init_messages(self) -> None:
        system_prompt = load_system_prompt()
        self.messages.add_message("system", system_prompt)

    def _handle_action(self, tool_manager: ToolManager) -> Callable:
        async def handler(tc: ChatCompletionMessageFunctionToolCall):
            result = await tool_manager.call_mcp_tool(tc.function.name, json.loads(tc.function.arguments or "{}"))
            return result

        return handler

    def _handle_result(self, case_id: str) -> Callable:
        async def handler(result):
            result = json.loads(result)
            result["case_id"] = case_id
            return json.dumps(result)

        return handler
