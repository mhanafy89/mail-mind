import json
import sys
import types
from pathlib import Path
import pytest
from fastapi.testclient import TestClient
from mailmind.api import app
from mailmind.database import connect
from mailmind.parser import LibPffParser, SyntheticJsonParser

ROOT = Path(__file__).parent
SYNTHETIC_PST = ROOT / "fixtures" / "mailmind-synthetic.pst"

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
    assert client.get("/health").status_code == 401
    assert client.get("/health", headers={"Authorization": "Bearer test-secret"}).status_code == 200
    assert client.get("/v1/parser/demo").status_code == 401
    result = client.get("/v1/parser/demo", headers={"Authorization": "Bearer test-secret"})
    assert result.status_code == 200
    assert result.json()["messages"] == 1

def test_api_inspection_requires_token_and_returns_metadata_only(monkeypatch, tmp_path):
    archive = tmp_path / "synthetic.pst"
    archive.write_bytes(b"synthetic placeholder")
    monkeypatch.setattr("mailmind.api.TOKEN", "test-secret")
    monkeypatch.setattr("mailmind.api.pst_parser.inspect", lambda path: {
        "format": "PST", "size_bytes": archive.stat().st_size, "folder_count": 2, "message_count": 3
    })
    client = TestClient(app)
    assert client.post("/v1/archives/inspect", json={"path": str(archive)}).status_code == 401
    result = client.post("/v1/archives/inspect", json={"path": str(archive)}, headers={"Authorization": "Bearer test-secret"})
    assert result.status_code == 200
    assert result.json() == {"parser": "libpff-pypff", "inspection": {
        "format": "PST", "size_bytes": archive.stat().st_size, "folder_count": 2, "message_count": 3
    }}

def test_api_browse_requires_token_and_caps_requested_message_count(monkeypatch, tmp_path):
    archive = tmp_path / "synthetic.pst"
    archive.write_bytes(b"synthetic placeholder")
    calls = {}
    monkeypatch.setattr("mailmind.api.TOKEN", "test-secret")
    monkeypatch.setattr("mailmind.api.pst_parser.browse", lambda path, folder_path, limit: calls.update(path=path, folder_path=folder_path, limit=limit) or {
        "folders": [], "selected": {"folder_path": folder_path, "message_count": 0, "has_more": False, "messages": []}
    })
    client = TestClient(app)
    payload = {"path": str(archive), "folder_path": ["Inbox"], "limit": 50}
    assert client.post("/v1/archives/browse", json=payload).status_code == 401
    payload["limit"] = 500
    response = client.post("/v1/archives/browse", json=payload, headers={"Authorization": "Bearer test-secret"})
    assert response.status_code == 422
    payload["limit"] = 50
    response = client.post("/v1/archives/browse", json=payload, headers={"Authorization": "Bearer test-secret"})
    assert response.status_code == 200
    assert calls["folder_path"] == ["Inbox"]
    assert calls["limit"] == 50

def test_libpff_adapter_opens_read_only_and_only_counts_items(monkeypatch, tmp_path):
    archive = tmp_path / "synthetic.pst"
    original = b"synthetic test content, not a real archive"
    archive.write_bytes(original)

    class Folder:
        def __init__(self, children=(), count=0):
            self.children = children
            self.count = count
        def get_number_of_sub_messages(self): return self.count
        def get_number_of_sub_folders(self): return len(self.children)
        def get_sub_folder(self, index): return self.children[index]

    root = Folder([Folder([Folder(count=1)], count=2)])
    calls = {}
    class PffFile:
        def open(self, path, mode="ignored"):
            calls.update(path=path, mode=mode)
        def get_root_folder(self): return root
        def close(self): calls["closed"] = True

    monkeypatch.setitem(sys.modules, "pypff", types.SimpleNamespace(file=PffFile))
    result = LibPffParser().inspect(archive)
    assert calls == {"path": str(archive), "mode": "r", "closed": True}
    assert result == {"format": "PST", "size_bytes": len(original), "folder_count": 2, "message_count": 3}
    assert archive.read_bytes() == original

def test_libpff_adapter_rejects_non_pst_path(tmp_path):
    file = tmp_path / "synthetic.json"
    file.write_text("{}", encoding="utf-8")
    with pytest.raises(ValueError, match=".pst extension"):
        LibPffParser().inspect(file)

def test_libpff_rejects_malformed_synthetic_pst_without_modifying_it(tmp_path):
    archive = tmp_path / "malformed-synthetic.pst"
    original = b"MailMind synthetic invalid PST placeholder"
    archive.write_bytes(original)
    with pytest.raises(ValueError, match="libpff could not open the selected PST"):
        LibPffParser().inspect(archive)
    assert archive.read_bytes() == original

@pytest.mark.skipif(not SYNTHETIC_PST.is_file(), reason="generate the valid synthetic PST fixture first")
def test_libpff_inspects_generated_synthetic_pst_without_modifying_it():
    import hashlib

    before = hashlib.sha256(SYNTHETIC_PST.read_bytes()).hexdigest()
    result = LibPffParser().inspect(SYNTHETIC_PST)
    after = hashlib.sha256(SYNTHETIC_PST.read_bytes()).hexdigest()
    assert result["format"] == "PST"
    assert result["folder_count"] == 8  # includes the PST's built-in/system folders
    assert result["message_count"] == 3
    assert after == before

@pytest.mark.skipif(not SYNTHETIC_PST.is_file(), reason="generate the valid synthetic PST fixture first")
def test_libpff_browses_folder_and_metadata_only_without_modifying_it():
    import hashlib

    before = hashlib.sha256(SYNTHETIC_PST.read_bytes()).hexdigest()
    result = LibPffParser().browse(
        SYNTHETIC_PST,
        ["Top of Personal Folders", "Inbox"],
        limit=50,
    )
    after = hashlib.sha256(SYNTHETIC_PST.read_bytes()).hexdigest()

    assert result["selected"]["message_count"] == 1
    message = result["selected"]["messages"][0]
    assert message["subject"] == "Synthetic welcome message"
    assert message["sender_name"] == "Alice Example"
    assert message["attachment_count"] == 0
    assert not {"body", "body_text", "body_html", "attachments"} & message.keys()
    assert after == before

@pytest.mark.skipif(not SYNTHETIC_PST.is_file(), reason="generate the valid synthetic PST fixture first")
def test_libpff_browses_unicode_subfolder():
    result = LibPffParser().browse(
        SYNTHETIC_PST,
        ["Top of Personal Folders", "Inbox", "Unicode samples"],
    )
    assert result["selected"]["messages"][0]["subject"] == "Unicode test: café · Καλημέρα · 世界 · ☕"
