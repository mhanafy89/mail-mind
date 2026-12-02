# MailMind — Phase 1 foundation

Local-first Windows desktop foundation for PST ingestion research. The app starts with a native picker to select a local PST path; selection does not read or import the archive yet. Phase 1 also provides a React/Tauri shell, loopback-only FastAPI service, SQLite schema, and synthetic parser demonstration. It is not a mail viewer or AI assistant.

## Layout

- `frontend/`: React + TypeScript + Vite UI
- `src-tauri/`: Tauri 2 application and Windows bundle configuration
- `backend/`: Python 3.12 FastAPI service, database, and parser abstraction
- `tests/`: backend tests using synthetic data only
- `docs/`: architecture, API, schema, parser evaluation, risks, and build/test plans

## Development

Install Python 3.12, `uv`, Node.js, and Rust. Then install dependencies: run `uv sync --extra dev` in `backend/` and `npm install` in `frontend/`. From the repository root, launch the desktop app with `frontend/node_modules/.bin/tauri dev`; Tauri discovers `src-tauri/tauri.conf.json` from the repository root and runs frontend hooks in `frontend/`. The desktop host launches the local Python service. Run backend tests from `backend/` with `uv run pytest`.

To build a Windows x64 installer, push the workflow to GitHub and run **Windows x64 build** from the Actions tab (or push to `main`/`master`). Download the `mailmind-windows-x64` artifact from the completed run. See `docs/architecture.md` for security boundaries and current limits. The synthetic parser accepts JSON fixtures, not PST files. Windows build and parser compatibility remain unverified until the workflow succeeds; PST parsing is not implemented.
