# PST parser evaluation (Phase 1)

## Decision

No PST engine is wired in. `PSTParser` is a replaceable interface and the JSON fixture adapter demonstrates the contract only. It must not be described as PST support.

## Candidates

| Candidate | Strengths | Windows x64 / Python 3.12 evidence | Decision |
|---|---|---|---|
| libpff + Python binding | Mature read-only forensic parser with broad PFF/PST/OST coverage | libyal build guide describes Visual Studio and MinGW Windows builds. PyPI lists CPython 3.12 `win_amd64` wheel for package `libpff-python-windows`; actual behavior still needs runner validation. | Leading OSS candidate; gated on CI install/import and synthetic PST corpus. |
| readpst/libpst | Established conversion tooling and useful independent comparison | Windows distribution and Python integration not established in this review. | Possible test oracle, not selected for app. |
| Aspose.Email | Commercial .NET API and vendor-supported PST model | Windows support is documented by vendor; pricing and redistribution terms require review. | Commercial fallback if OSS coverage is inadequate. |
| Outlook automation/MAPI | May match Outlook behavior | Requires installed Outlook and profile; not standalone or reproducible. | Not suitable as core parser. |

## Evidence and limits

Windows build instructions plus a matching wheel are platform packaging evidence, not proof of PST correctness. Package names differ: do not assume PyPI `pypff` is the libyal binding. The Windows workflow is not yet run from this workspace. Do not claim Windows compatibility until runner evidence exists.

Sources: [libyal build guide](https://github.com/libyal/libpff/wiki/Building), [libpff-python-windows on PyPI](https://pypi.org/project/libpff-python-windows/), [Aspose.Email overview](https://docs.aspose.com/email/net/product-overview/), [Microsoft MS-PST specification](https://learn.microsoft.com/en-us/openspecs/office_file_formats/ms-pst/141923d5-15ab-4ef1-a524-6dce75aae546).

## Required corpus gate

Test archive inspection, nested folders, metadata, Unicode, plain and HTML bodies, attachment metadata and extracted hashes, duplicate behavior, malformed-message recovery, and unchanged source hash before/after. Run on Windows x64 and macOS arm64 using synthetic or licensed samples. Contain per-message errors when possible and fail closed for archive-level corruption. Never write to source PST or execute attachment content.
