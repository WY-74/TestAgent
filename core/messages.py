import json
from pathlib import Path
from typing import Any, List, Dict
from openai.types.chat import ChatCompletionMessage


class Messages:
    def __init__(self):
        self.messages: List[Dict[str, Any]] = []
        self._prompts_dir = Path(__file__).resolve().parent / "prompts"

    def reset_messages(self):
        self.messages = self.messages[:1]

    def add_message(self, role: str, content: Any):
        if not isinstance(content, str):
            content = json.dumps(content)  # The chat.completions must be a Dict(str, str) as messages

        message = {"role": role, "content": content}
        self.messages.append(message)

    def add_assistant_message(self, msg: ChatCompletionMessage):
        self.messages.append(msg.model_dump())

    def add_tool_result_message(self, tool_call_id: str, name: str, content: str):
        self.messages.append(
            {
                "role": "tool",
                "tool_call_id": tool_call_id,
                "name": name,
                "content": content,
            }
        )
