from fastapi import FastAPI, Header, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from pathlib import Path
import os
import uuid
from .parser import LibPffParser, SyntheticJsonParser
from .importer import ImportBusyError, ImportManager
from .database import connect, default_database_path

app = FastAPI(title="MailMind Local API", version="0.1.0", docs_url=None, redoc_url=None)
app.add_middleware(CORSMiddleware, allow_origins=["tauri://localhost", "http://tauri.localhost", "https://tauri.localhost", "http://127.0.0.1:1420"], allow_methods=["GET", "POST"], allow_headers=["Authorization", "Content-Type"], allow_credentials=False)
TOKEN = os.environ.get("MAILMIND_LOCAL_TOKEN", "development-only")
FIXTURE = Path(__file__).resolve().parents[2] / "tests" / "fixtures" / "synthetic-mailbox.json"
parser = SyntheticJsonParser()
pst_parser = LibPffParser()
import_manager = ImportManager(pst_parser)

class InspectArchiveRequest(BaseModel):
    path: str = Field(min_length=1, max_length=32768)

class BrowseArchiveRequest(BaseModel):
    path: str = Field(min_length=1, max_length=32768)
    folder_path: list[str] = Field(default_factory=list, max_length=64)
    limit: int = Field(default=50, ge=1, le=100)

class StartImportRequest(BaseModel):
    path: str = Field(min_length=1, max_length=32768)

class SearchRequest(BaseModel):
    query: str = Field(min_length=1, max_length=200)
    limit: int = Field(default=50, ge=1, le=100)

def authorize(authorization: str | None):
    if authorization != f"Bearer {TOKEN}":
        raise HTTPException(status_code=401, detail="Unauthorized")

@app.get("/health")
def health(authorization: str | None = Header(default=None)):
    authorize(authorization)
    return {"status": "ok", "service": "mailmind-local"}

@app.get("/v1/parser/demo")
def parser_demo(authorization: str | None = Header(default=None)):
    authorize(authorization)
    try:
        return {"parser": parser.parser_id, "inspection": parser.inspect(FIXTURE), "folders": parser.folders(FIXTURE), "messages": len(parser.messages(FIXTURE))}
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

@app.post("/v1/archives/inspect")
def inspect_archive(payload: InspectArchiveRequest, authorization: str | None = Header(default=None)):
    authorize(authorization)
    path = Path(payload.path)
    try:
        result = pst_parser.inspect(path)
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return {"parser": pst_parser.parser_id, "inspection": result}

@app.post("/v1/archives/browse")
def browse_archive(payload: BrowseArchiveRequest, authorization: str | None = Header(default=None)):
    authorize(authorization)
    try:
        return pst_parser.browse(Path(payload.path), payload.folder_path, payload.limit)
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

@app.post("/v1/imports", status_code=202)
def start_import(payload: StartImportRequest, authorization: str | None = Header(default=None)):
    authorize(authorization)
    try:
        return import_manager.start(payload.path)
    except ImportBusyError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

@app.get("/v1/imports/{job_id}")
def get_import(job_id: str, authorization: str | None = Header(default=None)):
    authorize(authorization)
    try:
        job_id = str(uuid.UUID(job_id))
    except ValueError as exc:
        raise HTTPException(status_code=404, detail="Import job not found") from exc
    job = import_manager.get(job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="Import job not found")
    return job

@app.post("/v1/search")
def search_messages(payload: SearchRequest, authorization: str | None = Header(default=None)):
    authorize(authorization)
    query = payload.query.strip()
    if not query:
        raise HTTPException(status_code=422, detail="Enter a word or phrase to search")
    # Treat user input as a literal FTS phrase so operators cannot alter the query.
    fts_query = '"' + query.replace('"', '""') + '"'
    db = connect(default_database_path())
    try:
        rows = db.execute(
            "SELECT m.id,m.subject,m.sender_name,m.received_at,m.body_text,f.display_name,f.path, "
            "snippet(messages_fts,3,'','…',' … ',18) AS excerpt "
            "FROM messages_fts JOIN messages m ON m.id=messages_fts.message_id "
            "LEFT JOIN folders f ON f.id=m.folder_id "
            "WHERE messages_fts MATCH ? ORDER BY bm25(messages_fts) LIMIT ?",
            (fts_query, payload.limit),
        ).fetchall()
        results = []
        for row in rows:
            results.append({
                "id": row["id"], "subject": row["subject"] or "(no subject)",
                "sender_name": row["sender_name"], "received_at": row["received_at"],
                "folder_name": row["display_name"], "folder_path": row["path"],
                "excerpt": row["excerpt"] or (row["body_text"] or ""),
            })
        return {"query": query, "results": results}
    except Exception as exc:
        raise HTTPException(status_code=422, detail="Could not search the local message index") from exc
    finally:
        db.close()

@app.get("/v1/messages/{message_id}")
def get_message(message_id: str, authorization: str | None = Header(default=None)):
    authorize(authorization)
    try:
        message_id = str(uuid.UUID(message_id))
    except ValueError as exc:
        raise HTTPException(status_code=404, detail="Message not found") from exc
    db = connect(default_database_path())
    try:
        row = db.execute(
            "SELECT m.id,m.subject,m.sender_name,m.sender_address,m.sent_at,m.received_at,m.body_text,m.body_html, "
            "f.display_name,f.path,a.source_name FROM messages m "
            "JOIN pst_archives a ON a.id=m.archive_id LEFT JOIN folders f ON f.id=m.folder_id WHERE m.id=?",
            (message_id,),
        ).fetchone()
        if row is None:
            raise HTTPException(status_code=404, detail="Message not found")
        attachments = db.execute(
            "SELECT filename,mime_type,byte_size FROM attachments WHERE message_id=? ORDER BY rowid",
            (message_id,),
        ).fetchall()
        return {
            "id": row["id"], "subject": row["subject"] or "(no subject)",
            "sender_name": row["sender_name"], "sender_address": row["sender_address"],
            "sent_at": row["sent_at"], "received_at": row["received_at"],
            "body_text": row["body_text"], "has_html_body": bool(row["body_html"]),
            "folder_name": row["display_name"], "folder_path": row["path"],
            "archive_name": row["source_name"],
            "attachments": [{"filename": item["filename"], "mime_type": item["mime_type"], "byte_size": item["byte_size"]} for item in attachments],
        }
    finally:
        db.close()
