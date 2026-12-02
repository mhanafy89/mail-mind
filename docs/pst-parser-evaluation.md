# PST parser evaluation (Phase 1)

## Decision

`PSTParser` remains the replaceable interface. The `LibPffParser` adapter now performs read-only archive inspection and returns only basic counts. The JSON fixture adapter still covers synthetic message mapping for tests. A valid synthetic Unicode PST with nested folders, three invented messages, and inert attachment data passes local macOS inspection. Message extraction and broader PST compatibility remain unverified.

## Candidates

| Candidate | Strengths | Windows x64 / Python 3.12 evidence | Decision |
|---|---|---|---|
| libpff + Python binding | Mature read-only forensic parser with broad PFF/PST/OST coverage | PyPI `libpff-python==20261030` lists CPython 3.12 wheels for macOS ARM64 and Windows x86-64. The macOS ARM64 wheel installed and read the generated synthetic PST locally. The Windows workflow now generates the same synthetic fixture, checks import, and runs the parser test, but has not yet run. | Selected for a bounded read-only inspection POC; message extraction remains gated on corpus tests. |
| readpst/libpst | Established conversion tooling and useful independent comparison | Windows distribution and Python integration not established in this review. | Possible test oracle, not selected for app. |
| Aspose.Email | Commercial .NET API and vendor-supported PST model | Windows support is documented by vendor; pricing and redistribution terms require review. | Commercial fallback if OSS coverage is inadequate. |
| Outlook automation/MAPI | May match Outlook behavior | Requires installed Outlook and profile; not standalone or reproducible. | Not suitable as core parser. |

## Evidence and limits

The valid generated synthetic PST and unchanged-file hash confirm the basic parser path on macOS ARM64. The `libpff-python` wheel is packaging evidence only for Windows. The Windows workflow has not yet run from this workspace; do not claim Windows compatibility until it succeeds and its synthetic fixture parser test passes.

Sources: [libyal/libpff](https://github.com/libyal/libpff), [libpff Python file API](https://github.com/libyal/libpff/blob/main/pypff/pypff_file.c), [libpff-python on PyPI](https://pypi.org/project/libpff-python/20261030/), [Aspose.Email overview](https://docs.aspose.com/email/net/product-overview/), [Microsoft MS-PST specification](https://learn.microsoft.com/en-us/openspecs/office_file_formats/ms-pst/141923d5-15ab-4ef1-a524-6dce75aae546).

## Required corpus gate

Test archive inspection, nested folders, metadata, Unicode, plain and HTML bodies, attachment metadata and extracted hashes, duplicate behavior, malformed-message recovery, and unchanged source hash before/after. Run on Windows x64 and macOS arm64 using synthetic test data only. Contain per-message errors when possible and fail closed for archive-level corruption. Never write to source PST or execute attachment content.
