# Windows x64 build strategy

GitHub Actions uses `windows-latest`, CPython 3.12 x64, uv, Node 22, stable Rust MSVC target, and MSBuild. It runs backend tests on Windows, packages FastAPI with PyInstaller, builds React, then produces Tauri MSI and NSIS bundles. The Python executable is included as a Tauri resource and artifacts are uploaded.

This workflow has not run in this workspace turn. A successful build proves packaging only; a startup smoke check and successful PST corpus tests are still required before claiming runtime or parser compatibility.
