# Local API contract v1

Base URL: a per-launch IPv4 loopback port supplied by the Tauri `local_api_config` command. All routes require `Authorization: Bearer <per-launch token>`. Never log tokens or bodies.

`GET /health` returns `200 {"status":"ok","service":"mailmind-local"}` for the matching per-launch token; missing or invalid tokens receive `401`.

`GET /v1/parser/demo` requires the bearer token and reports synthetic fixture parser ID, counts, paths, and message count. It does not read PST or write the database. Errors: `401` for absent/invalid token; `422` for invalid synthetic fixture. FastAPI docs are disabled.

`POST /v1/archives/inspect` requires the bearer token and accepts `{ "path": "absolute-local-file.pst" }`. It opens the selected PST read-only and returns only the parser ID, format label, byte size, folder count, and message count. Folder count includes the format's built-in/system folder nodes but excludes the root container. It does not return folder names, message metadata/bodies, or attachment information and does not write to SQLite. Errors: `401` for absent/invalid token, `422` for missing/inaccessible/malformed/non-PST files, and `503` when the platform parser binding is unavailable. Requests are allowed only from the Tauri origins and Vite development origin configured in the local service.

`POST /v1/archives/browse` accepts `{ "path": "absolute-local-file.pst", "folder_path": ["Top of Personal Folders", "Inbox"], "limit": 50 }`. It returns the folder tree and up to 100 messages from the selected folder, with subject, sender display name, received time, and attachment count only. It never reads body properties or attachment bytes. `folder_path` is a sequence of exact folder names; omit it to select the root. Errors follow the inspection route. The message list is capped to keep the response bounded.

Future import endpoints should only use explicit user-selected local paths, validate regular files, read-only stream source, enforce size/time quotas, and return job IDs without message bodies by default.
