from __future__ import annotations

import asyncio
import contextlib
import random
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

from fastapi import FastAPI, HTTPException, Query, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response
from pydantic import BaseModel, Field

from backend.memory_store import MemoryStore
from backend.orchestrator import GenerationOrchestrator
from backend.persistence import load_state, save_state


DEFAULT_PROMPT = "一个赛博朋克故事：一个流浪的人工智能想学画画，却遭到了企业特遣队的追捕。"

AGENTS: dict[str, str] = {
    "1": "总控 Agent",
    "2": "世界观 Agent",
    "3": "人物 Agent",
    "4": "剧情规划 Agent",
    "5": "写作 Agent",
    "6": "记忆 Agent",
    "7": "审校 Agent",
}

AGENT_ROLES: dict[str, str] = {
    "1": "导演 / 规划 / 节奏",
    "2": "设定 / 势力 / 规则",
    "3": "人物卡 / 性格动机",
    "4": "大纲 / 分卷树结构",
    "5": "基于大纲单章撰写",
    "6": "长中短期上下文管理",
    "7": "人设/逻辑/文风检查",
}


class ConfigPayload(BaseModel):
    prompt: str = Field(min_length=1, max_length=5000)


class AgentConfig(BaseModel):
    id: str
    name: str = Field(min_length=1)
    role: str = Field(min_length=1)
    base_url: str = Field(min_length=1)
    api_key: str = ""
    model: str = Field(min_length=1)
    system_prompt: str = Field(min_length=1)


class AgentConfigPayload(BaseModel):
    agents: list[AgentConfig]


class ProjectCreatePayload(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    prompt: str | None = None


class ProjectSelectPayload(BaseModel):
    project_id: str = Field(min_length=1)


def now_hms() -> str:
    return datetime.now().strftime("%H:%M:%S")


def now_iso() -> str:
    return datetime.now().isoformat(timespec="seconds")


def default_agent_configs() -> dict[str, dict[str, str]]:
    base_url = "https://api.openai.com/v1"
    return {
        "1": {
            "id": "1",
            "name": AGENTS["1"],
            "role": AGENT_ROLES["1"],
            "base_url": base_url,
            "api_key": "",
            "model": "gpt-4.1",
            "system_prompt": "你是总控 Agent。负责任务分解、依赖调度、失败重试与节奏控制。",
        },
        "2": {
            "id": "2",
            "name": AGENTS["2"],
            "role": AGENT_ROLES["2"],
            "base_url": base_url,
            "api_key": "",
            "model": "gpt-4.1-mini",
            "system_prompt": "你是世界观 Agent。负责世界规则与势力建模，并写入长期记忆。",
        },
        "3": {
            "id": "3",
            "name": AGENTS["3"],
            "role": AGENT_ROLES["3"],
            "base_url": base_url,
            "api_key": "",
            "model": "gpt-4.1-mini",
            "system_prompt": "你是人物 Agent。负责人设、动机与关系变化。",
        },
        "4": {
            "id": "4",
            "name": AGENTS["4"],
            "role": AGENT_ROLES["4"],
            "base_url": base_url,
            "api_key": "",
            "model": "gpt-4.1",
            "system_prompt": "你是剧情规划 Agent。负责章节结构、冲突设计与收束。",
        },
        "5": {
            "id": "5",
            "name": AGENTS["5"],
            "role": AGENT_ROLES["5"],
            "base_url": base_url,
            "api_key": "",
            "model": "gpt-4.1",
            "system_prompt": "你是写作 Agent。输出单章正文，确保连贯与可读性。",
        },
        "6": {
            "id": "6",
            "name": AGENTS["6"],
            "role": AGENT_ROLES["6"],
            "base_url": base_url,
            "api_key": "",
            "model": "gpt-4.1-mini",
            "system_prompt": "你是记忆 Agent。维护 long_term / episodic / working_set 三层记忆。",
        },
        "7": {
            "id": "7",
            "name": AGENTS["7"],
            "role": AGENT_ROLES["7"],
            "base_url": base_url,
            "api_key": "",
            "model": "gpt-4.1-mini",
            "system_prompt": "你是审校 Agent。检测逻辑、节奏、人设与文风问题并给建议。",
        },
    }


@dataclass
class ProjectState:
    id: str
    name: str
    prompt: str = DEFAULT_PROMPT
    generated_title: str = "未命名小说"
    generated_chapter_title: str = ""
    generated_content: str = ""
    chapter_history: list[dict[str, str]] = field(default_factory=list)
    memory_store: MemoryStore = field(default_factory=MemoryStore)
    updated_at: str = field(default_factory=now_iso)


@dataclass
class RuntimeState:
    current_session_id: str | None = None
    generation_task: asyncio.Task[None] | None = None
    stop_event: asyncio.Event = field(default_factory=asyncio.Event)
    status_map: dict[str, str] = field(default_factory=lambda: {agent_id: "idle" for agent_id in AGENTS})
    active_connections: set[WebSocket] = field(default_factory=set)
    lock: asyncio.Lock = field(default_factory=asyncio.Lock)
    agent_configs: dict[str, dict[str, str]] = field(default_factory=default_agent_configs)
    projects: dict[str, ProjectState] = field(default_factory=dict)
    current_project_id: str = ""


def _new_project_id() -> str:
    return f"proj-{random.randint(100000, 999999)}"


def create_project(name: str, prompt: str | None = None) -> ProjectState:
    return ProjectState(
        id=_new_project_id(),
        name=name,
        prompt=(prompt.strip() if isinstance(prompt, str) and prompt.strip() else DEFAULT_PROMPT),
    )


def current_project() -> ProjectState:
    project = state.projects.get(state.current_project_id)
    if project is None:
        raise HTTPException(status_code=500, detail="Current project not found")
    return project


def project_summary(project: ProjectState) -> dict[str, Any]:
    return {
        "id": project.id,
        "name": project.name,
        "chapter_count": len(project.chapter_history),
        "updated_at": project.updated_at,
    }


def project_snapshot(project: ProjectState) -> dict[str, Any]:
    return {
        "id": project.id,
        "name": project.name,
        "prompt": project.prompt,
        "chapter_title": project.generated_chapter_title,
        "content": project.generated_content,
        "chapter_count": len(project.chapter_history),
        "updated_at": project.updated_at,
    }


def serialized_agent_configs() -> list[dict[str, str]]:
    return [state.agent_configs[agent_id] for agent_id in sorted(state.agent_configs.keys())]


def persist_runtime_state() -> None:
    save_state(
        {
            "agent_configs": state.agent_configs,
            "current_project_id": state.current_project_id,
            "projects": [
                {
                    "id": p.id,
                    "name": p.name,
                    "prompt": p.prompt,
                    "generated_title": p.generated_title,
                    "generated_chapter_title": p.generated_chapter_title,
                    "generated_content": p.generated_content,
                    "chapter_history": p.chapter_history,
                    "memory_long_term": p.memory_store.long_term,
                    "updated_at": p.updated_at,
                }
                for p in state.projects.values()
            ],
        }
    )


def load_runtime_state() -> None:
    loaded = load_state()
    defaults = default_agent_configs()

    persisted_configs = loaded.get("agent_configs") if isinstance(loaded, dict) else None
    if isinstance(persisted_configs, dict):
        for agent_id in AGENTS:
            cfg = persisted_configs.get(agent_id)
            if isinstance(cfg, dict):
                merged = dict(defaults[agent_id])
                merged.update(
                    {
                        "base_url": str(cfg.get("base_url", merged["base_url"])),
                        "api_key": str(cfg.get("api_key", merged["api_key"])),
                        "model": str(cfg.get("model", merged["model"])),
                        "system_prompt": str(cfg.get("system_prompt", merged["system_prompt"])),
                        "name": str(cfg.get("name", merged["name"])),
                        "role": str(cfg.get("role", merged["role"])),
                        "id": agent_id,
                    }
                )
                defaults[agent_id] = merged
    state.agent_configs = defaults

    projects_data = loaded.get("projects") if isinstance(loaded, dict) else None
    if isinstance(projects_data, list) and projects_data:
        for item in projects_data:
            if not isinstance(item, dict):
                continue
            pid = str(item.get("id", "")).strip() or _new_project_id()
            name = str(item.get("name", "")).strip() or "未命名项目"
            prompt = str(item.get("prompt", DEFAULT_PROMPT)).strip() or DEFAULT_PROMPT
            proj = ProjectState(id=pid, name=name, prompt=prompt)
            proj.generated_title = str(item.get("generated_title", proj.generated_title))
            proj.generated_chapter_title = str(item.get("generated_chapter_title", ""))
            proj.generated_content = str(item.get("generated_content", ""))
            proj.updated_at = str(item.get("updated_at", now_iso()))

            history = item.get("chapter_history")
            if isinstance(history, list):
                safe_history: list[dict[str, str]] = []
                for chapter in history:
                    if not isinstance(chapter, dict):
                        continue
                    title = str(chapter.get("title", "")).strip()
                    content = str(chapter.get("content", "")).strip()
                    summary = str(chapter.get("summary", "")).strip()
                    if title and content:
                        safe_history.append({"title": title, "content": content, "summary": summary})
                proj.chapter_history = safe_history

            memory_long_term = item.get("memory_long_term")
            if isinstance(memory_long_term, dict):
                proj.memory_store.long_term = memory_long_term

            state.projects[proj.id] = proj

    # Migration from old single-project schema.
    if not state.projects and isinstance(loaded, dict):
        legacy_prompt = str(loaded.get("prompt", DEFAULT_PROMPT)).strip() or DEFAULT_PROMPT
        legacy_history = loaded.get("chapter_history")
        legacy_memory = loaded.get("memory_long_term")
        migrated = create_project("默认项目", legacy_prompt)
        if isinstance(legacy_history, list):
            for chapter in legacy_history:
                if not isinstance(chapter, dict):
                    continue
                title = str(chapter.get("title", "")).strip()
                content = str(chapter.get("content", "")).strip()
                summary = str(chapter.get("summary", "")).strip()
                if title and content:
                    migrated.chapter_history.append({"title": title, "content": content, "summary": summary})
            if migrated.chapter_history:
                last = migrated.chapter_history[-1]
                migrated.generated_chapter_title = last["title"]
                migrated.generated_content = last["content"]
        if isinstance(legacy_memory, dict):
            migrated.memory_store.long_term = legacy_memory
        state.projects[migrated.id] = migrated

    if not state.projects:
        initial = create_project("默认项目", DEFAULT_PROMPT)
        state.projects[initial.id] = initial

    current_id = loaded.get("current_project_id") if isinstance(loaded, dict) else None
    if isinstance(current_id, str) and current_id in state.projects:
        state.current_project_id = current_id
    else:
        state.current_project_id = next(iter(state.projects.keys()))


state = RuntimeState()
load_runtime_state()
app = FastAPI(title="Novel AI Generator Backend", version="0.5.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


async def broadcast(event_type: str, data: dict[str, Any]) -> None:
    payload = {"type": event_type, "data": data}
    async with state.lock:
        connections = list(state.active_connections)

    stale: list[WebSocket] = []
    for ws in connections:
        try:
            await ws.send_json(payload)
        except Exception:
            stale.append(ws)

    if stale:
        async with state.lock:
            for ws in stale:
                state.active_connections.discard(ws)


async def emit_log(agent_id: int, message: str, level: str = "info") -> None:
    await broadcast(
        "agent_log",
        {
            "timestamp": now_hms(),
            "agent_id": agent_id,
            "agent_name": AGENTS[str(agent_id)],
            "message": message,
            "level": level,
        },
    )


async def run_generation(session_id: str, prompt_snapshot: str, rewrite_mode: bool) -> None:
    project = current_project()
    project.generated_title = "未命名小说"
    project.generated_content = ""
    project.generated_chapter_title = ""
    state.status_map = {agent_id: "idle" for agent_id in AGENTS}

    target_chapter = len(project.chapter_history) if rewrite_mode and project.chapter_history else len(project.chapter_history) + 1
    previous_summary = ""
    if target_chapter > 1 and len(project.chapter_history) >= target_chapter - 1:
        previous_summary = project.chapter_history[target_chapter - 2].get("summary", "")

    async def on_status(status_map: dict[str, str]) -> None:
        state.status_map = dict(status_map)
        await broadcast("agent_status", dict(state.status_map))

    async def on_log(agent_id: int, message: str, level: str) -> None:
        await emit_log(agent_id, message, level)

    async def on_content_chunk(chunk: str) -> None:
        project.generated_content += chunk
        await broadcast(
            "content_stream",
            {
                "chapter_title": project.generated_chapter_title,
                "chunk": chunk,
            },
        )

    async def on_structured(payload: dict[str, Any]) -> None:
        await broadcast("structured_data", payload)

    orchestrator = GenerationOrchestrator(
        prompt=prompt_snapshot,
        agent_configs=state.agent_configs,
        memory=project.memory_store,
        stop_event=state.stop_event,
        on_status=on_status,
        on_log=on_log,
        on_content_chunk=on_content_chunk,
        on_structured=on_structured,
        chapter_number=target_chapter,
        previous_chapter_summary=previous_summary,
        rewrite_mode=rewrite_mode,
    )

    try:
        result = await orchestrator.run()
        project.generated_chapter_title = result.chapter_title
        chapter_record = {
            "title": result.chapter_title,
            "content": result.content,
            "summary": result.summary,
        }
        if rewrite_mode and project.chapter_history:
            project.chapter_history[-1] = chapter_record
        else:
            project.chapter_history.append(chapter_record)
        project.updated_at = now_iso()
        persist_runtime_state()
    except asyncio.CancelledError:
        for agent_id, status in list(state.status_map.items()):
            if status == "thinking":
                state.status_map[agent_id] = "idle"
        await broadcast("agent_status", dict(state.status_map))
        await emit_log(1, "用户已停止生成。", "warning")
        raise
    except Exception as exc:
        for agent_id, status in list(state.status_map.items()):
            if status == "thinking":
                state.status_map[agent_id] = "error"
        if all(s != "error" for s in state.status_map.values()):
            state.status_map["1"] = "error"
        await broadcast("agent_status", dict(state.status_map))
        await emit_log(1, f"生成失败：{exc}", "error")
    finally:
        state.stop_event.set()
        state.generation_task = None


@app.get("/api/projects")
async def get_projects() -> dict[str, Any]:
    projects = sorted(state.projects.values(), key=lambda p: p.updated_at, reverse=True)
    return {
        "current_project_id": state.current_project_id,
        "projects": [project_summary(p) for p in projects],
    }


@app.get("/api/projects/current")
async def get_current_project() -> dict[str, Any]:
    return project_snapshot(current_project())


@app.post("/api/projects")
async def create_new_project(payload: ProjectCreatePayload) -> dict[str, Any]:
    if state.generation_task is not None and not state.generation_task.done():
        raise HTTPException(status_code=409, detail="生成进行中，暂不可新建项目。")

    project = create_project(payload.name, payload.prompt)
    state.projects[project.id] = project
    state.current_project_id = project.id
    persist_runtime_state()
    return project_snapshot(project)


@app.post("/api/projects/select")
async def select_project(payload: ProjectSelectPayload) -> dict[str, Any]:
    if state.generation_task is not None and not state.generation_task.done():
        raise HTTPException(status_code=409, detail="生成进行中，暂不可切换项目。")

    project = state.projects.get(payload.project_id)
    if project is None:
        raise HTTPException(status_code=404, detail="项目不存在")

    state.current_project_id = payload.project_id
    persist_runtime_state()
    return project_snapshot(project)


@app.get("/api/config")
async def get_config() -> dict[str, str]:
    return {"prompt": current_project().prompt}


@app.put("/api/config")
async def put_config(payload: ConfigPayload) -> dict[str, str]:
    project = current_project()
    project.prompt = payload.prompt
    project.updated_at = now_iso()
    persist_runtime_state()
    return {"prompt": project.prompt}


@app.get("/api/agents/config")
async def get_agent_configs() -> dict[str, list[dict[str, str]]]:
    return {"agents": serialized_agent_configs()}


@app.put("/api/agents/config")
async def put_agent_configs(payload: AgentConfigPayload) -> dict[str, list[dict[str, str]]]:
    incoming_map: dict[str, dict[str, str]] = {}
    for item in payload.agents:
        cfg = item.model_dump()
        incoming_map[cfg["id"]] = cfg

    if set(incoming_map.keys()) != set(AGENTS.keys()):
        raise HTTPException(status_code=400, detail="agents 列表必须完整包含 id 1-7。")

    for agent_id in AGENTS:
        cfg = incoming_map[agent_id]
        cfg["name"] = cfg.get("name") or AGENTS[agent_id]
        cfg["role"] = cfg.get("role") or AGENT_ROLES[agent_id]
        cfg["base_url"] = cfg["base_url"].strip()
        cfg["model"] = cfg["model"].strip()
        cfg["system_prompt"] = cfg["system_prompt"].strip()
        if not cfg["base_url"] or not cfg["model"] or not cfg["system_prompt"]:
            raise HTTPException(status_code=400, detail=f"Agent {agent_id} 配置不完整。")

    state.agent_configs = incoming_map
    persist_runtime_state()
    return {"agents": serialized_agent_configs()}


@app.post("/api/generate/start")
async def start_generation() -> dict[str, str]:
    task = state.generation_task
    if task is not None and not task.done():
        if state.current_session_id is None:
            raise HTTPException(status_code=500, detail="Session state is inconsistent.")
        return {"session_id": state.current_session_id, "status": "already_running"}

    project = current_project()
    state.stop_event = asyncio.Event()
    session_id = f"gen-{random.randint(1000, 9999)}"
    state.current_session_id = session_id
    state.generation_task = asyncio.create_task(run_generation(session_id, project.prompt, rewrite_mode=False))
    return {"session_id": session_id, "status": "started"}


@app.post("/api/generate/rewrite")
async def rewrite_generation() -> dict[str, str]:
    task = state.generation_task
    if task is not None and not task.done():
        if state.current_session_id is None:
            raise HTTPException(status_code=500, detail="Session state is inconsistent.")
        return {"session_id": state.current_session_id, "status": "already_running"}

    project = current_project()
    if not project.chapter_history:
        raise HTTPException(status_code=400, detail="当前没有可重写的章节。")

    state.stop_event = asyncio.Event()
    session_id = f"gen-{random.randint(1000, 9999)}"
    state.current_session_id = session_id
    state.generation_task = asyncio.create_task(run_generation(session_id, project.prompt, rewrite_mode=True))
    return {"session_id": session_id, "status": "rewrite_started"}


@app.post("/api/generate/stop")
async def stop_generation() -> dict[str, str]:
    task = state.generation_task
    if task is None or task.done():
        return {"status": "idle"}

    state.stop_event.set()
    task.cancel()

    with contextlib.suppress(asyncio.CancelledError, asyncio.TimeoutError, Exception):
        await asyncio.wait_for(task, timeout=2.0)

    for agent_id, status in list(state.status_map.items()):
        if status == "thinking":
            state.status_map[agent_id] = "idle"
    await broadcast("agent_status", dict(state.status_map))

    if state.generation_task is task:
        state.generation_task = None

    return {"status": "stopping"}


@app.get("/api/document/export")
async def export_document(format: str = Query(default="md", pattern="^(md|txt)$")) -> Response:
    project = current_project()
    title = project.generated_title
    chapter_title = project.generated_chapter_title
    body = project.generated_content.strip() or "尚未生成正文内容。"

    if format == "txt":
        content = f"{title}\n\n{chapter_title}\n\n{body}\n"
        media_type = "text/plain; charset=utf-8"
        filename = "novel.txt"
    else:
        content = f"# {title}\n\n## {chapter_title}\n\n{body}\n"
        media_type = "text/markdown; charset=utf-8"
        filename = "novel.md"

    headers = {"Content-Disposition": f'attachment; filename="{filename}"'}
    return Response(content=content.encode("utf-8"), media_type=media_type, headers=headers)


@app.websocket("/api/ws/stream")
async def websocket_stream(websocket: WebSocket) -> None:
    await websocket.accept()
    async with state.lock:
        state.active_connections.add(websocket)

    try:
        project = current_project()
        await websocket.send_json({"type": "agent_status", "data": dict(state.status_map)})
        if project.generated_content:
            await websocket.send_json(
                {
                    "type": "content_stream",
                    "data": {
                        "chapter_title": project.generated_chapter_title,
                        "chunk": project.generated_content,
                    },
                }
            )

        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        pass
    finally:
        async with state.lock:
            state.active_connections.discard(websocket)
