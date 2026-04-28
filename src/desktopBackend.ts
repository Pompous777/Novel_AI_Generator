import type { AgentLog } from './App';

let started = false;
let sidecarChild: { pid: number; kill: () => Promise<void> } | null = null;
let stopping = false;

const isDesktop = () => typeof window !== 'undefined' && '__TAURI_INTERNALS__' in window;

export function defaultApiBase() {
  return isDesktop() ? 'http://127.0.0.1:32123' : 'http://127.0.0.1:8000';
}

function decodeRaw(data: Uint8Array): string {
  return new TextDecoder('utf-8', { fatal: false }).decode(data);
}

async function stopDesktopBackend(
  log: (message: string, level?: AgentLog['level']) => void,
): Promise<void> {
  if (!sidecarChild || stopping) return;

  stopping = true;
  const child = sidecarChild;
  sidecarChild = null;
  try {
    await child.kill();
    log(`桌面后端 sidecar 已请求停止（pid=${child.pid}）。`, 'info');
  } catch (error) {
    const msg = error instanceof Error ? error.message : String(error);
    log(`停止桌面后端 sidecar 失败：${msg}`, 'warning');
  } finally {
    started = false;
    stopping = false;
  }
}

export async function ensureDesktopBackend(
  log: (message: string, level?: AgentLog['level']) => void,
): Promise<void> {
  if (!isDesktop() || started) return;

  started = true;
  try {
    const shell = await import('@tauri-apps/plugin-shell');
    const command = shell.Command.sidecar(
      'binaries/novel-backend',
      [],
      {
        encoding: 'raw',
        env: {
          PYTHONUTF8: '1',
          PYTHONIOENCODING: 'utf-8',
        },
      },
    );

    command.stdout.on('data', (chunk) => {
      const line = decodeRaw(chunk).trim();
      if (line) log(`[sidecar stdout] ${line}`, 'info');
    });
    command.stderr.on('data', (chunk) => {
      const line = decodeRaw(chunk).trim();
      if (line) log(`[sidecar stderr] ${line}`, 'warning');
    });
    command.on('error', (error) => {
      log(`[sidecar error] ${error}`, 'error');
    });
    command.on('close', ({ code, signal }) => {
      started = false;
      sidecarChild = null;
      log(`桌面后端 sidecar 已退出（code=${String(code)}, signal=${String(signal)}）。`, 'warning');
    });

    const child = await command.spawn();
    sidecarChild = child;
    log(`桌面后端 sidecar 已启动（pid=${child.pid}）。`, 'success');

    window.addEventListener('beforeunload', () => {
      void stopDesktopBackend(log);
    });
  } catch (error) {
    started = false;
    const msg = error instanceof Error ? error.message : String(error);
    log(`启动桌面后端失败：${msg}`, 'error');
  }
}
