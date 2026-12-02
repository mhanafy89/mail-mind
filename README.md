# MailMind — Phase 1 foundation

Local-first Windows desktop foundation for PST ingestion research. Phase 1 provides a React/Tauri shell, loopback-only FastAPI service, SQLite schema, and synthetic parser demonstration. It is not a mail viewer or AI assistant.

## Layout

- `frontend/`: React + TypeScript + Vite UI
- `src-tauri/`: Tauri 2 application and Windows bundle configuration
- `backend/`: Python 3.12 FastAPI service, database, and parser abstraction
- `tests/`: backend tests using synthetic data only
- `docs/`: architecture, API, schema, parser evaluation, risks, and build/test plans

## Development

Install Python 3.12, `uv`, Node.js, and Rust. Then install dependencies in `backend/` (`uv sync --extra dev`) and `frontend/` (`npm install`). From `frontend/`, run `npm run tauri -- dev`; the desktop host launches the local Python service. Backend-only tests run from `backend/` with `uv run pytest`.

See `docs/architecture.md` for security boundaries and current limits. The synthetic parser accepts JSON fixtures, not PST files. A Windows workflow is prepared, but must run before Windows runtime or parser compatibility can be claimed.
