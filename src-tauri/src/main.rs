#![cfg_attr(not(debug_assertions), windows_subsystem = "windows")]

use std::{
    io::{self, BufRead, BufReader},
    process::{Command, Stdio},
    sync::{Arc, OnceLock},
    thread,
};
use tauri::{webview::NewWindowResponse, Manager, WebviewUrl, WebviewWindow, WebviewWindowBuilder};

fn run_engine(window: &WebviewWindow, studio: &OnceLock<String>) -> Result<(), String> {
    let mut path = std::env::current_exe().map_err(|e| e.to_string())?;
    path.set_file_name(if cfg!(windows) {
        "hachimi-engine.exe"
    } else {
        "hachimi-engine"
    });
    let mut command = Command::new(path);
    #[cfg(windows)]
    {
        use std::os::windows::process::CommandExt;
        command.creation_flags(0x08000000); // CREATE_NO_WINDOW
    }
    let mut child = command
        .arg("--desktop")
        .stdin(Stdio::piped())
        .stdout(Stdio::piped())
        .spawn()
        .map_err(|e| e.to_string())?;
    // 父进程退出时管道关闭。只让自己启动的服务退出，不接管已运行的浏览器服务。
    let _lifetime = child.stdin.take();
    let mut output = BufReader::new(child.stdout.take().unwrap());
    let mut status = String::new();
    output.read_line(&mut status).map_err(|e| e.to_string())?;
    let mut parts = status.split_whitespace();
    let attached = match parts.next() {
        Some("HACHIMI-READY") => false,
        Some("HACHIMI-ATTACHED") => true,
        _ => return Err("音频引擎启动失败，请检查磁盘空间，或重新安装客户端。".into()),
    };
    let port = parts
        .next()
        .and_then(|p| p.parse::<u16>().ok())
        .filter(|&p| p != 0)
        .ok_or("音频引擎未返回有效端口")?;
    let url = studio.get_or_init(|| format!("http://127.0.0.1:{port}/"));
    window
        .navigate(url.parse().unwrap())
        .map_err(|e| e.to_string())?;
    let _ = io::copy(&mut output, &mut io::sink());
    let _ = child.wait();
    if !attached {
        return Err("音频引擎已退出，请重新打开客户端。".into());
    }
    Ok(())
}

fn main() {
    tauri::Builder::default()
        .plugin(tauri_plugin_single_instance::init(|app, _, _| {
            if let Some(window) = app.get_webview_window("main") {
                let _ = window.unminimize();
                let _ = window.set_focus();
            }
        }))
        .setup(|app| {
            let studio = Arc::<OnceLock<String>>::default();
            let allowed = studio.clone();
            let window = WebviewWindowBuilder::new(app, "main", WebviewUrl::default())
                .title("人人哈吉米")
                .theme(Some(tauri::Theme::Dark))
                .inner_size(1320.0, 850.0).min_inner_size(820.0, 580.0)
                .disable_drag_drop_handler()
                .initialization_script("window.hachimiDesktop = true;")
                .on_navigation(move |url| {
                    allowed.get().map(String::as_str) == Some(url.as_str()) || url.host_str() == Some("tauri.localhost")
                        || url.scheme() == "tauri"
                })
                .on_new_window(|url, _| {
                    if url.scheme() == "https" && matches!(url.host_str(), Some("pan.quark.cn" | "github.com")) {
                        let _ = open::that_detached(url.as_str());
                    }
                    NewWindowResponse::Deny
                })
                .build()?;
            thread::spawn(move || {
                if let Err(err) = run_engine(&window, &studio) {
                    eprintln!("{err}");
                    let _ = window.eval(format!(
                        "document.body.textContent = {};document.body.style.cssText = 'background:#101010;color:white;display:grid;place-items:center;height:100vh;font:16px sans-serif'",
                        serde_json::to_string(&err).unwrap()
                    ));
                }
            });
            Ok(())
        })
        .run(tauri::generate_context!())
        .expect("无法打开人人哈吉米");
}
