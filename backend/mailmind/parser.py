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

    def iter_import_records(self, path: Path):
        """Yield folder and message records without extracting attachment bytes."""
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
        stage = "open"
        try:
            pst.open(str(path), mode="r")
            stage = "read archive records from"
            root = pst.get_root_folder()
            if root is None:
                raise ValueError("The PST archive has no readable root folder")

            def walk(folder, parent_path: list[str]):
                name_value = folder.get_name()
                name = str(name_value) if name_value else "Unnamed folder"
                current_path = [*parent_path, name]
                try:
                    source_key = str(folder.get_identifier())
                except Exception:
                    source_key = None
                yield {
                    "kind": "folder", "name": name, "path": current_path,
                    "parent_path": parent_path, "source_key": source_key,
                }
                message_count = folder.get_number_of_sub_messages()
                for index in range(message_count):
                    partial = False
                    message = folder.get_sub_message(index)
                    try:
                        identifier = message.get_identifier()
                    except Exception:
                        identifier = index
                        partial = True

                    def read_value(getter_name: str):
                        nonlocal partial
                        try:
                            return getattr(message, getter_name)()
                        except Exception:
                            partial = True
                            return None

                    subject = _as_text(read_value("get_subject"))
                    sender = _as_text(read_value("get_sender_name"))
                    received = _as_iso_time(read_value("get_delivery_time"))
                    sent = _as_iso_time(read_value("get_client_submit_time"))
                    body_text = _as_text(read_value("get_plain_text_body"))
                    body_html = _as_text(read_value("get_html_body"))
                    attachments = []
                    try:
                        attachment_count = message.get_number_of_attachments()
                    except Exception:
                        attachment_count = 0
                        partial = True
                    for attachment_index in range(attachment_count):
                        try:
                            attachment = message.get_attachment(attachment_index)
                            try:
                                filename = attachment.get_long_filename()
                            except Exception:
                                filename = None
                                partial = True
                            try:
                                byte_size = int(attachment.get_size())
                            except Exception:
                                byte_size = 0
                                partial = True
                            try:
                                attachment_identifier = str(attachment.get_identifier())
                            except Exception:
                                attachment_identifier = str(attachment_index)
                            attachments.append({
                                "source_key": attachment_identifier,
                                "filename": _as_text(filename),
                                "byte_size": max(0, byte_size),
                                "mime_type": None,
                            })
                        except Exception:
                            # Keep importing the message, but do not read bytes.
                            partial = True

                    yield {
                        "kind": "message", "path": current_path,
                        "source_key": f"{json.dumps(current_path, ensure_ascii=True, separators=(',', ':'))}:{identifier}:{index}",
                        "subject": subject, "sender_name": sender,
                        "sent_at": sent, "received_at": received,
                        "body_text": body_text, "body_html": body_html,
                        "attachments": attachments,
                        "import_status": "partial" if partial else "complete",
                    }

                for index in range(folder.get_number_of_sub_folders()):
                    yield from walk(folder.get_sub_folder(index), current_path)

            for index in range(root.get_number_of_sub_folders()):
                yield from walk(root.get_sub_folder(index), [])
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


def _as_text(value) -> str | None:
    if value is None:
        return None
    if isinstance(value, bytes):
        return value.decode("utf-8", errors="replace")
    return str(value)


def _as_iso_time(value) -> str | None:
    return value.isoformat(sep=" ", timespec="seconds") if value is not None else None
