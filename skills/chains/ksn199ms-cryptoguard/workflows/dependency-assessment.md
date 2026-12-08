# Workflow: Cryptographic Dependency Assessment

**Load references:** [references/tool-integrations.md](../references/tool-integrations.md), [references/algorithm-reference.md](../references/algorithm-reference.md).

## 1. Objective
Identify third-party cryptographic libraries, version constraints, known CVEs, maintenance health, and PQC capability gaps.

## 2. Procedure
1. **Locate dependency manifests and lockfiles:**
   - Python: `pyproject.toml`, `requirements*.txt`, `poetry.lock`, `uv.lock`
   - JS/TS: `package.json`, `package-lock.json`, `yarn.lock`, `pnpm-lock.yaml`
   - Java: `pom.xml`, `build.gradle*`
   - Go: `go.mod`, `go.sum`
   - Rust: `Cargo.toml`, `Cargo.lock`
   - C/C++: `CMakeLists.txt`, `vcpkg.json`, `conanfile.*`, system `OpenSSL` headers
   - C#: `*.csproj`, `packages.lock.json`
   - PHP: `composer.json`, `composer.lock`
   - Ruby: `Gemfile`, `Gemfile.lock`
2. **Optional automated scanning (offline lockfile analysis):**
   - `osv-scanner scan source <repo_dir> --format json --output-file osv-results.json`
   - `syft scan dir:<repo_dir> -o cyclonedx-json=sbom.json`
3. **Cryptographic vetting checks:**
   - Flag abandoned/unmaintained libraries (e.g., `pycrypto` -> migrate to `cryptography`, `crypto-js` unmaintained/browser risks -> Web Crypto / `node:crypto`).
   - Check OpenSSL/BoringSSL/GnuTLS/BouncyCastle versions for known padding/side-channel CVEs and PQC (`OpenSSL >= 3.5.0`, `Go >= 1.24`).
   - Check license compatibility when recommending library replacements.

## 3. Output
Update `implementation_library` and `library_version` in the canonical inventory and log vulnerable/unmaintained libraries as findings with upgrade verification steps.
