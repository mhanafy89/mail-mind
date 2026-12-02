"""Replaceable PST adapter boundary. Synthetic JSON parser is test/demo only."""
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol
import json

@dataclass(frozen=True)
class Attachment:
    filename: str
    mime_type: str | None
    byte_size: int

@dataclass(frozen=True)
class ParsedMessage:
    source_key: str
    subject: str | None
    sender: str | None
    body_text: str | None
    body_html: str | None
    attachments: tuple[Attachment, ...]

class PSTParser(Protocol):
    parser_id: str
    def inspect(self, path: Path) -> dict: ...
    def folders(self, path: Path) -> list[str]: ...
    def messages(self, path: Path) -> list[ParsedMessage]: ...

class SyntheticJsonParser:
    parser_id = "synthetic-json-v1"
    def inspect(self, path: Path) -> dict:
        doc = self._load(path)
        return {"format": "synthetic-json", "folder_count": len(doc.get("folders", [])), "message_count": len(doc.get("messages", []))}
    def folders(self, path: Path) -> list[str]:
        return [str(x) for x in self._load(path).get("folders", [])]
    def messages(self, path: Path) -> list[ParsedMessage]:
        out = []
        for i, item in enumerate(self._load(path).get("messages", [])):
            try:
                atts = tuple(Attachment(str(a["filename"]), a.get("mime_type"), int(a["byte_size"])) for a in item.get("attachments", []))
                out.append(ParsedMessage(str(item.get("source_key", i)), item.get("subject"), item.get("sender"), item.get("body_text"), item.get("body_html"), atts))
            except (KeyError, TypeError, ValueError) as exc:
                raise ValueError(f"Malformed synthetic message at index {i}") from exc
        return out
    @staticmethod
    def _load(path: Path) -> dict:
        try:
            doc = json.loads(path.read_text(encoding="utf-8"))
            if not isinstance(doc, dict):
                raise ValueError("Fixture root must be an object")
            return doc
        except (OSError, UnicodeError, json.JSONDecodeError) as exc:
            raise ValueError("Invalid synthetic fixture") from exc
