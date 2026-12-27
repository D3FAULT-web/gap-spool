import asyncio
import os
from pathlib import Path
from fastapi import FastAPI, Request
from fastapi.templating import Jinja2Templates
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from core import reconcile

app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
app.add_middleware(
    TrustedHostMiddleware, allowed_hosts=["localhost", "127.0.0.1", "testserver"]
)
templates = Jinja2Templates(directory=Path(__file__).parent / "templates")
lock = asyncio.Lock()
state = {"status": "Ready", "rows": 0}


@app.get("/")
async def index(request: Request):
    return templates.TemplateResponse(
        request=request,
        name="index.html",
        context={"configured": bool(os.getenv("EXPORT_FILE"))},
    )


@app.get("/api/status")
async def status():
    return dict(state)


@app.get("/panel")
async def panel(request: Request):
    return templates.TemplateResponse(
        request=request,
        name="panel.html",
        context={"s": dict(state)},
        headers={"Cache-Control": "no-store"},
    )


@app.post("/run/{mode}")
async def run(mode: str, request: Request):
    from fastapi import HTTPException

    if (
        request.headers.get("HX-Request") != "true"
        or request.headers.get("sec-fetch-site", "same-origin") != "same-origin"
    ):
        raise HTTPException(403)
    if mode not in ("simulate", "file") or (
        mode == "file" and not os.getenv("EXPORT_FILE")
    ):
        raise HTTPException(400)
    if lock.locked():
        raise HTTPException(409)
    async with lock:
        state.clear()
        state.update(status="Reading", mode=mode, rows=0)
        try:
            demo = mode == "simulate"
            result = await reconcile(
                [] if demo else [Path(os.environ["EXPORT_FILE"])],
                1 if demo else int(os.environ["FIRST"]),
                1000000 if demo else int(os.environ["LAST"]),
                lambda n: state.update(rows=n),
                demo,
            )
            state.update(result, status="Complete")
        except (ValueError, KeyError):
            state.update(status="Rejected")
        finally:
            if state["status"] == "Reading":
                state.update(status="Interrupted")
    return await panel(request)
