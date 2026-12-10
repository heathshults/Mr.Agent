"""HTTP API: chat (single response and server-sent-event stream) for the web UI."""

import json
import logging
import re
import uuid
from collections.abc import Iterator
from contextlib import asynccontextmanager
from typing import Any

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response, StreamingResponse
from langchain_core.messages import HumanMessage
from pydantic import BaseModel, Field

from app.config import Settings, load_settings
from app.graph import build_graph
from app.llm import MissingApiKeyError, build_llm_factory
from app.packager import package_files, slugify
from app.persistence import create_persistence
from app.sandbox import DockerSandbox, docker_available
from app.web_packager import WebFramework, package_web_project

logger = logging.getLogger("uvicorn.error.mr_agent")

ID_PATTERN = r"^[A-Za-z0-9_.:-]{1,100}$"

# Hard-coded for now; expose as a UI option later.
PACKAGE_WITH_SCAFFOLD = True


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=8000)
    thread_id: str | None = Field(default=None, pattern=ID_PATTERN)
    user_id: str = Field(default="anonymous", pattern=ID_PATTERN)
    project_id: str = Field(default="default", pattern=ID_PATTERN)
    verify: bool = False


class WebPackageRequest(BaseModel):
    reply: str = Field(min_length=1, max_length=2_000_000)
    framework: WebFramework


def _sse(event: str, data: dict[str, Any]) -> str:
    return f"event: {event}\ndata: {json.dumps(data)}\n\n"


def describe_step(node: str, update: dict[str, Any] | None) -> dict[str, Any]:
    """Compact, UI-friendly summary of one graph node's output."""
    update = update or {}
    step: dict[str, Any] = {"node": node}
    if node == "supervisor":
        step["detail"] = f"Routed to {update.get('route')}: {update.get('route_reason', '')}"
    elif node == "analytics_engine":
        step["detail"] = f"{len(update.get('extracted_insights', []))} insight(s) extracted"
    elif node == "full_stack_coder":
        step["detail"] = f"Wrote {len(update.get('files', {}))} file(s)"
    elif node == "code_runner":
        outcome = "passed" if update.get("build_passed") else "failed"
        step["detail"] = f"Sandbox run {update.get('fix_attempts')} {outcome}"
        step["passed"] = bool(update.get("build_passed"))
    elif node == "wireframe_designer":
        step["detail"] = "Wireframe generated"
    return step


def snapshot(graph: Any, config: dict[str, Any]) -> dict[str, Any]:
    values = graph.get_state(config).values
    messages = values.get("messages", [])
    reply = next((m.content for m in reversed(messages) if m.type == "ai"), "")
    route = values.get("route", "")
    verified = route == "code" and bool(values.get("verify"))
    return {
        "thread_id": config["configurable"]["thread_id"],
        "reply": reply,
        "route": route,
        "route_reason": values.get("route_reason", ""),
        "insights": values.get("extracted_insights", []),
        "wireframe": values.get("wireframe_spec"),
        "files": values.get("files", {}) if verified else {},
        "build": (
            {
                "passed": bool(values.get("build_passed")),
                "output": values.get("build_output", ""),
                "attempts": values.get("fix_attempts", 0),
                "command": values.get("run_command", ""),
            }
            if verified
            else None
        ),
    }


def _graph_input(request: ChatRequest) -> dict[str, Any]:
    return {
        "messages": [HumanMessage(content=request.message)],
        "user_id": request.user_id,
        "project_id": request.project_id,
        "verify": request.verify,
    }


def create_app(graph: Any | None = None, settings: Settings | None = None) -> FastAPI:
    settings = settings or load_settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        persistence = None
        if graph is None:
            persistence = create_persistence(settings.database_url)
            app.state.graph = build_graph(
                llm_factory=build_llm_factory(settings),
                sandbox=DockerSandbox(settings.sandbox_image, settings.sandbox_timeout_seconds),
                memory=persistence.memory,
                checkpointer=persistence.checkpointer,
                max_fix_attempts=settings.max_fix_attempts,
            )
            app.state.backend = persistence.backend
        else:
            app.state.graph = graph
            app.state.backend = "injected"
        logger.info(
            "Application started: model=%s demo=%s memory=%s",
            settings.model,
            settings.demo_mode,
            app.state.backend,
        )
        yield
        if persistence is not None:
            persistence.close()

    app = FastAPI(title="Mr.Agent", version="0.2.0", lifespan=lifespan)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=list(settings.cors_origins),
        allow_methods=["GET", "POST"],
        allow_headers=["Content-Type"],
    )

    @app.get("/api/health")
    def health() -> dict[str, Any]:
        return {
            "status": "ok",
            "llm_configured": settings.llm_configured,
            "demo_mode": settings.demo_mode,
            "model": settings.model,
            "llm_local": settings.llm_local,
            "memory_backend": getattr(app.state, "backend", "unknown"),
            "docker_available": docker_available(),
        }

    @app.post("/api/chat")
    def chat(request: ChatRequest) -> dict[str, Any]:
        thread_id = request.thread_id or uuid.uuid4().hex
        config = {"configurable": {"thread_id": thread_id}}
        run_id = uuid.uuid4().hex
        logger.info("Agent run started: run=%s streaming=false verify=%s", run_id, request.verify)
        try:
            app.state.graph.invoke(_graph_input(request), config)
        except MissingApiKeyError as exc:
            logger.warning("Agent run failed: run=%s reason=missing_api_key", run_id)
            raise HTTPException(status_code=503, detail=str(exc)) from exc
        except Exception as exc:
            logger.exception("Agent run failed: run=%s", run_id)
            raise HTTPException(status_code=502, detail="The agent run failed.") from exc
        result = snapshot(app.state.graph, config)
        logger.info("Agent run completed: run=%s route=%s", run_id, result["route"])
        return result

    @app.post("/api/chat/stream")
    def chat_stream(request: ChatRequest) -> StreamingResponse:
        thread_id = request.thread_id or uuid.uuid4().hex
        config = {"configurable": {"thread_id": thread_id}}
        run_id = uuid.uuid4().hex

        def events() -> Iterator[str]:
            logger.info("Agent run started: run=%s streaming=true verify=%s", run_id, request.verify)
            yield _sse("start", {"thread_id": thread_id})
            try:
                for chunk in app.state.graph.stream(
                    _graph_input(request), config, stream_mode="updates"
                ):
                    for node, update in chunk.items():
                        logger.info("Agent step completed: run=%s node=%s", run_id, node)
                        yield _sse("step", describe_step(node, update))
                result = snapshot(app.state.graph, config)
                logger.info("Agent run completed: run=%s route=%s", run_id, result["route"])
                yield _sse("final", result)
            except MissingApiKeyError as exc:
                logger.warning("Agent run failed: run=%s reason=missing_api_key", run_id)
                yield _sse("error", {"code": "missing_api_key", "message": str(exc)})
            except Exception:
                logger.exception("Agent run failed: run=%s", run_id)
                yield _sse("error", {"code": "agent_failed", "message": "The agent run failed."})

        return StreamingResponse(
            events(),
            media_type="text/event-stream",
            headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
        )

    @app.get("/api/threads/{thread_id}")
    def get_thread(thread_id: str) -> dict[str, Any]:
        if not re.match(ID_PATTERN, thread_id):
            raise HTTPException(status_code=422, detail="Invalid thread id.")
        values = app.state.graph.get_state({"configurable": {"thread_id": thread_id}}).values
        messages = [
            {"role": "user" if m.type == "human" else "assistant", "content": m.content}
            for m in values.get("messages", [])
            if m.type in ("human", "ai")
        ]
        return {"thread_id": thread_id, "messages": messages}

    @app.get("/api/threads/{thread_id}/package")
    def package_thread(thread_id: str) -> Response:
        if not re.match(ID_PATTERN, thread_id):
            raise HTTPException(status_code=422, detail="Invalid thread id.")
        values = app.state.graph.get_state({"configurable": {"thread_id": thread_id}}).values
        files = values.get("files") or {}
        if values.get("route") != "code" or not values.get("verify") or not files:
            raise HTTPException(status_code=404, detail="No generated code to package.")
        name = slugify(values.get("code_summary", "")[:40] or "project")
        try:
            data = package_files(
                files,
                name,
                scaffold=PACKAGE_WITH_SCAFFOLD,
                summary=values.get("code_summary", ""),
                command=values.get("run_command", ""),
            )
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        return Response(
            data,
            media_type="application/zip",
            headers={"Content-Disposition": f'attachment; filename="{name}.zip"'},
        )

    @app.post("/api/package/web")
    def package_web(request: WebPackageRequest) -> Response:
        try:
            data = package_web_project(request.reply, request.framework)
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        return Response(
            data,
            media_type="application/zip",
            headers={"Content-Disposition": 'attachment; filename="generated-project.zip"'},
        )

    return app


app = create_app()
