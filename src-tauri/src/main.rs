#![cfg_attr(not(debug_assertions), windows_subsystem = "windows")]
use std::{process::{Child, Command, Stdio}, sync::Mutex};
use tauri::Manager;

struct Backend(Mutex<Option<Child>>);
struct ApiCredentials { token: String }

#[tauri::command]
fn local_api_token(state: tauri::State<'_, ApiCredentials>) -> String { state.token.clone() }

fn main() {
    tauri::Builder::default()
        .plugin(tauri_plugin_dialog::init())
        .invoke_handler(tauri::generate_handler![local_api_token])
        .setup(|app| {
            let token = uuid::Uuid::new_v4().to_string();
            app.manage(ApiCredentials { token: token.clone() });
            let resource = app.path().resource_dir()?.join("mailmind-api.exe");
            let child = if cfg!(debug_assertions) {
                let mut cmd = Command::new("uv");
                cmd.args(["run", "python", "-m", "mailmind", "--host", "127.0.0.1", "--port", "8765", "--token", &token]);
                let backend_dir = std::path::Path::new(env!("CARGO_MANIFEST_DIR"))
                    .parent().expect("src-tauri must be inside the repository")
                    .join("backend");
                cmd.current_dir(backend_dir)
                    .stdout(Stdio::null()).stderr(Stdio::null()).spawn()?
            } else {
                Command::new(resource).args(["--host", "127.0.0.1", "--port", "8765", "--token", &token])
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
