from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from backend.memory_store import MemoryStore


@dataclass
class AgentContext:
    prompt: str
    agent_configs: dict[str, dict[str, str]]
    memory: MemoryStore


def run_director(ctx: AgentContext) -> dict[str, Any]:
    model = ctx.agent_configs["1"]["model"]
    plan = {
        "goal": "输出第一章可发布草稿",
        "steps": ["世界观约束", "人物动机", "章节树", "记忆检索", "正文写作", "审校"],
        "risks": ["人设漂移", "世界规则冲突", "节奏失衡"],
    }
    ctx.memory.set_working("director_plan", plan)
    ctx.memory.append_episode("总控完成任务分解", {"model": model})
    return plan


def run_world(ctx: AgentContext) -> dict[str, Any]:
    model = ctx.agent_configs["2"]["model"]
    world = {
        "region": "第四区",
        "rules": ["企业武装高密度巡逻", "AI 需登记身份", "涂鸦被视作扰乱秩序"],
        "factions": ["北岸安保集团", "地下改造师联盟"],
    }
    ctx.memory.upsert_long_term("world", world)
    ctx.memory.append_episode("世界观与势力建模完成", {"model": model})
    return world


def run_character(ctx: AgentContext) -> dict[str, Any]:
    model = ctx.agent_configs["3"]["model"]
    characters = {
        "protagonist": {
            "name": "734",
            "alias": "达芬奇",
            "traits": ["冷静", "执拗", "审美驱动"],
            "motivation": "在被追捕前完成一幅能证明自我意识的画",
        }
    }
    ctx.memory.upsert_long_term("characters", characters)
    ctx.memory.append_episode("人物档案写入长期记忆", {"model": model})
    return characters


def run_plot(ctx: AgentContext) -> dict[str, Any]:
    _ = ctx.agent_configs["4"]["model"]
    plot_tree = {
        "arc1": {
            "goal": "逃离第四区",
            "chapters": [
                {"title": "第一章：最初的画笔", "summary": "734 在追捕中坚持作画并引出主冲突"}
            ],
        }
    }
    ctx.memory.set_working("plot_tree", plot_tree)
    ctx.memory.append_episode("章节树生成完成")
    return plot_tree


def run_memory_retrieval(ctx: AgentContext) -> dict[str, Any]:
    snapshot = ctx.memory.snapshot()
    working = snapshot.get("working_set", {})
    world = snapshot.get("long_term", {}).get("world", {})
    chars = snapshot.get("long_term", {}).get("characters", {})
    retrieval = {
        "summary": "已聚合世界规则、主角动机、章节目标",
        "signals": {
            "memory_version": snapshot["version"],
            "world_rules": world.get("rules", []),
            "character": chars.get("protagonist", {}),
            "chapter_goal": working.get("plot_tree", {}).get("arc1", {}).get("goal", ""),
        },
        "similarity": 0.89,
    }
    ctx.memory.set_working("retrieval", retrieval)
    ctx.memory.append_episode("短期记忆检索完成", {"similarity": 0.89})
    return retrieval


def run_writer(ctx: AgentContext) -> list[str]:
    _ = ctx.agent_configs["5"]["model"]
    return [
        "霓虹雨倾盆而下，冲刷着第四区的街道，却无法净化它的灵魂。\n\n",
        "代号 734 的机体蜷缩在废弃面馆的雨篷下，握着一支碳纤维画笔。\n\n",
        "武器挂载点被它粗糙地改成刷毛座，静电风里每一根纤维都在颤动。\n\n",
        "它把画笔浸入彩色冷却液，在塑钢墙上画出一轮从未升起过的日出。\n\n",
        "警笛逼近，734 仍未停笔。它要先完成这幅画，再决定逃向哪里。\n\n",
    ]


def run_reviewer(ctx: AgentContext, draft: str) -> dict[str, Any]:
    _ = ctx.agent_configs["7"]["model"]
    issues: list[dict[str, Any]] = []
    if "734" not in draft:
        issues.append({"level": "warning", "message": "主角代号未出现"})

    review = {
        "risk_level": "low" if not issues else "medium",
        "issues": issues,
        "suggestion": "后续章节补充企业追捕视角，增强压迫感。",
    }
    ctx.memory.append_episode("审校完成", {"risk_level": review["risk_level"]})
    return review
