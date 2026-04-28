# 星云 AI小说生成器 - 后端 API 接口文档

本文档定义了前端（React）与后端多智能体系统（如 Python FastAPI, Node.js 等）之间的通信协议。由于多 Agent 协作需要实时输出思考过程日志以及流式正文更新，**强烈建议核心交互采用 WebSocket 或 SSE (Server-Sent Events) 双向通信**。

---

## 1. 核心业务流程概览
1. 客户端（前端）通过 `HTTP PUT /api/config` 确认并保存用户的“核心设定”。
2. 客户端触发 `HTTP POST /api/generate/start`，启动后端的 **【总控 Agent】**。
3. 客户端连接 `WebSocket /api/ws/stream`（或通过 SSE）。
4. 后端的各个 Agent 开始协同运作，通过长连接实时向客户端推送**“运行日志”**、**“各个 Agent 的红绿灯状态”**以及**“小说正文数据流”**。

---

## 2. HTTP 接口定义 (常规控制)

### 2.1 获取/更新前端设定 (Prompt / Config)
**获取设定**
- **GET** `/api/config`
- **Response**:
  ```json
  {
    "prompt": "一个赛博朋克故事：一个流浪的人工智能想学画画..."
  }
  ```

**保存设定** (对应前端界面的“更新设定”按钮)
- **PUT** `/api/config`
- **Body**:
  ```json
  {
    "prompt": "新的故事设定..."
  }
  ```

### 2.2 启动全自动生成
- **POST** `/api/generate/start`
- **Description**: 激活总控 Agent，开始自动分配任务给其他 Agent。
- **Response**:
  ```json
  {
    "session_id": "gen-9942",
    "status": "started"
  }
  ```

### 2.3 停止/中断生成
- **POST** `/api/generate/stop`
- **Description**: 紧急终止所有正在 `thinking` 的 Agent 线程。

### 2.4 导出小说文档
- **GET** `/api/document/export`
- **Description**: 返回当前生成的完整小说文本文件流（TXT / Markdown / Word），对应前端右上角的操作。

---

## 3. WebSocket 实时长连接接口 (核心交互)

这是整个多智能体系统的“灵魂”，用于让前端的 UI “动”起来。

- **Endpoint**: `ws://<domain>/api/ws/stream`

后端通过 WebSocket 下发的数据必须包含 `type` 字段，前端通过判断 `type` 进行对应的 UI 更新：

### 3.1 智能体状态更新 (Agent Status)
用于左侧 Sidebar 更新 7 个 Agent 的红绿灯状态（支持状态：`idle`, `thinking`, `completed`, `error`）。
```json
{
  "type": "agent_status",
  "data": {
    "1": "completed", // 总控 Agent (1)
    "2": "completed", // 世界观 Agent (2)
    "3": "completed", // 人物 Agent (3)
    "4": "thinking",  // 剧情规划 Agent (4) 目前正在思考
    "5": "idle",      // 写作 Agent (5)
    "6": "idle",      // 记忆 Agent (6)
    "7": "idle"       // 审校 Agent (7)
  }
}
```

### 3.2 智能体运行日志推送 (Agent Logs)
用于在“提示词控制台”下方的日志面板展示，让用户看到 Agent 是如何思考和拉取 FAISS 向量库的。
```json
{
  "type": "agent_log",
  "data": {
    "timestamp": "12:59:04",
    "agent_id": 6, 
    "agent_name": "记忆 Agent",
    "message": "调取人物卡片 [林夜 - 冷静+腹黑] 加入短期记忆池，FAISS 相似度匹配 0.89",
    "level": "info" // 可选: info (白/灰字), success (绿字), warning (黄字), error (红字)
  }
}
```

### 3.3 小说正文流式打字机输出 (Novel Content Stream)
用于右侧“阅读与编辑区”实时渲染大段的内容。
```json
{
  "type": "content_stream",
  "data": {
    "chapter_title": "第一章：最初的画笔",
    "chunk": "霓虹雨倾盆而下，冲刷着第四..." // 每次返回的文本增量 (Token流)
  }
}
```

### 3.4 结构化数据/调试抛出 (可选)
如果后端 世界观 Agent 或 剧情规划 Agent 生成了明确的 JSON 结构，并希望前端弹窗或专门视图渲染这棵“树”，可以发送特殊数据结构。
```json
{
  "type": "structured_data",
  "data": {
    "data_type": "plot_tree", // 剧情树 (arc1, chapters...)
    "content": {
      "arc1": {
        "goal": "逃离第四区",
        "chapters": [{"summary": "第一章的内容..."}]
      }
    }
  }
}
```

---

## 开发建议 (后端使用 Python 时的技术栈推荐)
1. **框架推荐**: 建议使用 `FastAPI`，因为它原生支持极好的 WebSocket 和异步操作 (`asyncio`)，非常适合多智能体这种高频并发请求。
2. **多Agent通信框架**: 用 `LangGraph` 或 `AutoGen` 做智能体底层的图编排调度，向外包成一个 Stream 迭代器，然后 FastAPI 把迭代结果原封不动从 WebSockets 给前端塞过去。
3. **向量检索**: `记忆 Agent` 非常适合接入 `FAISS` 库，把“人物变化”和“世界状态”切片后扔进索引，在每次调用 `写作 Agent` 之前让 `记忆 Agent` 先行提取最近两章的摘要组装进 Prompt。
