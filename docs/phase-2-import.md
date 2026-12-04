# Phase 2: local archive import

MailMind can import a selected PST into a private SQLite database on the same device. The source PST is opened read-only. Import stores folder names and paths, message headers, text and HTML bodies, and attachment metadata (filename and size). It does not read or copy attachment contents.

## Local storage

- Windows: `%LOCALAPPDATA%\MailMind\mailmind.sqlite3`
- macOS: `~/Library/Application Support/MailMind/mailmind.sqlite3`
- Linux: `$XDG_DATA_HOME/MailMind/mailmind.sqlite3`, or `~/.local/share/MailMind/mailmind.sqlite3`

The database stores the selected PST's filename, byte size, and SHA-256 digest for duplicate detection. It does not store the PST's absolute path. Message text is indexed in the local FTS5 table for a later search feature.

## Import behavior

The desktop UI starts one background import at a time and polls its progress. Hashing and parsing read the source file without changing it. Imported records are written in one SQLite transaction, so an import that fails does not leave a partially committed archive. Selecting the same file content again reports that it was already imported.

The app searches imported subjects, senders, and plain-text bodies with the local FTS5 index. Search results open a read-only view with headers, plain-text body, and attachment metadata. Stored HTML bodies are not rendered. Progress is held in memory while the app is running; imported data persists in SQLite. If the app closes during an import, the SQLite transaction is rolled back and the user can restart the import.

Messages with fields the parser cannot read are retained with a partial-import status. This release does not extract attachments, deduplicate identical messages across separate PST files, or encrypt the local database.
