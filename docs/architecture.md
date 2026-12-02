# MailMind Phase 1 architecture

Phase 1 creates a desktop shell and integration seams. The UI can select a local `.pst` path and explicitly request read-only metadata inspection (file size and folder/message counts). It does not render a mailbox, extract message content or attachment bytes, write to the PST, or call Ollama.

## Runtime

```text
React / TypeScript / Vite
       │ Tauri invoke for per-launch token; HTTP loopback API
       ▼
Tauri 2 Rust host — owns child lifecycle and random bearer token
       │ starts/stops
       ▼
FastAPI executable — SQLite / FTS5
```

The API binds IPv4 loopback on a per-launch port. The desktop host generates a random token and passes it only to its child process; the UI receives the token and base URL through a Tauri command. All API routes, including health, require that token so an unrelated or stale local service cannot appear connected. The UI polls authenticated readiness; same-user process risks remain to be addressed.

## Repository structure

`backend/mailmind/` contains API, schema, database helper, and parser protocol. `frontend/src/` contains the React shell and service probe. `src-tauri/` contains desktop host and bundle setup. `tests/` contains synthetic fixtures and backend contract tests. `docs/` contains architecture and validation decisions.

## Security boundaries

- PST inspection uses a replaceable adapter and opens the original source read-only. The native parser still needs valid synthetic-corpus and Windows-runner validation.
- Attachments remain inert bytes; never execute or launch them.
- Email content stays local; no external AI, telemetry, or analytics integration is present.
- Never commit PST/OST/MSG/EML data. Existing fixture is synthetic.
- Token is a local-process boundary, not protection against compromised same-user software.
