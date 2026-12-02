# Initial SQLite ERD

```mermaid
erDiagram
  PST_ARCHIVES ||--o{ FOLDERS : contains
  PST_ARCHIVES ||--o{ MESSAGES : imports
  FOLDERS o|--o{ MESSAGES : stores
  MESSAGES ||--o{ ATTACHMENTS : has
  MESSAGES ||--o| MESSAGES_FTS : indexes
  PST_ARCHIVES { text id PK text source_name int source_size text source_sha256 text parser_id }
  FOLDERS { text id PK text archive_id FK text parent_id FK text display_name text path }
  MESSAGES { text id PK text archive_id FK text folder_id FK text source_key text content_sha256 text internet_message_id text subject text sender_address text body_text text body_html }
  ATTACHMENTS { text id PK text message_id FK text source_key text filename text mime_type int byte_size text sha256 text extracted_relative_path }
  MESSAGES_FTS { text message_id text subject text sender text body_text }
```

`source_key` is unique per archive for parser-level duplicate detection. `content_sha256` supports cross-archive duplicate analysis; `internet_message_id` is indexed but not unique. FTS5 currently has no synchronization triggers; add transactional updates and rebuild migration before search ships. Attachment paths must be relative to app-managed storage, never supplied paths from message metadata.
