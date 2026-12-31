# Windows x64 build and signing preparation

ByotSales is released under GPL-3.0 as approved by the owner; bundled third-party components retain their respective licences. The workflow produces **unsigned** artifacts only. It does not publish releases, request signatures or access signing secrets.

## Hosted build

GitHub Actions workflow: .github/workflows/windows-build.yml.
A push to main, pull request to main, or manual dispatch runs on windows-2022. Actions are pinned to exact commit SHA values, checkout does not persist credentials, and the job has read-only repository access. No production DBs, reports, accounts, browser profiles or personal data are required. Fresh brand registry is empty.

1. scripts/fetch_runtime.py fetches the exact URLs and verifies the cryptographic digests in scripts/runtime-lock.json.
2. Python installer, embedded four MSI packages, Python executable and Node executable are checked for Windows Authenticode status Valid and expected official signer. Python's four MSIs are administratively extracted into a temporary folder, not installed into the runner's global system. No npm install hooks run. Pillow wheel and npm tarballs are verified and safely extracted. License notices and dependency lock accompany the runtime.
3. installer/windows-x64/Build.py builds the launcher, uninstaller, thin and offline installers using the Windows Framework compiler. ProductName is ByotSales for all four native executables, FileVersion 2.11.3.0. It embeds the exact SHA-256 of app and runtime ZIPs in the installers. Thin installer downloads only the version-pinned GitHub asset (or accepts the same verified ZIP alongside it).
4. scripts/smoke-windows.ps1 tests the actual installed artifacts in a temporary directory. It checks no preset brands, brand and SVG/JPG preview creation, file metadata, Desktop and Start menu shortcut targets, an unrelated running portable not blocking a fresh installation, preventing unsafe update/migration of an active target/source, graceful close of a responsive target, updates preserving DB and registry hashes, and rejecting tampered runtime.
5. The unsigned artifact bundle contains both installers, launcher and uninstaller (for separate signing review), runtime ZIP, SHA256SUMS.txt and manifest.json recording exact source commit, semantic version and hashes. A build's artifact relationship is traceable; this does not assert bit-for-bit independent reproducibility of native compiler output.

Local execution from the repository root on Windows, using a new empty work folder:
    python -B scripts/fetch_runtime.py --work C:\temp\byotsales-runtime
    python -B installer/windows-x64/Build.py --runtime-root C:\temp\byotsales-runtime --out C:\temp\byotsales-artifacts
    pwsh -File scripts/smoke-windows.ps1 -Artifacts C:\temp\byotsales-artifacts

## Code signing (not configured or claimed)

SignPath Foundation code-signing application/approval is a separate operation. The project must provide the GPL-3.0 license, public source repository and verifiable unsigned build provenance. The hosted workflow is designed to give an auditable artifact, but does not imply eligibility or acceptance by SignPath.

Before announcing signed executables, configure approved signing policies in the actual organisation and review the build provenance. The standalone launcher and uninstaller are embedded inside the installer app ZIP, so signing only the outer installer does not sign the nested files. A future approved signing workflow must sign the two inner executables first, rebuild/pin the app ZIP and embed it in the final two installer executables, then sign the outer installers. Recompute SHA256SUMS.txt and manifest.json from the actual signed outputs and verify each file with Get-AuthenticodeSignature, including installed nested executables. No private signing credentials belong in source or public artifacts. Do not represent any unsigned candidate as signed.

Windows installer v2.11.3 was released as unsigned after local build, Defender scan and isolated update tests. GitHub Actions independently completed the build and smoke tests successfully. It retains the same installation path and customer data; it requests normal shutdown only and keeps the Open button after updating. Do not represent unsigned executables as signed.

Signing review should accept only a protected main/release commit from this repository and the expected GitHub workflow, never an unsigned pull-request artifact; enforce that in the SignPath policy once accepted.
