# Tauri 桌面封装（开箱即用）

当前项目已采用 **Tauri + Python sidecar** 方案：
- 前端打包进 Tauri 窗口。
- Python 后端打成独立 exe（sidecar）随应用一起分发。
- 桌面端启动时自动拉起 sidecar（端口 `127.0.0.1:32123`）。

## 一次性安装

```bash
npm install
```

并确保本机已安装：
- Rust toolchain（`rustup`, `cargo`）
- Python 3.10+
- Visual Studio C++ Build Tools（Windows 打包需要）

## 开发调试

1. 先跑浏览器前端（可选手动起后端）：
```bash
npm run dev
```

2. 桌面壳调试：
```bash
npm run tauri:dev
```

## 生产打包（推荐一条命令）

```bash
npm run desktop:build
```

该命令会：
1. 用 PyInstaller 生成 `novel-backend.exe`
2. 拷贝到 `src-tauri/binaries/novel-backend-x86_64-pc-windows-msvc.exe`
3. 执行 `tauri build` 输出安装包

安装包输出目录：
`src-tauri/target/release/bundle`

## 仅重建 sidecar

```bash
npm run desktop:sidecar
```

## 关键文件

- sidecar 启动入口：`backend/launcher.py`
- sidecar 打包脚本：`scripts/build-sidecar.ps1`
- 一键桌面打包：`scripts/build-desktop.ps1`
- Tauri 配置：`src-tauri/tauri.conf.json`
- 能力配置：`src-tauri/capabilities/default.json`
