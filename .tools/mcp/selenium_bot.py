import os
import sys
import time
import json
import base64
import asyncio
from pathlib import Path
from typing import Literal, Annotated
from contextlib import asynccontextmanager
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.support.ui import Select
from selenium.webdriver.chrome.service import Service
from mcp.server.mcpserver import MCPServer, Context
from openai import AsyncOpenAI

SNAPSHOT_JS = """
document.querySelectorAll('[data-agent-ref]').forEach(e => e.removeAttribute('data-agent-ref'));
const sel = 'a,button,input,select,textarea,[role=button],[role=link],[role=menuitem],[onclick]';
const out = []; let i = 0;
for (const el of document.querySelectorAll(sel)) {
  const r = el.getBoundingClientRect();
  const st = getComputedStyle(el);
  if (r.width === 0 || r.height === 0 || st.visibility === 'hidden' || st.display === 'none') continue;
  i++;
  const ref = 'e' + i;
  el.setAttribute('data-agent-ref', ref);
  out.push({
    ref, tag: el.tagName.toLowerCase(), type: el.type || '',
    text: (el.innerText || el.value || '').trim().slice(0, 60),
    placeholder: el.placeholder || '', name: el.name || '',
    aria: el.getAttribute('aria-label') || '', disabled: !!el.disabled
  });
  if (i >= 100) break;
}
return out;
"""

SYSTEM_PROMPT = """判断图片内容是否与描述相符
# 输出时你必须严格遵守以下格式:
{assert}: {reason}

其中
assert: 图片是否符合描述, PASS表示符合, FAIL表示不符合
reason: 符合或者不符合的原因

例如:
PASS: 图片中明确存在弹窗, 并显示 "成功".
FAIL: 图片中未出现预期的弹窗.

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


def _create_driver():
    opts = webdriver.ChromeOptions()
    opts.add_experimental_option("excludeSwitches", ["enable-automation"])
    opts.add_argument("--disable-blink-features=AutomationControlled")

    headless = os.environ.get("SELENIUM_BOT_HEADLESS", "0").strip() == "1"
    if headless:
        opts.add_argument("--headless=new")

    driver_path = os.environ.get("SELENIUM_BOT_DRIVER_PATH") or None
    service = Service() if (driver_path is None) else Service(driver_path)

    driver = webdriver.Chrome(options=opts, service=service)

    return driver


@asynccontextmanager
async def selenium_lifespan(_server: MCPServer):
    run_id = os.environ["RUN_ID"]
    driver = await asyncio.to_thread(
        _create_driver,
    )

    screenshot_dir = Path(f"~/.test_agent/screenshots/{run_id}").expanduser()
    os.makedirs(screenshot_dir, exist_ok=True)

    vision_judge = VisionJudge()

    try:
        yield {"driver": driver, "screenshot_dir": screenshot_dir, "run_id": run_id, "vision_judge": vision_judge}
    finally:
        await asyncio.to_thread(driver.quit)


mcp = MCPServer("SeleniumBot", lifespan=selenium_lifespan)


def _driver(ctx: Context) -> webdriver.chrome.webdriver.WebDriver:
    return ctx.request_context.lifespan_context["driver"]


def _screenshot_dir(ctx: Context) -> Path:
    return ctx.request_context.lifespan_context["screenshot_dir"]


def _vision_judge(ctx: Context) -> VisionJudge:
    return ctx.request_context.lifespan_context["vision_judge"]


def _el(driver: webdriver.chrome.webdriver.WebDriver, ref):
    els = driver.find_elements(By.CSS_SELECTOR, f'[data-agent-ref="{ref}"]')
    if not els:
        raise ValueError(f"ref {ref} 不存在或已过期，请重新调用 get_page_snapshot")
    return els[0]


def _get_screenshot(driver: webdriver.chrome.webdriver.WebDriver, root: Path, case_id: str) -> str:
    name = f"{sys._getframe(1).f_code.co_name}_{int(time.time())}.jpg"
    screenshot = root / case_id / name
    os.makedirs(screenshot.parent, exist_ok=True)

    driver.save_screenshot(str(screenshot))
    return str(screenshot)


def _body_text(driver: webdriver.chrome.webdriver.WebDriver):
    return driver.find_element(By.TAG_NAME, "body").text


@mcp.tool()
def get_page_snapshot(ctx: Context) -> str:
    """Retrieve the current page URL, title, list of interactive elements (with `ref` attributes), and visible text.
    Call this whenever you need to verify the page state following an action."""
    driver = _driver(ctx)
    elements = driver.execute_script(SNAPSHOT_JS)
    return json.dumps(
        {
            "url": driver.current_url,
            "title": driver.title,
            "elements": elements,
            "visible_text": _body_text(driver)[:1500],
        },
        ensure_ascii=False,
    )


@mcp.tool()
def take_screenshot(ctx: Context, case_id: Annotated[str, "The CaseId associated with the current process"]) -> str:
    """Save a screenshot of the current page for evidentiary purposes."""
    driver = _driver(ctx)
    screenshot_dir = _screenshot_dir(ctx)

    screenshot_path = _get_screenshot(driver, screenshot_dir, case_id)

    return json.dumps(
        {"result": f"Evidence collection completed", "screenshot_path": f"{screenshot_path}"}, ensure_ascii=False
    )


@mcp.tool()
def navigate(
    ctx: Context,
    url: str,
    case_id: Annotated[str, "The CaseId associated with the current process"],
) -> str:
    """Open the specified URL."""
    driver = _driver(ctx)
    screenshot_dir = _screenshot_dir(ctx)

    driver.get(url)

    screenshot_path = _get_screenshot(driver, screenshot_dir, case_id)
    return json.dumps(
        {"result": f"The page has been opened: {driver.current_url}", "screenshot_path": f"{screenshot_path}"},
        ensure_ascii=False,
    )


@mcp.tool()
def refresh(ctx: Context, case_id: Annotated[str, "The CaseId associated with the current process"]) -> str:
    """Refresh the current page."""
    driver = _driver(ctx)
    screenshot_dir = _screenshot_dir(ctx)

    before = driver.current_url
    driver.refresh()
    time.sleep(0.5)
    after = driver.current_url

    screenshot_path = _get_screenshot(driver, screenshot_dir, case_id)
    return json.dumps(
        {
            "result": "Page refreshed. "
            + (f"URL changed from {before} to {after}" if before != after else ", Page refreshed, URL unchanged"),
            "screenshot_path": f"{screenshot_path}",
        }
    )


@mcp.tool()
def click(
    ctx: Context,
    ref: Annotated[str, "One of the elements in the list of elements obtained via get_page_snapshot"],
    case_id: Annotated[str, "The CaseId associated with the current process"],
) -> str:
    """Click the element corresponding to the ref"""
    driver = _driver(ctx)
    screenshot_dir = _screenshot_dir(ctx)

    before = driver.current_url
    try:
        _el(driver, ref).click()
    except ValueError:
        return json.dumps(
            {"error": f"The ref({ref}) does not exist or has expired; please call get_page_snapshot again."},
            ensure_ascii=False,
        )
    time.sleep(0.5)
    after = driver.current_url

    screenshot_path = _get_screenshot(driver, screenshot_dir, case_id)
    return json.dumps(
        {
            "result": "Click successful. "
            + (f"URL changed from {before} to {after}" if before != after else ", Click successful, URL unchanged"),
            "screenshot_path": f"{screenshot_path}",
        }
    )


@mcp.tool()
def type_text(
    ctx: Context,
    ref: Annotated[str, "One of the elements in the list of elements obtained via get_page_snapshot"],
    text: str,
    case_id: Annotated[str, "The CaseId associated with the current process"],
    press_enter: bool = False,
) -> str:
    """Enter text into the input field corresponding to the `ref`; pressing Enter is optional."""
    driver = _driver(ctx)
    screenshot_dir = _screenshot_dir(ctx)

    try:
        el = _el(driver, ref)
    except ValueError:
        return json.dumps(
            {"error": f"The ref({ref}) does not exist or has expired; please call get_page_snapshot again."},
            ensure_ascii=False,
        )
    el.clear()
    el.send_keys(text)
    if press_enter:
        el.send_keys(Keys.ENTER)

    screenshot_path = _get_screenshot(driver, screenshot_dir, case_id)
    return json.dumps({"result": "Input complete", "screenshot_path": f"{screenshot_path}"}, ensure_ascii=False)


@mcp.tool()
def select_option(
    ctx: Context,
    ref: Annotated[str, "One of the elements in the list of elements obtained via get_page_snapshot"],
    text: str,
    case_id: Annotated[str, "The CaseId associated with the current process"],
) -> str:
    """Select from the drop-down box based on the visible text."""
    driver = _driver(ctx)
    screenshot_dir = _screenshot_dir(ctx)

    try:
        el = _el(driver, ref)
    except ValueError:
        return json.dumps(
            {"error": f"The ref({ref}) does not exist or has expired; please call get_page_snapshot again."},
            ensure_ascii=False,
        )
    Select(el).select_by_visible_text(text)

    screenshot_path = _get_screenshot(driver, screenshot_dir, case_id)
    return json.dumps({"result": f"Selected: {text}", "screenshot_path": f"{screenshot_path}"}, ensure_ascii=False)


@mcp.tool()
def scroll(
    ctx: Context,
    case_id: Annotated[str, "The CaseId associated with the current process"],
    direction: Literal["up", "down"] = "down",
) -> str:
    """Scroll the page"""
    driver = _driver(ctx)
    screenshot_dir = _screenshot_dir(ctx)

    dy = 600 if direction == "down" else -600
    driver.execute_script("window.scrollBy(0, arguments[0]);", dy)

    screenshot_path = _get_screenshot(driver, screenshot_dir, case_id)
    return json.dumps({"result": f"Scrolled {direction}", "screenshot_path": f"{screenshot_path}"}, ensure_ascii=False)


@mcp.tool()
def wait_for_text(
    ctx: Context,
    case_id: Annotated[str, "The CaseId associated with the current process"],
    text: str,
    timeout: int = 20,
) -> str:
    """Wait for a specific text to appear on the page."""
    driver = _driver(ctx)
    screenshot_dir = _screenshot_dir(ctx)

    timeout = min(int(timeout), 30)
    end = time.time() + timeout
    while time.time() < end:
        if text in _body_text(driver):
            screenshot_path = _get_screenshot(driver, screenshot_dir, case_id)
            return json.dumps(
                {"result": f"Text appeared: {text}", "screenshot_path": f"{screenshot_path}"}, ensure_ascii=False
            )
        time.sleep(0.5)

    return json.dumps({"error": f"TIMEOUT: No text appeared within {timeout} seconds"}, ensure_ascii=False)


"""
断言角度
1. 存在性断言: 存在/不存在、数量
2. 内容断言: 文本、值
3. 状态断言: 可用/禁用
4. 结构断言: 位置、布局
5. 页面/导航断言(暂时不考虑): URL、标题、刷新、路由、权限
6. 业务/视觉断言(暂时不考虑)：数据一致性、持久化、接口结果、截图、可访问性
"""


@mcp.tool()
async def assert_element_visible(
    ctx: Context,
    final_step_screenshot_path: Annotated[
        str, "Path to the screenshot taken upon completion of the final step of the case"
    ],
    expected: Annotated[str, "The expected of the case"],
) -> str:
    """Assert whether a specified element exists on the page"""
    vision_judge = _vision_judge(ctx)
    result = await vision_judge.response_with_image(final_step_screenshot_path, expected)
    assert_result, reason = result.split(":", 1)

    return json.dumps({"result": assert_result, "reason": reason}, ensure_ascii=False)


# @mcp.tool()
# def assert_text_visible(ctx: Context, text: str) -> str:
#     """Assert that a specific text is visible on the page."""
#     ok = text in _body_text(_driver(ctx))
#     return json.dumps({"status": "passed" if ok else "failed"}, ensure_ascii=False)


# @mcp.tool()
# def assert_url_contains(ctx: Context, text: str) -> str:
#     """Assert that the current URL contains a specific text."""
#     ok = text in _driver(ctx).current_url
#     return json.dumps({"status": "passed" if ok else "failed"}, ensure_ascii=False)


# @mcp.tool()
# def assert_element_text(
#     ctx: Context,
#     ref: Annotated[str, "One of the elements in the list of elements obtained via get_page_snapshot"],
#     expected: str,
# ) -> str:
#     """Assert that the text of the ref element contains the expected value."""
#     try:
#         actual = _el(_driver(ctx), ref).text
#     except ValueError:
#         return json.dumps(
#             {"error": f"The ref({ref}) does not exist or has expired; please call get_page_snapshot again."},
#             ensure_ascii=False,
#         )

#     ok = expected in actual
#     return json.dumps({"status": "passed" if ok else "failed"}, ensure_ascii=False)


if __name__ == "__main__":
    mcp.run(transport="stdio")
