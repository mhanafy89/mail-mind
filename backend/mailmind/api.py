from fastapi import FastAPI, Header, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pathlib import Path
import os
from .parser import SyntheticJsonParser

app = FastAPI(title="MailMind Local API", version="0.1.0", docs_url=None, redoc_url=None)
app.add_middleware(CORSMiddleware, allow_origins=["http://tauri.localhost", "https://tauri.localhost", "http://127.0.0.1:1420"], allow_methods=["GET"], allow_headers=["Authorization"], allow_credentials=False)
TOKEN = os.environ.get("MAILMIND_LOCAL_TOKEN", "development-only")
FIXTURE = Path(__file__).resolve().parents[2] / "tests" / "fixtures" / "synthetic-mailbox.json"
parser = SyntheticJsonParser()

def authorize(authorization: str | None):
    if authorization != f"Bearer {TOKEN}":
        raise HTTPException(status_code=401, detail="Unauthorized")

@app.get("/health")
def health():
    return {"status": "ok", "service": "mailmind-local"}

@app.get("/v1/parser/demo")
def parser_demo(authorization: str | None = Header(default=None)):
    authorize(authorization)
    try:
        return {"parser": parser.parser_id, "inspection": parser.inspect(FIXTURE), "folders": parser.folders(FIXTURE), "messages": len(parser.messages(FIXTURE))}
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
