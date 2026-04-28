import React from 'react';
import type { AgentRunStatus } from '../App';

interface AgentStatusProps {
  agent: {
    name: string;
    role: string;
    status: AgentRunStatus;
    icon: React.ElementType;
  };
}

export default function AgentStatus({ agent }: AgentStatusProps) {
  const Icon = agent.icon;

  const getStatusColor = () => {
    switch (agent.status) {
      case 'completed':
        return '#22c55e';
      case 'thinking':
        return '#ffffff';
      case 'error':
        return '#ef4444';
      default:
        return 'var(--text-muted)';
    }
  };

  return (
    <div
      className="glass-panel p-4 flex-row items-center gap-4"
      style={{
        background: agent.status === 'thinking' ? 'rgba(255, 255, 255, 0.05)' : 'var(--bg-color-glass)',
        border: agent.status === 'thinking' ? '1px solid #ffffff' : '1px solid var(--border-color)',
        transition: 'all var(--transition-normal)',
      }}
    >
      <div className="icon-wrapper" style={{ color: getStatusColor() }}>
        <Icon size={20} />
      </div>
      <div className="flex-col flex-1">
        <div className="text-sm font-bold">{agent.name}</div>
        <div className="text-xs text-muted">{agent.role}</div>
      </div>
      <div className={`status-indicator ${agent.status}`} title={agent.status} />
    </div>
  );
}
