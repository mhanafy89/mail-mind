# Test strategy

Phase 1 automated checks cover synthetic folder and metadata mapping, Unicode, plain/HTML body fields, attachment metadata, malformed fixture errors, SQLite FTS5 and foreign keys, API authentication, and Windows build on a Windows x64 runner.

Next parser gate: generated synthetic PSTs or legally distributable test corpora; assert inspection, nested folders, Unicode, body types, attachment metadata and hashes, duplicate handling, malformed object recovery, and unchanged source hash before/after. Run on macOS arm64 and Windows x64; never use personal PSTs in CI.

Security/performance follow-up: fuzz malformed PST structures in a subprocess with resource caps; test no network egress during import and inference, path traversal names, oversized attachments, HTML script payloads, and interrupted imports. Attachment extraction must remain inert and hash-verified. This phase has no PST engine, so these are gates rather than completed tests.
