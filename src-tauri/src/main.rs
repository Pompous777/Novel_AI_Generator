#![cfg_attr(not(debug_assertions), windows_subsystem = "windows")]

#[cfg(target_os = "windows")]
fn kill_backend_processes() {
    use std::process::Command;

    // 双名称兜底：开发态和打包态 sidecar 名可能不同。
    let image_names = [
        "novel-backend.exe",
        "novel-backend-x86_64-pc-windows-msvc.exe",
    ];

    for image_name in image_names {
        let _ = Command::new("taskkill")
            .args(["/F", "/T", "/IM", image_name])
            .status();
    }
}

#[cfg(not(target_os = "windows"))]
fn kill_backend_processes() {}

fn main() {
    tauri::Builder::default()
        .plugin(tauri_plugin_shell::init())
        .build(tauri::generate_context!())
        .expect("error while building tauri application")
        .run(|_app, event| {
            if matches!(
                event,
                tauri::RunEvent::ExitRequested { .. } | tauri::RunEvent::Exit
            ) {
                kill_backend_processes();
            }
        });
}
