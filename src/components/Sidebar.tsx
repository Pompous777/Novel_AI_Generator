import { Crown, Globe, Users, GitMerge, PenTool, Database, CheckCircle2 } from 'lucide-react';
import AgentStatus from './AgentStatus';
import type { AgentRunStatus } from '../App';

interface SidebarProps {
  statusMap: Record<string, AgentRunStatus>;
  wsConnected: boolean;
  onOpenConfig: () => void;
}

const agents = [
  { id: '1', name: '总控 Agent', role: '导演 / 规划 / 节奏', icon: Crown },
  { id: '2', name: '世界观 Agent', role: '设定 / 势力 / 规则', icon: Globe },
  { id: '3', name: '人物 Agent', role: '人物卡 / 性格动机', icon: Users },
  { id: '4', name: '剧情规划 Agent', role: '大纲 / 分卷树结构', icon: GitMerge },
  { id: '5', name: '写作 Agent', role: '基于大纲单章撰写', icon: PenTool },
  { id: '6', name: '记忆 Agent', role: '长中短期上下文管理', icon: Database },
  { id: '7', name: '审校 Agent', role: '人设/逻辑/文风检查', icon: CheckCircle2 },
];

export default function Sidebar({ statusMap, wsConnected, onOpenConfig }: SidebarProps) {
  return (
    <aside className="sidebar glass-panel">
      <div className="header border-b" style={{ borderBottom: '1px solid var(--border-color)' }}>
        <h2 className="text-xl font-bold flex flex-row items-center gap-2">
          <span style={{ color: 'var(--accent-color)' }}>星云</span> AI小说
        </h2>
      </div>

      <div className="flex-col gap-4 p-4 flex-1" style={{ overflowY: 'auto' }}>
        <h3 className="text-sm text-muted font-bold tracking-wide uppercase">智能体工作流</h3>
        <div className="flex-col gap-2">
          {agents.map((agent) => (
            <AgentStatus
              key={agent.id}
              agent={{
                ...agent,
                status: statusMap[agent.id] ?? 'idle',
              }}
            />
          ))}
        </div>
      </div>

      <div className="p-4" style={{ borderTop: '1px solid var(--border-color)' }}>
        <div className="text-xs text-muted" style={{ marginBottom: '8px' }}>
          后端连接：{wsConnected ? '已连接' : '未连接'}
        </div>
        <button className="glass-button w-full" style={{ width: '100%' }} onClick={onOpenConfig}>
          配置智能体
        </button>
      </div>
    </aside>
  );
}
