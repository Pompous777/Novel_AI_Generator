from __future__ import annotations

import asyncio
import json
import re
from dataclasses import dataclass
from typing import Any, Awaitable, Callable

from backend.agents import AgentContext, run_memory_retrieval
from backend.llm_client import ChatRequest, LLMClient
from backend.memory_store import MemoryStore


StatusCallback = Callable[[dict[str, str]], Awaitable[None]]
LogCallback = Callable[[int, str, str], Awaitable[None]]
ContentCallback = Callable[[str], Awaitable[None]]
StructuredCallback = Callable[[dict[str, Any]], Awaitable[None]]


@dataclass
class OrchestratorResult:
    chapter_title: str
    content: str
    summary: str


class GenerationOrchestrator:
    def __init__(
        self,
        prompt: str,
        agent_configs: dict[str, dict[str, str]],
        memory: MemoryStore,
        stop_event: asyncio.Event,
        on_status: StatusCallback,
        on_log: LogCallback,
        on_content_chunk: ContentCallback,
        on_structured: StructuredCallback,
        chapter_number: int,
        previous_chapter_summary: str,
        rewrite_mode: bool,
    ) -> None:
        self.prompt = prompt
        self.agent_configs = agent_configs
        self.memory = memory
        self.stop_event = stop_event
        self.on_status = on_status
        self.on_log = on_log
        self.on_content_chunk = on_content_chunk
        self.on_structured = on_structured
        self.chapter_number = chapter_number
        self.previous_chapter_summary = previous_chapter_summary
        self.rewrite_mode = rewrite_mode
        self.status_map = {str(i): "idle" for i in range(1, 8)}
        self.llm = LLMClient()

    def ensure_not_stopped(self) -> None:
        if self.stop_event.is_set():
            raise asyncio.CancelledError("用户已停止生成。")

    async def sleep_or_cancel(self, seconds: float) -> None:
        end = asyncio.get_event_loop().time() + seconds
        while asyncio.get_event_loop().time() < end:
            self.ensure_not_stopped()
            await asyncio.sleep(0.1)

    async def set_status(self, agent_id: str, status: str) -> None:
        self.status_map[agent_id] = status
        await self.on_status(dict(self.status_map))

    @staticmethod
    def _parse_json(raw: str) -> dict[str, Any]:
        text = raw.strip()
        if text.startswith("```"):
            text = re.sub(r"^```(?:json)?", "", text)
            text = re.sub(r"```$", "", text).strip()

        try:
            return json.loads(text)
        except Exception:
            pass

        match = re.search(r"\{[\s\S]*\}", text)
        if match:
            try:
                return json.loads(match.group(0))
            except Exception:
                return {}
        return {}

    async def _call_agent(self, agent_id: str, user_prompt: str, *, temperature: float = 0.4) -> str:
        cfg = self.agent_configs[agent_id]
        agent_name = cfg["name"]
        base_url = cfg["base_url"]
        model = cfg["model"]
        if not cfg.get("api_key", "").strip():
            raise RuntimeError(f"{agent_name} 未配置 API Key")

        last_error: Exception | None = None
        for attempt in range(1, 4):
            try:
                return await self.llm.chat(
                    base_url,
                    cfg["api_key"],
                    ChatRequest(
                        model=model,
                        system_prompt=cfg["system_prompt"],
                        user_prompt=user_prompt,
                        temperature=temperature,
                    ),
                )
            except Exception as exc:
                last_error = exc
                if attempt < 3:
                    await self.on_log(int(agent_id), f"调用失败，准备重试 {attempt}/2：{exc}", "warning")
                    await self.sleep_or_cancel(0.8 * attempt)

        raise RuntimeError(
            f"{agent_name} 调用失败(base_url={base_url}, model={model}): {last_error}"
        )

    async def run(self) -> OrchestratorResult:
        self.memory.reset_for_session()
        await self.on_status(dict(self.status_map))
        ctx = AgentContext(prompt=self.prompt, agent_configs=self.agent_configs, memory=self.memory)

        # 1) 总控调度
        await self.set_status("1", "thinking")
        plan_raw = await self._call_agent(
            "1",
            (
                f"用户需求：{self.prompt}\n"
                f"当前要生成第 {self.chapter_number} 章。"
                f"上一章摘要：{self.previous_chapter_summary or '无'}\n"
                f"重写模式：{'是' if self.rewrite_mode else '否'}。\n"
                "请输出 JSON：{goal:string,steps:string[],acceptance:string[]}"
            ),
            temperature=0.2,
        )
        plan = self._parse_json(plan_raw)
        steps = plan.get("steps") if isinstance(plan.get("steps"), list) else []
        await self.on_log(1, f"调度计划已生成，包含 {len(steps)} 个阶段。", "info")
        self.memory.set_working("director_plan", plan)

        # 2) 世界观
        await self.set_status("2", "thinking")
        world_raw = await self._call_agent(
            "2",
            (
                f"用户需求：{self.prompt}\n"
                f"第 {self.chapter_number} 章写作前，输出世界约束 JSON："
                "{rules:string[],factions:string[],forbidden:string[]}"
            ),
            temperature=0.3,
        )
        world = self._parse_json(world_raw)
        rules = world.get("rules") if isinstance(world.get("rules"), list) else []
        self.memory.upsert_long_term("world", world)
        await self.on_log(2, f"世界规则建模完成，规则数：{len(rules)}。", "info")
        await self.set_status("2", "completed")

        # 3) 人物
        await self.set_status("3", "thinking")
        character_raw = await self._call_agent(
            "3",
            (
                f"用户需求：{self.prompt}\n"
                f"第 {self.chapter_number} 章，输出人物 JSON："
                "{protagonist:{name:string,alias:string,traits:string[],motivation:string},supporting:object[]}"
            ),
            temperature=0.4,
        )
        characters = self._parse_json(character_raw)
        protagonist = characters.get("protagonist") if isinstance(characters.get("protagonist"), dict) else {}
        alias = protagonist.get("alias") or protagonist.get("name") or "主角"
        self.memory.upsert_long_term("characters", characters)
        await self.on_log(3, f"主角已确认：{alias}。", "info")
        await self.set_status("3", "completed")

        # 4) 剧情规划
        await self.set_status("4", "thinking")
        plot_raw = await self._call_agent(
            "4",
            (
                f"用户需求：{self.prompt}\n"
                f"请仅规划第 {self.chapter_number} 章并输出 JSON："
                "{chapter_title:string,goal:string,beats:string[],ending_hook:string}"
            ),
            temperature=0.35,
        )
        plot = self._parse_json(plot_raw)
        await self.on_structured({"data_type": "plot_tree", "content": plot})
        await self.on_log(4, "章节树已下发。", "success")
        self.memory.set_working("plot_tree", plot)
        await self.set_status("4", "completed")

        # 5) 记忆检索
        await self.set_status("6", "thinking")
        retrieval = run_memory_retrieval(ctx)
        await self.on_log(6, f"记忆检索完成，相似度 {retrieval['similarity']:.2f}。", "info")
        await self.set_status("6", "completed")

        # 6) 写作
        await self.set_status("5", "thinking")
        writer_raw = await self._call_agent(
            "5",
            (
                "请根据以下上下文写小说单章，输出 JSON："
                "{chapter_title:string,summary:string,content:string}\n"
                f"用户需求：{self.prompt}\n"
                f"章节编号：{self.chapter_number}\n"
                f"重写模式：{'是' if self.rewrite_mode else '否'}\n"
                f"上一章摘要：{self.previous_chapter_summary or '无'}\n"
                f"调度计划：{json.dumps(plan, ensure_ascii=False)}\n"
                f"世界观：{json.dumps(world, ensure_ascii=False)}\n"
                f"人物：{json.dumps(characters, ensure_ascii=False)}\n"
                f"章节规划：{json.dumps(plot, ensure_ascii=False)}\n"
                f"记忆信号：{json.dumps(retrieval, ensure_ascii=False)}"
            ),
            temperature=0.7,
        )
        writer_data = self._parse_json(writer_raw)

        chapter_title = str(writer_data.get("chapter_title") or plot.get("chapter_title") or f"第{self.chapter_number}章")
        summary = str(writer_data.get("summary") or f"第{self.chapter_number}章摘要")
        content = str(writer_data.get("content") or "")

        # Fallback: some models return plain text instead of strict JSON.
        if not content.strip():
            plain = writer_raw.strip()
            if plain.startswith("```"):
                plain = re.sub(r"^```(?:markdown|md|text)?", "", plain)
                plain = re.sub(r"```$", "", plain).strip()
            if plain and not plain.startswith("{"):
                content = plain
                if summary == f"第{self.chapter_number}章摘要":
                    summary = content[:80] + ("..." if len(content) > 80 else "")
                await self.on_log(5, "写作 Agent 未返回 JSON，已按纯文本正文接管。", "warning")
            else:
                content = "本章生成失败：写作 Agent 未返回有效正文。"

        paragraphs = [p.strip() for p in content.split("\n\n") if p.strip()]
        await self.on_log(5, "开始流式写作。", "info")
        for idx, paragraph in enumerate(paragraphs, start=1):
            self.ensure_not_stopped()
            chunk = paragraph + "\n\n"
            await self.on_content_chunk(chunk)
            await self.on_log(5, f"正文片段推送 {idx}/{len(paragraphs)}。", "success")
            await self.sleep_or_cancel(0.35)

        await self.set_status("5", "completed")

        # 7) 审校
        await self.set_status("7", "thinking")
        review_raw = await self._call_agent(
            "7",
            (
                "请审校以下文本并输出 JSON：{risk_level:string,issues:string[],suggestions:string[]}\n"
                f"需求：{self.prompt}\n"
                f"章节标题：{chapter_title}\n"
                f"正文：{content[:4000]}"
            ),
            temperature=0.2,
        )
        review = self._parse_json(review_raw)
        risk = review.get("risk_level") or "unknown"
        await self.on_log(7, f"审校完成，风险等级：{risk}。", "info")
        await self.set_status("7", "completed")

        self.memory.append_episode(summary, {"chapter": self.chapter_number, "title": chapter_title})
        await self.set_status("1", "completed")
        await self.on_log(1, "生成完成。", "success")
        return OrchestratorResult(chapter_title=chapter_title, content=content, summary=summary)


