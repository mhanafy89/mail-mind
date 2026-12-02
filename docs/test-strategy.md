# Test strategy

Phase 1 automated checks cover synthetic JSON folder and metadata mapping, Unicode, plain/HTML body fields, attachment metadata, malformed fixture errors, SQLite FTS5 and foreign keys, API authentication, and the parser adapter's read-only/count-only contract. A temporary malformed synthetic `.pst` was rejected locally without changing its bytes.

Next parser gate: generate a valid synthetic PST or use a legally distributable synthetic corpus; verify folder/message counts on macOS arm64 and Windows x64. Then assert nested folders, Unicode, body types, attachment metadata and hashes, duplicate handling, malformed object recovery, and unchanged source hash before/after. Never use personal PSTs in CI.

Security/performance follow-up: isolate native parsing in a subprocess with resource caps; fuzz malformed PST structures; test no network egress during import and inference, path traversal names, oversized attachments, HTML script payloads, and interrupted imports. Attachment extraction must remain inert and hash-verified. These are future gates, not completed tests.
