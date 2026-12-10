import os
import base64
from openai import AsyncOpenAI

SYSTEM_PROMPT = """判断图片内容是否与描述相符
# 输出时你必须严格遵守以下格式:
{assert}: {reason}

其中
assert: 图片是否符合描述, PASS表示符合, FAIL表示不符合
reason: 符合或者不符合的原因

# 注意:
1. 请一定严格遵守输出格式."""


class VisionJudge:
    def __init__(self):
        self.model = os.environ["SELENIUM_BOT_VISION_MODEL"]
        self.client = AsyncOpenAI(
            api_key=os.environ["SELENIUM_BOT_VISION_API_KEY"],
            base_url=os.environ["SELENIUM_BOT_VISION_BASE_URL"],
        )

    async def response_with_image(self, image_path: str, text: str):
        with open(image_path, "rb") as f:
            b64 = base64.b64encode(f.read()).decode("utf-8")

        response = await self.client.chat.completions.create(
            model=self.model,
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {
                    "role": "user",
                    "content": [
                        {"type": "text", "text": text},
                        {
                            "type": "image_url",
                            "image_url": {"url": f"data:image/jpeg;base64,{b64}"},
                        },
                    ],
                },
            ],
        )
        return response.choices[0].message.content
