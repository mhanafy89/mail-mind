#![cfg_attr(not(debug_assertions), windows_subsystem = "windows")]
use std::{fs::{self, OpenOptions}, net::TcpListener, process::{Child, Command, Stdio}, sync::Mutex};
use tauri::Manager;

struct Backend { child: Mutex<Option<Child>>, log_path: String }
struct ApiCredentials { token: String, port: u16 }

#[derive(serde::Serialize)]
struct LocalApiConfig { token: String, base_url: String }

#[derive(serde::Serialize)]
struct LocalApiStatus { process: String, log_path: String }

#[tauri::command]
fn local_api_config(state: tauri::State<'_, ApiCredentials>) -> LocalApiConfig {
    LocalApiConfig { token: state.token.clone(), base_url: format!("http://127.0.0.1:{}", state.port) }
}

#[tauri::command]
fn local_api_status(state: tauri::State<'_, Backend>) -> LocalApiStatus {
    let process = match state.child.lock() {
        Ok(mut child) => match child.as_mut() {
            Some(child) => match child.try_wait() {
                Ok(Some(status)) => format!("stopped (exit status {status})"),
                Ok(None) => "running".to_string(),
                Err(error) => format!("status unavailable ({error})"),
            },
            None => "not started".to_string(),
        },
        Err(_) => "status unavailable".to_string(),
    };
    LocalApiStatus { process, log_path: state.log_path.clone() }
}

fn main() {
    tauri::Builder::default()
        .plugin(tauri_plugin_dialog::init())
        .invoke_handler(tauri::generate_handler![local_api_config, local_api_status])
        .setup(|app| {
            let token = uuid::Uuid::new_v4().to_string();
            let port = TcpListener::bind(("127.0.0.1", 0))?.local_addr()?.port();
            app.manage(ApiCredentials { token: token.clone(), port });
            let resource = app.path().resource_dir()?.join("mailmind-api.exe");
            let log_dir = app.path().app_log_dir()?;
            fs::create_dir_all(&log_dir)?;
            let log_path = log_dir.join("backend.log");
            let log_file = OpenOptions::new().create(true).append(true).open(&log_path)?;
            let child = if cfg!(debug_assertions) {
                let mut cmd = Command::new("uv");
                cmd.args(["run", "python", "-m", "mailmind", "--host", "127.0.0.1", "--port", &port.to_string(), "--token", &token]);
                let backend_dir = std::path::Path::new(env!("CARGO_MANIFEST_DIR"))
                    .parent().expect("src-tauri must be inside the repository")
                    .join("backend");
                cmd.current_dir(backend_dir)
                    .stdout(Stdio::from(log_file.try_clone()?)).stderr(Stdio::from(log_file.try_clone()?)).spawn()?
            } else {
                Command::new(resource).args(["--host", "127.0.0.1", "--port", &port.to_string(), "--token", &token])
                    .stdout(Stdio::from(log_file.try_clone()?)).stderr(Stdio::from(log_file)).spawn()?
            };
            app.manage(Backend { child: Mutex::new(Some(child)), log_path: log_path.to_string_lossy().into_owned() });
            Ok(())
        })
        .build(tauri::generate_context!())
        .expect("error while building MailMind")
        .run(|app, event| {
            if let tauri::RunEvent::Exit = event {
                if let Some(state) = app.try_state::<Backend>() {
                    if let Ok(mut child) = state.child.lock() {
                        if let Some(mut process) = child.take() { let _ = process.kill(); }
                    }
                }
            }
        });
}
