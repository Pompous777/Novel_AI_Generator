import { FileText, Settings, Play, Download, Square, RefreshCw, FolderPlus } from 'lucide-react';
import type { AgentLog } from '../App';

interface ProjectOption {
  id: string;
  name: string;
  chapter_count: number;
}

interface WorkspaceProps {
  prompt: string;
  onPromptChange: (value: string) => void;
  onSaveConfig: () => void;
  onStart: () => void;
  onRewrite: () => void;
  onStop: () => void;
  onExport: () => void;
  isGenerating: boolean;
  savingConfig: boolean;
  logs: AgentLog[];
  chapterTitle: string;
  content: string;
  canRewrite: boolean;
  projectName: string;
  projectOptions: ProjectOption[];
  currentProjectId: string;
  onSelectProject: (projectId: string) => void;
  onCreateProject: () => void;
}

function getLogColor(level: AgentLog['level']) {
  switch (level) {
    case 'success':
      return '#22c55e';
    case 'warning':
      return '#facc15';
    case 'error':
      return '#ef4444';
    default:
      return '#b3b3b3';
  }
}

export default function Workspace({
  prompt,
  onPromptChange,
  onSaveConfig,
  onStart,
  onRewrite,
  onStop,
  onExport,
  isGenerating,
  savingConfig,
  logs,
  chapterTitle,
  content,
  canRewrite,
  projectName,
  projectOptions,
  currentProjectId,
  onSelectProject,
  onCreateProject,
}: WorkspaceProps) {
  const paragraphs = content
    .split('\n\n')
    .map((item) => item.trim())
    .filter(Boolean);

  return (
    <>
      <div className="console-panel glass-panel flex-col">
        <div className="p-4 border-b flex-row justify-between items-center" style={{ borderBottom: '1px solid var(--border-color)' }}>
          <h3 className="font-bold flex flex-row items-center gap-2"><Settings size={18}/> 提示词控制台</h3>
          <button className="glass-button text-xs primary" style={{ padding: '6px 12px' }} onClick={onSaveConfig} disabled={savingConfig}>
            {savingConfig ? '保存中...' : '更新设定'}
          </button>
        </div>

        <div className="flex-1 p-4 flex-col gap-4" style={{ overflowY: 'auto' }}>
          <div className="flex-col gap-2">
            <label className="text-xs text-muted font-bold uppercase">核心设定（当前项目）</label>
            <textarea
              className="glass-input"
              rows={4}
              value={prompt}
              onChange={(e) => onPromptChange(e.target.value)}
              style={{ resize: 'vertical' }}
            />
          </div>

          <div className="flex-col gap-2 flex-1">
            <label className="text-xs text-muted font-bold uppercase flex-row justify-between items-center">
              <span>智能体运行日志</span>
              <span style={{color: '#888', fontSize: '10px'}}>实时流</span>
            </label>
            <div className="glass-input text-xs font-mono text-muted" style={{ height: '100%', minHeight: '300px', overflowY: 'auto', background: 'rgba(0,0,0,0.6)', lineHeight: '1.6' }}>
              {logs.length === 0 && <div style={{ color: '#888' }}>[--:--:--] 等待日志...</div>}
              {logs.map((log, idx) => (
                <div key={`${log.timestamp}-${idx}`} style={{ color: getLogColor(log.level) }}>
                  [{log.timestamp}] {log.agent_name}: {log.message}
                </div>
              ))}
            </div>
          </div>
        </div>

        <div className="p-4 flex-row gap-2" style={{ borderTop: '1px solid var(--border-color)' }}>
          {!isGenerating ? (
            <>
              <button className="glass-button primary" style={{ flex: 1, padding: '12px', display: 'flex', justifyContent: 'center' }} onClick={onStart}>
                <Play size={16} /> 生成下一章
              </button>
              <button className="glass-button" style={{ padding: '12px', display: 'flex', justifyContent: 'center' }} onClick={onRewrite} disabled={!canRewrite}>
                <RefreshCw size={16} /> 打回重写
              </button>
            </>
          ) : (
            <button className="glass-button" style={{ flex: 1, padding: '12px', display: 'flex', justifyContent: 'center' }} onClick={onStop}>
              <Square size={16} /> 停止生成
            </button>
          )}
        </div>
      </div>

      <div className="editor-panel glass-panel flex-col">
        <header className="p-4 flex-col gap-2 border-b" style={{ borderBottom: '1px solid var(--border-color)' }}>
          <div className="flex-row items-center justify-between">
            <div className="flex-row items-center gap-4">
              <FileText size={20} className="text-muted" />
              <h1 className="text-lg font-bold">项目：{projectName || '未命名项目'}</h1>
            </div>
            <div className="flex-row gap-2">
              <button className="glass-button" onClick={onExport}><Download size={16} /> 导出文档</button>
            </div>
          </div>
          <div className="flex-row gap-2 items-center">
            <select
              className="glass-input"
              style={{ maxWidth: '340px', padding: '10px 12px' }}
              value={currentProjectId}
              onChange={(e) => onSelectProject(e.target.value)}
            >
              {projectOptions.map((p) => (
                <option key={p.id} value={p.id}>{p.name}（{p.chapter_count} 章）</option>
              ))}
            </select>
            <button className="glass-button" onClick={onCreateProject}><FolderPlus size={16} /> 新建项目</button>
          </div>
        </header>

        <div className="p-8 flex-1" style={{ overflowY: 'auto' }}>
          <h2 className="text-2xl font-bold mb-6" style={{ marginBottom: '24px' }}>{chapterTitle || '尚未生成章节'}</h2>
          <div className="text-secondary" style={{ lineHeight: '1.8', fontSize: '16px', maxWidth: '800px', margin: '0 auto' }}>
            {paragraphs.length === 0 && (
              <p style={{ marginBottom: '1.5em', color: 'var(--text-muted)' }}>
                暂无正文内容。点击“生成下一章”后将实时显示。
              </p>
            )}
            {paragraphs.map((paragraph, idx) => (
              <p key={idx} style={{ marginBottom: '1.5em' }}>{paragraph}</p>
            ))}
            {isGenerating && (
              <p style={{ marginBottom: '1.5em', color: 'var(--text-primary)' }}>
                <i>*写作 Agent 正在持续输出中...*</i> <span className="status-indicator thinking" style={{ display: 'inline-block', marginLeft: '8px' }}></span>
              </p>
            )}
          </div>
        </div>
      </div>
    </>
  );
}
