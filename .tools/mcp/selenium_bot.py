import json
import os
import time
from typing import Literal

import asyncio
from pathlib import Path
from typing import Annotated
from contextlib import asynccontextmanager
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.support.ui import Select
from selenium.webdriver.chrome.service import Service
from mcp.server.mcpserver import MCPServer, Context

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
    driver = await asyncio.to_thread(_create_driver, )

    try:
        yield {"driver": driver}
    finally:
        await asyncio.to_thread(driver.quit)


mcp = MCPServer("SeleniumBot", lifespan=selenium_lifespan)


def _driver(ctx: Context) -> webdriver.chrome.webdriver.WebDriver:
    return ctx.request_context.lifespan_context["driver"]


def _el(driver: webdriver.chrome.webdriver.WebDriver, ref):
    els = driver.find_elements(By.CSS_SELECTOR, f'[data-agent-ref="{ref}"]')
    if not els:
        raise ValueError(f"ref {ref} 不存在或已过期，请重新调用 get_page_snapshot")
    return els[0]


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
def take_screenshot(ctx: Context, name: str = "shot") -> str:
    """Save a screenshot of the current page for evidentiary purposes."""
    driver = _driver(ctx)

    _screenshot_dir = Path("~/.test_agent/screenshots").expanduser()
    os.makedirs(_screenshot_dir, exist_ok=True)
    path = os.path.join(_screenshot_dir, f"{name}_{int(time.time())}.png")

    driver.save_screenshot(path)

    return json.dumps({"result": f"The screenshot has been saved: {path}"}, ensure_ascii=False)


@mcp.tool()
def navigate(
    ctx: Context,
    url: str,
) -> str:
    """Open the specified URL within the allowed domains."""
    driver = _driver(ctx)

    driver.get(url)
    return json.dumps({"result": f"The page has been opened: {driver.current_url}"}, ensure_ascii=False)


@mcp.tool()
def click(
    ctx: Context,
    ref: Annotated[str, "One of the elements in the list of elements obtained via get_page_snapshot"],
) -> str:
    """Click the element corresponding to the ref"""
    driver = _driver(ctx)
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

    return json.dumps({"result": "Click successful. " + (f"URL changed from {before} to {after}" if before != after else ", URL unchanged")})


@mcp.tool()
def type_text(
        ctx: Context,
        ref: Annotated[str, "One of the elements in the list of elements obtained via get_page_snapshot"],
        text: str,
        press_enter: bool = False
    ) -> str:
    """Enter text into the input field corresponding to the `ref`; pressing Enter is optional."""
    try:
        el = _el(_driver(ctx), ref)
    except ValueError:
        return json.dumps(
            {"error": f"The ref({ref}) does not exist or has expired; please call get_page_snapshot again."},
            ensure_ascii=False,
        )
    
    el.clear()
    el.send_keys(text)
    if press_enter:
        el.send_keys(Keys.ENTER)
    return json.dumps({"result": "Input complete"}, ensure_ascii=False)


@mcp.tool()
def select_option(
        ctx: Context,
        ref: Annotated[str, "One of the elements in the list of elements obtained via get_page_snapshot"],
        text: str
    ) -> str:
    """Select from the drop-down box based on the visible text."""
    try:
        el = _el(_driver(ctx), ref)
    except ValueError:
        return json.dumps(
            {"error": f"The ref({ref}) does not exist or has expired; please call get_page_snapshot again."},
            ensure_ascii=False,
        )
    Select(el).select_by_visible_text(text)
    return json.dumps({"result": f"Selected: {text}"}, ensure_ascii=False)


@mcp.tool()
def scroll(ctx: Context, direction: Literal["up", "down"] = "down") -> str:
    """Scroll the page"""
    dy = 600 if direction == "down" else -600
    _driver(ctx).execute_script("window.scrollBy(0, arguments[0]);", dy)
    return json.dumps({"result": f"Scrolled {direction}"}, ensure_ascii=False)


@mcp.tool()
def wait_for_text(ctx: Context, text: str, timeout: int = 20) -> str:
    """Wait for a specific text to appear on the page."""
    timeout = min(int(timeout), 30)

    end = time.time() + timeout
    while time.time() < end:
        if text in _body_text(_driver(ctx)):
            return json.dumps({"result": f"Text appeared: {text}"}, ensure_ascii=False)
        time.sleep(0.5)
    return json.dumps({"error": f"TIMEOUT: No text appeared within {timeout} seconds"}, ensure_ascii=False)


# TODO: 断言的工具和规则后续需要调整
@mcp.tool()
def assert_text_visible(ctx: Context, text: str) -> str:
    """Assert that a specific text is visible on the page."""
    ok = text in _body_text(_driver(ctx))
    return json.dumps({"status": "passed" if ok else "failed"}, ensure_ascii=False)


@mcp.tool()
def assert_url_contains(ctx: Context, text: str) -> str:
    """Assert that the current URL contains a specific text."""
    ok = text in _driver(ctx).current_url
    return json.dumps({"status": "passed" if ok else "failed"}, ensure_ascii=False)


@mcp.tool()
def assert_element_text(
        ctx: Context,
        ref: Annotated[str, "One of the elements in the list of elements obtained via get_page_snapshot"],
        expected: str
    ) -> str:
    """Assert that the text of the ref element contains the expected value."""
    try:
        actual = _el(_driver(ctx), ref).text
    except ValueError:
        return json.dumps(
            {"error": f"The ref({ref}) does not exist or has expired; please call get_page_snapshot again."},
            ensure_ascii=False,
        )

    ok = expected in actual
    return json.dumps({"status": "passed" if ok else "failed"}, ensure_ascii=False)


if __name__ == "__main__":
    mcp.run(transport="stdio")
