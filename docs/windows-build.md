# Windows x64 build strategy

GitHub Actions uses `windows-latest`, CPython 3.12 x64, uv, Node 22, stable Rust MSVC target, and MSBuild. It generates the invented PST fixture from a pinned writer source, installs and verifies libpff, runs backend tests (including parsing that fixture), packages FastAPI with PyInstaller, builds React, then produces Tauri MSI and NSIS bundles. The Python executable is included as a Tauri resource and artifacts are uploaded.

This workflow has not run in this workspace turn. A successful build and synthetic parser test will establish initial Windows x64 evidence, but a packaged startup smoke check is still required before claiming the full app runtime is validated.
