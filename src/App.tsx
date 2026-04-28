import { useEffect, useMemo, useRef, useState } from 'react';
import Sidebar from './components/Sidebar';
import Workspace from './components/Workspace';
import AgentConfigModal from './components/AgentConfigModal';
import { defaultApiBase, ensureDesktopBackend } from './desktopBackend';

export type AgentRunStatus = 'idle' | 'thinking' | 'completed' | 'error';

type AgentStatusMap = Record<string, AgentRunStatus>;

type LogLevel = 'info' | 'success' | 'warning' | 'error';

export interface AgentLog {
  timestamp: string;
  agent_id: number;
  agent_name: string;
  message: string;
  level: LogLevel;
}

export interface AgentConfig {
  id: string;
  name: string;
  role: string;
  base_url: string;
  api_key: string;
  model: string;
  system_prompt: string;
}

interface ProjectSummary {
  id: string;
  name: string;
  chapter_count: number;
}

interface CurrentProject {
  id: string;
  name: string;
  prompt: string;
  chapter_title: string;
  content: string;
  chapter_count: number;
}

const API_BASE = (import.meta.env.VITE_API_BASE ?? defaultApiBase()).replace(/\/$/, '');
const WS_URL = `${API_BASE.replace(/^http/, 'ws')}/api/ws/stream`;

const DEFAULT_STATUS: AgentStatusMap = {
  '1': 'idle',
  '2': 'idle',
  '3': 'idle',
  '4': 'idle',
  '5': 'idle',
  '6': 'idle',
  '7': 'idle',
};

function nowHms() {
  return new Date().toTimeString().slice(0, 8);
}

async function sleep(ms: number) {
  await new Promise((resolve) => window.setTimeout(resolve, ms));
}

function App() {
  const [prompt, setPrompt] = useState('');
  const [statusMap, setStatusMap] = useState<AgentStatusMap>(DEFAULT_STATUS);
  const [logs, setLogs] = useState<AgentLog[]>([]);
  const [chapterTitle, setChapterTitle] = useState('');
  const [content, setContent] = useState('');
  const [wsConnected, setWsConnected] = useState(false);
  const [savingConfig, setSavingConfig] = useState(false);
  const [agentConfigs, setAgentConfigs] = useState<AgentConfig[]>([]);
  const [configModalOpen, setConfigModalOpen] = useState(false);
  const [savingAgentConfigs, setSavingAgentConfigs] = useState(false);
  const [projects, setProjects] = useState<ProjectSummary[]>([]);
  const [currentProjectId, setCurrentProjectId] = useState('');
  const [currentProjectName, setCurrentProjectName] = useState('');

  const wsRef = useRef<WebSocket | null>(null);
  const reconnectTimerRef = useRef<number | null>(null);

  const isGenerating = useMemo(
    () => Object.values(statusMap).some((status) => status === 'thinking'),
    [statusMap],
  );

  const canRewrite = useMemo(() => content.trim().length > 0 && !isGenerating, [content, isGenerating]);

  const pushSystemLog = (message: string, level: LogLevel = 'info') => {
    setLogs((prev) => [
      ...prev,
      {
        timestamp: nowHms(),
        agent_id: 1,
        agent_name: '系统',
        message,
        level,
      },
    ].slice(-500));
  };

  useEffect(() => {
    void ensureDesktopBackend(pushSystemLog);
  }, []);

  const loadProjects = async (): Promise<string> => {
    const res = await fetch(`${API_BASE}/api/projects`);
    if (!res.ok) throw new Error(`读取项目列表失败: HTTP ${res.status}`);
    const data: { current_project_id: string; projects: ProjectSummary[] } = await res.json();
    setProjects(data.projects ?? []);
    setCurrentProjectId(data.current_project_id ?? '');
    return data.current_project_id;
  };

  const loadCurrentProject = async () => {
    const res = await fetch(`${API_BASE}/api/projects/current`);
    if (!res.ok) throw new Error(`读取当前项目失败: HTTP ${res.status}`);
    const data: CurrentProject = await res.json();
    setCurrentProjectId(data.id);
    setCurrentProjectName(data.name);
    setPrompt(data.prompt ?? '');
    setChapterTitle(data.chapter_title ?? '');
    setContent(data.content ?? '');
  };

  useEffect(() => {
    const loadInitialData = async () => {
      for (let attempt = 1; attempt <= 12; attempt += 1) {
        try {
          await Promise.all([loadProjects(), loadCurrentProject()]);
          const agentRes = await fetch(`${API_BASE}/api/agents/config`);
          if (!agentRes.ok) throw new Error(`读取智能体配置失败: HTTP ${agentRes.status}`);
          const agentData: { agents: AgentConfig[] } = await agentRes.json();
          setAgentConfigs(agentData.agents ?? []);
          return;
        } catch (error) {
          if (attempt === 12) {
            const msg = error instanceof Error ? error.message : '未知错误';
            pushSystemLog(msg, 'error');
          }
          await sleep(500);
        }
      }
    };

    void loadInitialData();
  }, []);

  useEffect(() => {
    let closedByApp = false;

    const connect = () => {
      const ws = new WebSocket(WS_URL);
      wsRef.current = ws;

      ws.onopen = () => {
        setWsConnected(true);
      };

      ws.onmessage = (event) => {
        try {
          const payload = JSON.parse(event.data) as { type: string; data: unknown };
          if (payload.type === 'agent_status' && typeof payload.data === 'object' && payload.data) {
            setStatusMap(payload.data as AgentStatusMap);
            return;
          }

          if (payload.type === 'agent_log' && typeof payload.data === 'object' && payload.data) {
            const log = payload.data as AgentLog;
            setLogs((prev) => [...prev, log].slice(-500));
            return;
          }

          if (payload.type === 'content_stream' && typeof payload.data === 'object' && payload.data) {
            const streamData = payload.data as { chapter_title?: string; chunk?: string };
            if (streamData.chapter_title) setChapterTitle(streamData.chapter_title);
            if (streamData.chunk) setContent((prev) => prev + streamData.chunk);
            return;
          }

          if (payload.type === 'structured_data' && typeof payload.data === 'object' && payload.data) {
            pushSystemLog('收到结构化数据事件（structured_data）。', 'info');
          }
        } catch {
          pushSystemLog('收到无法解析的 WebSocket 消息。', 'warning');
        }
      };

      ws.onclose = () => {
        setWsConnected(false);
        if (closedByApp) return;
        reconnectTimerRef.current = window.setTimeout(connect, 1500);
      };

      ws.onerror = () => {
        pushSystemLog('WebSocket 连接异常。', 'warning');
      };
    };

    connect();

    return () => {
      closedByApp = true;
      if (reconnectTimerRef.current !== null) window.clearTimeout(reconnectTimerRef.current);
      wsRef.current?.close();
      wsRef.current = null;
    };
  }, []);

  const saveConfig = async () => {
    try {
      setSavingConfig(true);
      const res = await fetch(`${API_BASE}/api/config`, {
        method: 'PUT',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ prompt }),
      });
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      await loadProjects();
      pushSystemLog('当前项目核心设定已更新。', 'success');
    } catch (error) {
      const msg = error instanceof Error ? error.message : '未知错误';
      pushSystemLog(`更新设定失败：${msg}`, 'error');
    } finally {
      setSavingConfig(false);
    }
  };

  const selectProject = async (projectId: string) => {
    if (!projectId || projectId === currentProjectId) return;
    try {
      const res = await fetch(`${API_BASE}/api/projects/select`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ project_id: projectId }),
      });
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const data: CurrentProject = await res.json();
      setCurrentProjectId(data.id);
      setCurrentProjectName(data.name);
      setPrompt(data.prompt ?? '');
      setChapterTitle(data.chapter_title ?? '');
      setContent(data.content ?? '');
      setLogs([]);
      await loadProjects();
      pushSystemLog(`已切换到项目：${data.name}`, 'success');
    } catch (error) {
      const msg = error instanceof Error ? error.message : '未知错误';
      pushSystemLog(`切换项目失败：${msg}`, 'error');
    }
  };

  const createProject = async () => {
    const name = window.prompt('请输入新项目名称：');
    if (!name || !name.trim()) return;
    try {
      const res = await fetch(`${API_BASE}/api/projects`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ name: name.trim(), prompt: '' }),
      });
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const data: CurrentProject = await res.json();
      setCurrentProjectId(data.id);
      setCurrentProjectName(data.name);
      setPrompt(data.prompt ?? '');
      setChapterTitle(data.chapter_title ?? '');
      setContent(data.content ?? '');
      setLogs([]);
      await loadProjects();
      pushSystemLog(`新项目已创建：${data.name}`, 'success');
    } catch (error) {
      const msg = error instanceof Error ? error.message : '未知错误';
      pushSystemLog(`新建项目失败：${msg}`, 'error');
    }
  };

  const updateAgentConfigField = (id: string, field: keyof AgentConfig, value: string) => {
    setAgentConfigs((prev) =>
      prev.map((item) => (item.id === id ? { ...item, [field]: value } : item)),
    );
  };

  const exportAgentConfigJson = () => {
    const payload = {
      version: 1,
      exported_at: new Date().toISOString(),
      agents: agentConfigs,
    };
    const blob = new Blob([JSON.stringify(payload, null, 2)], { type: 'application/json' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `agent-config-${new Date().toISOString().slice(0, 19).replace(/[:T]/g, '-')}.json`;
    document.body.appendChild(a);
    a.click();
    a.remove();
    URL.revokeObjectURL(url);
    pushSystemLog('智能体配置已导出 JSON。', 'success');
  };

  const importAgentConfigJson = async (file: File) => {
    try {
      const text = await file.text();
      const data = JSON.parse(text) as { agents?: AgentConfig[] } | AgentConfig[];
      const incoming = Array.isArray(data) ? data : data.agents;
      if (!incoming || !Array.isArray(incoming)) {
        throw new Error('JSON 缺少 agents 数组');
      }

      const currentById = new Map(agentConfigs.map((item) => [item.id, item]));
      const merged: AgentConfig[] = [];
      for (const item of incoming) {
        if (!item || typeof item !== 'object') continue;
        const id = String(item.id || '').trim();
        if (!currentById.has(id)) continue;
        const base = currentById.get(id)!;
        merged.push({
          ...base,
          base_url: String(item.base_url ?? base.base_url),
          api_key: String(item.api_key ?? base.api_key),
          model: String(item.model ?? base.model),
          system_prompt: String(item.system_prompt ?? base.system_prompt),
        });
      }

      if (merged.length !== agentConfigs.length) {
        throw new Error('导入配置不完整，请确保包含 1-7 全部 Agent');
      }

      merged.sort((a, b) => Number(a.id) - Number(b.id));
      setAgentConfigs(merged);
      pushSystemLog('智能体配置已导入，请点击“保存配置”生效。', 'success');
    } catch (error) {
      const msg = error instanceof Error ? error.message : '未知错误';
      pushSystemLog(`导入配置失败：${msg}`, 'error');
    }
  };

  const saveAgentConfig = async () => {
    try {
      setSavingAgentConfigs(true);
      const res = await fetch(`${API_BASE}/api/agents/config`, {
        method: 'PUT',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ agents: agentConfigs }),
      });
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const data: { agents: AgentConfig[] } = await res.json();
      setAgentConfigs(data.agents);
      pushSystemLog('智能体配置已保存（全局配置）。', 'success');
      setConfigModalOpen(false);
    } catch (error) {
      const msg = error instanceof Error ? error.message : '未知错误';
      pushSystemLog(`保存智能体配置失败：${msg}`, 'error');
    } finally {
      setSavingAgentConfigs(false);
    }
  };

  const startGeneration = async () => {
    try {
      setContent('');
      setLogs([]);
      setChapterTitle('');
      const res = await fetch(`${API_BASE}/api/generate/start`, { method: 'POST' });
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const data: { session_id: string; status: string } = await res.json();
      pushSystemLog(`生成会话已启动：${data.session_id} (${data.status})`, 'success');
      await loadProjects();
    } catch (error) {
      const msg = error instanceof Error ? error.message : '未知错误';
      pushSystemLog(`启动生成失败：${msg}`, 'error');
    }
  };

  const rewriteGeneration = async () => {
    try {
      setContent('');
      setLogs([]);
      const res = await fetch(`${API_BASE}/api/generate/rewrite`, { method: 'POST' });
      if (!res.ok) {
        const text = await res.text();
        throw new Error(`HTTP ${res.status} ${text}`);
      }
      const data: { session_id: string; status: string } = await res.json();
      pushSystemLog(`重写会话已启动：${data.session_id} (${data.status})`, 'warning');
    } catch (error) {
      const msg = error instanceof Error ? error.message : '未知错误';
      pushSystemLog(`启动重写失败：${msg}`, 'error');
    }
  };

  const stopGeneration = async () => {
    try {
      const res = await fetch(`${API_BASE}/api/generate/stop`, { method: 'POST' });
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      pushSystemLog('已请求停止生成。', 'warning');
    } catch (error) {
      const msg = error instanceof Error ? error.message : '未知错误';
      pushSystemLog(`停止生成失败：${msg}`, 'error');
    }
  };

  const exportDocument = async () => {
    try {
      const res = await fetch(`${API_BASE}/api/document/export?format=md`);
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const blob = await res.blob();
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = 'novel.md';
      document.body.appendChild(a);
      a.click();
      a.remove();
      URL.revokeObjectURL(url);
      pushSystemLog('文档导出完成。', 'success');
    } catch (error) {
      const msg = error instanceof Error ? error.message : '未知错误';
      pushSystemLog(`导出失败：${msg}`, 'error');
    }
  };

  return (
    <>
      <div className="app-container">
        <Sidebar
          statusMap={statusMap}
          wsConnected={wsConnected}
          onOpenConfig={() => setConfigModalOpen(true)}
        />
        <Workspace
          prompt={prompt}
          onPromptChange={setPrompt}
          onSaveConfig={saveConfig}
          onStart={startGeneration}
          onRewrite={rewriteGeneration}
          onStop={stopGeneration}
          onExport={exportDocument}
          isGenerating={isGenerating}
          savingConfig={savingConfig}
          logs={logs}
          chapterTitle={chapterTitle}
          content={content}
          canRewrite={canRewrite}
          projectName={currentProjectName}
          projectOptions={projects}
          currentProjectId={currentProjectId}
          onSelectProject={selectProject}
          onCreateProject={createProject}
        />
      </div>

      <AgentConfigModal
        open={configModalOpen}
        configs={agentConfigs}
        saving={savingAgentConfigs}
        onChange={updateAgentConfigField}
        onSave={saveAgentConfig}
        onClose={() => setConfigModalOpen(false)}
        onExportJson={exportAgentConfigJson}
        onImportJson={importAgentConfigJson}
      />
    </>
  );
}

export default App;
