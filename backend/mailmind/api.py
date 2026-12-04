from fastapi import FastAPI, Header, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from pathlib import Path
import os
import uuid
from .parser import LibPffParser, SyntheticJsonParser
from .importer import ImportBusyError, ImportManager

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
