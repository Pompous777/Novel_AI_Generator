# Backend

## Run

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -r backend/requirements.txt
uvicorn backend.main:app --reload --port 8000
```

## Architecture

- `backend/main.py`: API 层（HTTP/WebSocket）
- `backend/orchestrator.py`: 调度层（状态机 + 步骤编排）
- `backend/memory_store.py`: 记忆层（long_term / episodic / working_set）
- `backend/agents.py`: 执行层（世界观/人物/剧情/写作/审校）

## Endpoints

- `GET /api/config`
- `PUT /api/config`
- `GET /api/agents/config`
- `PUT /api/agents/config`
- `POST /api/generate/start`
- `POST /api/generate/stop`
- `GET /api/document/export?format=md|txt`
- `WS /api/ws/stream`
