# MailMind — Phase 1 foundation

Local-first Windows desktop foundation for PST ingestion research. The app starts with a native picker for a local PST path and an explicit read-only inspection action that reports archive size and folder/message counts. Inspection does not import message content or open attachments. Phase 1 also provides a React/Tauri shell, loopback-only FastAPI service, SQLite schema, and synthetic parser demonstration. It is not a mail viewer or AI assistant.

## Layout

- `frontend/`: React + TypeScript + Vite UI
- `src-tauri/`: Tauri 2 application and Windows bundle configuration
- `backend/`: Python 3.12 FastAPI service, database, and parser abstraction
- `tests/`: backend tests using synthetic data only
- `docs/`: architecture, API, schema, parser evaluation, risks, and build/test plans

## Development

Install Python 3.12, `uv`, Node.js, and Rust. Then install dependencies: run `uv sync --extra dev` in `backend/` and `npm install` in `frontend/`. From the repository root, launch the desktop app with `frontend/node_modules/.bin/tauri dev`; Tauri discovers `src-tauri/tauri.conf.json` from the repository root and runs frontend hooks in `frontend/`. The desktop host launches the local Python service. Run backend tests from `backend/` with `uv run pytest`.

To build a Windows x64 installer, push the workflow to GitHub and run **Windows x64 build** from the Actions tab (or push to `main`/`master`). Download the `mailmind-windows-x64` artifact from the completed run. See `docs/architecture.md` for security boundaries and current limits. PST metadata inspection uses the replaceable libpff adapter; no message content is extracted. A valid synthetic PST has not yet been run through the parser. Windows build and parser compatibility remain unverified until the Windows workflow and synthetic corpus checks succeed.
