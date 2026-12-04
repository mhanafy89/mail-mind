"""Replaceable PST adapter boundary. Synthetic JSON parser is test/demo only."""
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol
import json
import logging

logger = logging.getLogger(__name__)

def _pff_failure(stage: str, path: Path, exc: Exception) -> ValueError:
    logger.error("PST parser failed during %s (%s)", stage, type(exc).__name__)
    detail = " ".join(str(exc).replace(str(path), "<selected PST>").split())[:240]
    message = f"libpff could not {stage} the selected PST ({type(exc).__name__})"
    if detail:
        message += f": {detail}"
    message += ". The file may be unsupported, damaged, inaccessible, or not a PST."
    return ValueError(message)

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


class LibPffParser:
    """Read-only PST metadata inspection using libpff's pypff bindings.

    Browser results contain folder structure and a bounded list of message
    headers only. The adapter never reads message bodies or attachment bytes
    and never writes to the source archive.
    """

    parser_id = "libpff-pypff"

    def inspect(self, path: Path) -> dict:
        path = Path(path)
        if path.suffix.lower() != ".pst":
            raise ValueError("Choose a file with the .pst extension")
        try:
            info = path.stat()
        except OSError as exc:
            raise ValueError("The selected PST file cannot be accessed") from exc
        if not path.is_absolute() or not path.is_file():
            raise ValueError("The selected PST path must be an existing local file")

        try:
            import pypff
        except ImportError as exc:
            raise RuntimeError("PST inspection support is not installed for this platform") from exc

        pst = pypff.file()
        stage = "open"
        try:
            # pypff documents mode='r' as the default; pass it explicitly.
            pst.open(str(path), mode="r")
            stage = "read folder metadata from"
            root = pst.get_root_folder()
            if root is None:
                raise ValueError("The PST archive has no readable root folder")
            folders, messages = self._count_tree(root)
            return {
                "format": "PST",
                "size_bytes": info.st_size,
                "folder_count": folders,
                "message_count": messages,
            }
        except ValueError:
            raise
        except Exception as exc:
            raise _pff_failure(stage, path, exc) from exc
        finally:
            try:
                pst.close()
            except Exception:
                pass

    def browse(self, path: Path, folder_path: list[str], limit: int = 50) -> dict:
        path = Path(path)
        if path.suffix.lower() != ".pst":
            raise ValueError("Choose a file with the .pst extension")
        if not path.is_absolute() or not path.is_file():
            raise ValueError("The selected PST path must be an existing local file")
        try:
            import pypff
        except ImportError as exc:
            raise RuntimeError("PST inspection support is not installed for this platform") from exc

        pst = pypff.file()
        selected: dict | None = None
        stage = "open"
        try:
            pst.open(str(path), mode="r")
            stage = "read folder metadata from"
            root = pst.get_root_folder()
            if root is None:
                raise ValueError("The PST archive has no readable root folder")

            def build_node(folder, parent_path: list[str]) -> dict:
                name = folder.get_name() or "Unnamed folder"
                node_path = [*parent_path, str(name)]
                total = folder.get_number_of_sub_messages()
                if node_path == folder_path:
                    nonlocal selected
                    rows = []
                    for index in range(min(total, limit)):
                        try:
                            message = folder.get_sub_message(index)
                            received = message.get_delivery_time()
                            rows.append({
                                "index": index,
                                "subject": message.get_subject() or "(no subject)",
                                "sender_name": message.get_sender_name(),
                                "received": received.isoformat(sep=" ", timespec="seconds") if received else None,
                                "attachment_count": message.get_number_of_attachments(),
                            })
                        except Exception:
                            # One damaged message should not hide its siblings.
                            rows.append({
                                "index": index,
                                "subject": "Message metadata unavailable",
                                "sender_name": None,
                                "received": None,
                                "attachment_count": None,
                            })
                    selected = {
                        "folder_path": node_path,
                        "message_count": total,
                        "has_more": total > len(rows),
                        "messages": rows,
                    }

                children = [
                    build_node(folder.get_sub_folder(index), node_path)
                    for index in range(folder.get_number_of_sub_folders())
                ]
                return {"name": str(name), "path": node_path, "message_count": total, "children": children}

            tree = [
                build_node(root.get_sub_folder(index), [])
                for index in range(root.get_number_of_sub_folders())
            ]
            if not folder_path:
                total = root.get_number_of_sub_messages()
                rows = []
                for index in range(min(total, limit)):
                    try:
                        message = root.get_sub_message(index)
                        received = message.get_delivery_time()
                        rows.append({
                            "index": index,
                            "subject": message.get_subject() or "(no subject)",
                            "sender_name": message.get_sender_name(),
                            "received": received.isoformat(sep=" ", timespec="seconds") if received else None,
                            "attachment_count": message.get_number_of_attachments(),
                        })
                    except Exception:
                        rows.append({"index": index, "subject": "Message metadata unavailable", "sender_name": None, "received": None, "attachment_count": None})
                selected = {"folder_path": [], "message_count": total, "has_more": total > len(rows), "messages": rows}
            if selected is None:
                raise ValueError("The selected folder was not found in this PST")
            return {"folders": tree, "selected": selected}
        except ValueError:
            raise
        except Exception as exc:
            raise _pff_failure(stage, path, exc) from exc
        finally:
            try:
                pst.close()
            except Exception:
                pass

    @classmethod
    def _count_tree(cls, root) -> tuple[int, int]:
        folders = 0
        messages = 0
        pending = [root]
        while pending:
            folder = pending.pop()
            folders += 1
            messages += folder.get_number_of_sub_messages()
            pending.extend(
                folder.get_sub_folder(index)
                for index in range(folder.get_number_of_sub_folders())
            )
        # The root container is structural and is not shown as a user folder.
        return max(0, folders - 1), messages
