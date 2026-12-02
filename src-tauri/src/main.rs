#![cfg_attr(not(debug_assertions), windows_subsystem = "windows")]
use std::{net::TcpListener, process::{Child, Command, Stdio}, sync::Mutex};
use tauri::Manager;

struct Backend(Mutex<Option<Child>>);
struct ApiCredentials { token: String, port: u16 }

#[derive(serde::Serialize)]
struct LocalApiConfig { token: String, base_url: String }

#[tauri::command]
fn local_api_config(state: tauri::State<'_, ApiCredentials>) -> LocalApiConfig {
    LocalApiConfig { token: state.token.clone(), base_url: format!("http://127.0.0.1:{}", state.port) }
}

fn main() {
    tauri::Builder::default()
        .plugin(tauri_plugin_dialog::init())
        .invoke_handler(tauri::generate_handler![local_api_config])
        .setup(|app| {
            let token = uuid::Uuid::new_v4().to_string();
            let port = TcpListener::bind(("127.0.0.1", 0))?.local_addr()?.port();
            app.manage(ApiCredentials { token: token.clone(), port });
            let resource = app.path().resource_dir()?.join("mailmind-api.exe");
            let child = if cfg!(debug_assertions) {
                let mut cmd = Command::new("uv");
                cmd.args(["run", "python", "-m", "mailmind", "--host", "127.0.0.1", "--port", &port.to_string(), "--token", &token]);
                let backend_dir = std::path::Path::new(env!("CARGO_MANIFEST_DIR"))
                    .parent().expect("src-tauri must be inside the repository")
                    .join("backend");
                cmd.current_dir(backend_dir)
                    .stdout(Stdio::null()).stderr(Stdio::null()).spawn()?
            } else {
                Command::new(resource).args(["--host", "127.0.0.1", "--port", &port.to_string(), "--token", &token])
                    .stdout(Stdio::null()).stderr(Stdio::null()).spawn()?
            };
            app.manage(Backend(Mutex::new(Some(child))));
            Ok(())
        })
        .build(tauri::generate_context!())
        .expect("error while building MailMind")
        .run(|app, event| {
            if let tauri::RunEvent::Exit = event {
                if let Some(state) = app.try_state::<Backend>() {
                    if let Ok(mut child) = state.0.lock() {
                        if let Some(mut process) = child.take() { let _ = process.kill(); }
                    }
                }
            }
        });
}
