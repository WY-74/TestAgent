import os
from typing import List
from langfuse.openai import AsyncOpenAI
from openai.types.chat import ChatCompletion

from . import MODEL_MAP
from utils.error import ModelInitError


class LLM:
    def __init__(self, model: str = "deepseek-v4-pro"):
        if model not in MODEL_MAP:
            raise ModelInitError(f"Model {model} is not supported. Supported models: {list(MODEL_MAP.keys())}")

        self.model = model
        api_key = os.environ.get(f"{model.split('-', 1)[0].upper()}_API_KEY")
        self.llm = AsyncOpenAI(api_key=api_key, base_url=MODEL_MAP[self.model])

    async def response_context(self, messages: List[dict], tools: List[dict] | None = None):
        kwargs = dict(
            model=self.model,
            messages=messages,
            stream=False,
        )
        if tools:
            kwargs["tools"] = tools
            kwargs["tool_choice"] = "auto"

        response: ChatCompletion = await self.llm.chat.completions.create(**kwargs)
        return response.choices[0].message
