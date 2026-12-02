import json
from pathlib import Path
import pytest
from fastapi.testclient import TestClient
from mailmind.api import app
from mailmind.database import connect
from mailmind.parser import SyntheticJsonParser

ROOT = Path(__file__).parent

def test_synthetic_parser_extracts_unicode_and_attachment_metadata():
    parsed = SyntheticJsonParser().messages(ROOT / "fixtures" / "synthetic-mailbox.json")
    assert parsed[0].body_text.endswith("Καλημέρα 世界")
    assert parsed[0].attachments[0].filename == "notes.txt"
    assert parsed[0].attachments[0].byte_size == 12

def test_parser_rejects_malformed_message(tmp_path):
    fixture = tmp_path / "bad.json"
    fixture.write_text(json.dumps({"messages": [{"attachments": [{"filename": "missing-size"}]}]}), encoding="utf-8")
    with pytest.raises(ValueError, match="Malformed synthetic message"):
        SyntheticJsonParser().messages(fixture)

def test_parser_rejects_invalid_fixture(tmp_path):
    fixture = tmp_path / "bad.json"
    fixture.write_text("{", encoding="utf-8")
    with pytest.raises(ValueError, match="Invalid synthetic fixture"):
        SyntheticJsonParser().inspect(fixture)

def test_sqlite_schema_has_fts5_and_foreign_keys():
    db = connect()
    names = {r[0] for r in db.execute("SELECT name FROM sqlite_master")}
    assert {"pst_archives", "folders", "messages", "attachments", "messages_fts"} <= names
    assert db.execute("PRAGMA foreign_keys").fetchone()[0] == 1

def test_message_source_key_is_unique_within_archive():
    db = connect()
    db.execute("INSERT INTO pst_archives(id, source_name, source_size, source_sha256, parser_id) VALUES ('a','synthetic',1,'h','fixture')")
    db.execute("INSERT INTO messages(id, archive_id, source_key, content_sha256) VALUES ('m1','a','source-1','h1')")
    with pytest.raises(Exception):
        db.execute("INSERT INTO messages(id, archive_id, source_key, content_sha256) VALUES ('m2','a','source-1','h2')")

def test_api_requires_local_bearer_token(monkeypatch):
    monkeypatch.setattr("mailmind.api.TOKEN", "test-secret")
    client = TestClient(app)
    assert client.get("/health").status_code == 200
    assert client.get("/v1/parser/demo").status_code == 401
    result = client.get("/v1/parser/demo", headers={"Authorization": "Bearer test-secret"})
    assert result.status_code == 200
    assert result.json()["messages"] == 1
