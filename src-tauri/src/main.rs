#![cfg_attr(not(debug_assertions), windows_subsystem = "windows")]
use std::{
    fs::{self, OpenOptions},
    io::{Read, Write},
    net::{Ipv4Addr, SocketAddrV4, TcpListener, TcpStream},
    process::{Child, Command, Stdio},
    sync::Mutex,
    time::Duration,
};
use tauri::Manager;

struct Backend { child: Mutex<Option<Child>>, log_path: String }
struct ApiCredentials { token: String, port: u16 }

#[derive(serde::Serialize)]
struct LocalApiStatus { process: String, log_path: String }

#[derive(serde::Serialize)]
struct LocalApiResponse { status: u16, body: String }

fn request_local_api(
    credentials: &ApiCredentials,
    method: &str,
    route: &str,
    body: &str,
) -> Result<LocalApiResponse, String> {
    let address = SocketAddrV4::new(Ipv4Addr::LOCALHOST, credentials.port);
    let mut stream = TcpStream::connect_timeout(&address.into(), Duration::from_secs(3))
        .map_err(|error| format!("Could not connect to the local service: {error}"))?;
    stream.set_read_timeout(Some(Duration::from_secs(15))).map_err(|error| error.to_string())?;
    stream.set_write_timeout(Some(Duration::from_secs(5))).map_err(|error| error.to_string())?;
    write!(
        stream,
        "{method} {route} HTTP/1.1\r\nHost: 127.0.0.1:{}\r\nAuthorization: Bearer {}\r\nContent-Type: application/json\r\nContent-Length: {}\r\nConnection: close\r\n\r\n{}",
        credentials.port,
        credentials.token,
        body.len(),
        body,
    ).map_err(|error| format!("Could not send a request to the local service: {error}"))?;

    let mut response = Vec::new();
    stream.read_to_end(&mut response).map_err(|error| format!("Could not read the local service response: {error}"))?;
    let header_end = response.windows(4).position(|window| window == b"\r\n\r\n")
        .ok_or_else(|| "The local service returned an invalid HTTP response".to_string())?;
    let headers = String::from_utf8_lossy(&response[..header_end]);
    let status = headers.lines().next()
        .and_then(|line| line.split_whitespace().nth(1))
        .and_then(|code| code.parse::<u16>().ok())
        .ok_or_else(|| "The local service returned an invalid HTTP status".to_string())?;
    let response_body = String::from_utf8_lossy(&response[header_end + 4..]).into_owned();
    Ok(LocalApiResponse { status, body: response_body })
}

#[tauri::command]
fn local_api_health(credentials: tauri::State<'_, ApiCredentials>) -> Result<(), String> {
    let response = request_local_api(&credentials, "GET", "/health", "")?;
    if response.status == 200 { Ok(()) } else { Err(format!("Local service health returned HTTP {}", response.status)) }
}

#[tauri::command]
fn local_api_post(
    credentials: tauri::State<'_, ApiCredentials>,
    route: String,
    body: String,
) -> Result<LocalApiResponse, String> {
    if body.len() > 65_536 {
        return Err("Local API request body is too large".to_string());
    }
    if route != "/v1/archives/inspect" && route != "/v1/archives/browse" && route != "/v1/imports" && route != "/v1/search" {
        return Err("Unsupported local API route".to_string());
    }
    request_local_api(&credentials, "POST", &route, &body)
}

#[tauri::command]
fn local_api_get(
    credentials: tauri::State<'_, ApiCredentials>,
    route: String,
) -> Result<LocalApiResponse, String> {
    let path_id = route.strip_prefix("/v1/imports/").or_else(|| route.strip_prefix("/v1/messages/"));
    let Some(id) = path_id else { return Err("Unsupported local API route".to_string()); };
    if id.len() != 36 || !id.chars().all(|character| character.is_ascii_hexdigit() || character == '-') {
        return Err("Unsupported local API route".to_string());
    }
    request_local_api(&credentials, "GET", &route, "")
}

#[tauri::command]
fn local_api_status(state: tauri::State<'_, Backend>, credentials: tauri::State<'_, ApiCredentials>) -> LocalApiStatus {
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
    let process = match request_local_api(&credentials, "GET", "/health", "") {
        Ok(response) if response.status == 200 => format!("{process}; API HTTP 200"),
        Ok(response) => format!("{process}; API HTTP {}", response.status),
        Err(error) => format!("{process}; API check failed: {error}"),
    };
    LocalApiStatus { process, log_path: state.log_path.clone() }
}

fn main() {
    tauri::Builder::default()
        .plugin(tauri_plugin_dialog::init())
        .invoke_handler(tauri::generate_handler![local_api_health, local_api_post, local_api_get, local_api_status])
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
