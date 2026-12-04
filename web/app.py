"""FastAPI REST adapter for the existing TestAgent CLI workflow."""

import asyncio
import json
import logging
import uuid
from pathlib import Path
from tempfile import NamedTemporaryFile
from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware

from agent import TestAgent
from tool_manager.manager import ToolManager
from utils.yaml_loader import load_yaml, cases_format_detection

logger = logging.getLogger(__name__)

RUN_LOCK = asyncio.Lock()
MAX_UPLOAD_BYTES = 2 * 1024 * 1024

app = FastAPI(title="TestAgent API", version="1.0.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_methods=["GET", "POST"],
    allow_headers=["*"],
)


def _exception_message(exc: BaseException) -> str:
    """Expose the underlying error from AnyIO/asyncio task groups."""
    if isinstance(exc, BaseExceptionGroup):
        causes = [_exception_message(item) for item in exc.exceptions]
        return "; ".join(causes)
    return str(exc) or type(exc).__name__


@app.get("/api/v1/status")
async def get_status():
    return {"initialized": True}


@app.post("/api/v1/initialization")
async def initialize():
    try:
        from utils.args_loader import _init

        _init()
        return {"initialized": True, "message": "初始化完成"}
    except Exception as exc:
        logger.exception("System initialization failed")
        raise HTTPException(status_code=500, detail=_exception_message(exc)) from exc


@app.post("/api/v1/case-runs")
async def run_cases(file: UploadFile = File(...)):
    suffix = Path(file.filename or "").suffix.lower()
    if suffix not in {".yaml", ".yml"}:
        raise HTTPException(status_code=415, detail="仅支持 .yaml 或 .yml 文件")

    content = await file.read(MAX_UPLOAD_BYTES + 1)
    if len(content) > MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=413, detail="YAML 文件不能超过 2 MB")

    path = None
    run_id = uuid.uuid4().hex
    try:
        with NamedTemporaryFile(mode="wb", suffix=suffix, delete=False) as tmp:
            tmp.write(content)
            path = Path(tmp.name)
        try:
            cases = load_yaml(path)
            cases_format_detection(cases)
        except Exception as exc:
            logger.exception("YAML cases format is incorrect")
            raise HTTPException(
                status_code=422, detail=f"YAML cases format is incorrect: {_exception_message(exc)}"
            ) from exc

        try:
            async with RUN_LOCK:
                agent = TestAgent()
                manager = ToolManager()
                async with manager.lifespan():
                    results = await agent.run(cases, manager, run_id=run_id)
            parsed = [json.loads(result) if isinstance(result, str) else result for result in results]
            return {"run_id": run_id, "count": len(parsed), "results": parsed}
        except Exception as exc:
            logger.exception("Case run %s failed", run_id)
            raise HTTPException(
                status_code=500,
                detail=f"Case execution failed: {_exception_message(exc)}",
                headers={"X-Run-ID": run_id},
            ) from exc
    finally:
        if path is not None:
            path.unlink(missing_ok=True)
