# Technical risk register

| Risk | Likelihood / impact | Mitigation / gate |
|---|---|---|
| PST native dependency fails or differs on Windows | Medium / High | Keep parser behind protocol; the Windows workflow checks import and bundles libpff, but a successful synthetic PST parse on Windows x64 is still required. |
| Malformed PST exploits parser or exhausts resources | Medium / High | Separate process, read-only source, time/memory caps, fuzz and malformed corpus. |
| HTML or attachment becomes active content | Medium / High | Sanitize rendered HTML; never execute attachments; inert extraction and path normalization. |
| Local API exposed to another process | Medium / High | Loopback and random token now; ephemeral port and Origin checks before release. |
| FTS diverges from messages | Medium / Medium | Add transactional FTS triggers and rebuild migration before search. |
| Duplicate logic collapses distinct mail | Medium / Medium | Preserve source IDs; hashes and Message-ID are evidence, not destructive uniqueness. |
| Large archives exhaust disk/RAM | Medium / High | Streaming, quotas, incremental transactions and resumable jobs. |
| AI/model telemetry leaks content | Low / High | Local Ollama only, no external content calls, no-egress tests. |
| Packaged service startup/shutdown race | Medium / Medium | Windows smoke test launches, probes, exits, and confirms child termination. |
| Supply-chain or license drift | Medium / Medium | Lock dependencies, pin actions by SHA, audit licenses and provenance for releases. |
