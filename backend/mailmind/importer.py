"""Background, read-only PST import into MailMind's private SQLite database."""
from __future__ import annotations

import hashlib
import json
import threading
import uuid
from pathlib import Path

from .database import connect, default_database_path


class ImportBusyError(RuntimeError):
    pass


class ImportManager:
    def __init__(self, pst_parser):
        self.pst_parser = pst_parser
        self._lock = threading.Lock()
        self._jobs: dict[str, dict] = {}
        self._active: str | None = None

    def start(self, raw_path: str) -> dict:
        path = Path(raw_path)
        if path.suffix.lower() != ".pst":
            raise ValueError("Choose a file with the .pst extension")
        if not path.is_absolute() or not path.is_file():
            raise ValueError("The selected PST path must be an existing local file")
        job_id = str(uuid.uuid4())
        with self._lock:
            if self._active:
                current = self._jobs.get(self._active, {})
                if current.get("state") in {"queued", "running"}:
                    raise ImportBusyError("Another archive import is already running")
            self._active = job_id
            self._jobs[job_id] = {
                "id": job_id, "state": "queued", "stage": "queued", "progress_percent": 0,
                "processed_messages": 0, "total_messages": 0, "imported_messages": 0,
                "partial_messages": 0, "imported_folders": 0, "attachment_count": 0,
                "already_imported": False, "error": None,
            }
        threading.Thread(target=self._run, args=(job_id, path), name=f"mailmind-import-{job_id[:8]}", daemon=True).start()
        return self.get(job_id)

    def get(self, job_id: str) -> dict | None:
        with self._lock:
            job = self._jobs.get(job_id)
            return dict(job) if job else None

    def _update(self, job_id: str, **changes) -> None:
        with self._lock:
            self._jobs[job_id].update(changes)

    def _run(self, job_id: str, path: Path) -> None:
        db = None
        try:
            self._update(job_id, state="running", stage="hashing")
            digest = hashlib.sha256()
            size = path.stat().st_size
            read = 0
            with path.open("rb") as source:
                while chunk := source.read(1024 * 1024):
                    digest.update(chunk)
                    read += len(chunk)
                    self._update(job_id, progress_percent=min(15, int(read * 15 / max(size, 1))))
            sha256 = digest.hexdigest()
            db = connect(default_database_path())
            existing = db.execute(
                "SELECT id, (SELECT COUNT(*) FROM folders WHERE archive_id=pst_archives.id), "
                "(SELECT COUNT(*) FROM messages WHERE archive_id=pst_archives.id) "
                "FROM pst_archives WHERE source_sha256=?", (sha256,),
            ).fetchone()
            if existing:
                self._update(job_id, state="completed", stage="already imported", progress_percent=100,
                             already_imported=True, imported_folders=existing[1], imported_messages=existing[2],
                             processed_messages=existing[2], total_messages=existing[2])
                return

            inspection = self.pst_parser.inspect(path)
            total_messages = int(inspection["message_count"])
            total_folders = int(inspection["folder_count"])
            self._update(job_id, stage="importing", progress_percent=15, total_messages=total_messages)
            archive_id = str(uuid.uuid5(uuid.NAMESPACE_URL, f"mailmind:pst:{sha256}"))
            folder_ids: dict[str, str] = {}
            imported_folders = imported_messages = partial_messages = attachment_count = processed = 0
            with db:
                db.execute(
                    "INSERT INTO pst_archives(id,source_name,source_size,source_sha256,parser_id) VALUES(?,?,?,?,?)",
                    (archive_id, path.name, size, sha256, self.pst_parser.parser_id),
                )
                for record in self.pst_parser.iter_import_records(path):
                    if record["kind"] == "folder":
                        path_key = json.dumps(record["path"], ensure_ascii=False, separators=(",", ":"))
                        folder_id = str(uuid.uuid5(uuid.UUID(archive_id), f"folder:{path_key}"))
                        parent_path = json.dumps(record["parent_path"], ensure_ascii=False, separators=(",", ":"))
                        parent_id = folder_ids.get(parent_path)
                        db.execute(
                            "INSERT INTO folders(id,archive_id,parent_id,display_name,path,source_key) VALUES(?,?,?,?,?,?)",
                            (folder_id, archive_id, parent_id, record["name"], path_key, record.get("source_key")),
                        )
                        folder_ids[path_key] = folder_id
                        imported_folders += 1
                    elif record["kind"] == "message":
                        path_key = json.dumps(record["path"], ensure_ascii=False, separators=(",", ":"))
                        message_id = str(uuid.uuid5(uuid.UUID(archive_id), f"message:{record['source_key']}"))
                        content = {key: record.get(key) for key in ("subject", "sender_name", "sent_at", "received_at", "body_text", "body_html")}
                        content_hash = hashlib.sha256(json.dumps(content, ensure_ascii=False, sort_keys=True).encode("utf-8")).hexdigest()
                        status = record.get("import_status", "complete")
                        db.execute(
                            "INSERT INTO messages(id,archive_id,folder_id,source_key,content_sha256,subject,sender_name,sent_at,received_at,body_text,body_html,import_status) "
                            "VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
                            (message_id, archive_id, folder_ids.get(path_key), record["source_key"], content_hash,
                             record.get("subject"), record.get("sender_name"), record.get("sent_at"),
                             record.get("received_at"), record.get("body_text"), record.get("body_html"), status),
                        )
                        db.execute("INSERT INTO messages_fts(message_id,subject,sender,body_text) VALUES(?,?,?,?)",
                                   (message_id, record.get("subject") or "", record.get("sender_name") or "", record.get("body_text") or ""))
                        imported_messages += 1
                        partial_messages += status != "complete"
                        for attachment in record.get("attachments", []):
                            attachment_id = str(uuid.uuid5(uuid.UUID(message_id), f"attachment:{attachment['source_key']}"))
                            db.execute(
                                "INSERT INTO attachments(id,message_id,source_key,filename,mime_type,byte_size) VALUES(?,?,?,?,?,?)",
                                (attachment_id, message_id, attachment["source_key"], attachment.get("filename"),
                                 attachment.get("mime_type"), int(attachment.get("byte_size", 0))),
                            )
                            attachment_count += 1
                        processed += 1
                        percent = 15 + int(processed * 84 / max(total_messages, 1))
                        self._update(job_id, progress_percent=min(99, percent), processed_messages=processed,
                                     imported_messages=imported_messages, partial_messages=partial_messages,
                                     imported_folders=imported_folders, attachment_count=attachment_count)

            self._update(job_id, state="completed", stage="complete", progress_percent=100,
                         processed_messages=processed, total_messages=total_messages,
                         imported_messages=imported_messages, partial_messages=partial_messages,
                         imported_folders=imported_folders, attachment_count=attachment_count,
                         expected_folders=total_folders)
        except Exception as exc:
            self._update(job_id, state="failed", stage="failed", error=str(exc)[:500])
        finally:
            if db is not None:
                db.close()

