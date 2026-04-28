import { useRef } from 'react';

export interface AgentConfig {
  id: string;
  name: string;
  role: string;
  base_url: string;
  api_key: string;
  model: string;
  system_prompt: string;
}

interface AgentConfigModalProps {
  open: boolean;
  configs: AgentConfig[];
  saving: boolean;
  onChange: (id: string, field: keyof AgentConfig, value: string) => void;
  onSave: () => void;
  onClose: () => void;
  onExportJson: () => void;
  onImportJson: (file: File) => void;
}

export default function AgentConfigModal({
  open,
  configs,
  saving,
  onChange,
  onSave,
  onClose,
  onExportJson,
  onImportJson,
}: AgentConfigModalProps) {
  const fileInputRef = useRef<HTMLInputElement | null>(null);
  if (!open) return null;

  return (
    <div className="modal-overlay" onClick={onClose}>
      <div className="modal-panel glass-panel" onClick={(e) => e.stopPropagation()}>
        <div className="modal-header">
          <h3 className="text-lg font-bold">智能体配置</h3>
          <div className="flex-row gap-2">
            <button className="glass-button" onClick={onExportJson}>导出 JSON</button>
            <button className="glass-button" onClick={() => fileInputRef.current?.click()}>导入 JSON</button>
            <button className="glass-button" onClick={onClose}>关闭</button>
          </div>
          <input
            ref={fileInputRef}
            type="file"
            accept="application/json"
            style={{ display: 'none' }}
            onChange={(e) => {
              const file = e.target.files?.[0];
              if (file) onImportJson(file);
              e.currentTarget.value = '';
            }}
          />
        </div>

        <div className="modal-body">
          {configs.map((cfg) => (
            <div key={cfg.id} className="agent-config-card glass-panel">
              <div className="text-sm font-bold" style={{ marginBottom: 8 }}>
                {cfg.name}（{cfg.role}）
              </div>

              <label className="text-xs text-muted">Base URL</label>
              <input
                className="glass-input"
                value={cfg.base_url}
                onChange={(e) => onChange(cfg.id, 'base_url', e.target.value)}
                placeholder="https://api.openai.com/v1"
              />

              <label className="text-xs text-muted" style={{ marginTop: 8 }}>API Key</label>
              <input
                className="glass-input"
                value={cfg.api_key}
                onChange={(e) => onChange(cfg.id, 'api_key', e.target.value)}
                placeholder="sk-..."
                type="password"
              />

              <label className="text-xs text-muted" style={{ marginTop: 8 }}>模型名称</label>
              <input
                className="glass-input"
                value={cfg.model}
                onChange={(e) => onChange(cfg.id, 'model', e.target.value)}
                placeholder="gpt-4.1"
              />

              <label className="text-xs text-muted" style={{ marginTop: 8 }}>系统提示词</label>
              <textarea
                className="glass-input"
                rows={4}
                value={cfg.system_prompt}
                onChange={(e) => onChange(cfg.id, 'system_prompt', e.target.value)}
              />
            </div>
          ))}
        </div>

        <div className="modal-footer">
          <button className="glass-button" onClick={onClose}>取消</button>
          <button className="glass-button primary" onClick={onSave} disabled={saving}>
            {saving ? '保存中...' : '保存配置'}
          </button>
        </div>
      </div>
    </div>
  );
}
