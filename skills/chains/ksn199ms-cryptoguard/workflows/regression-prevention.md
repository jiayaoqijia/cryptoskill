# Workflow: CI/CD Regression Prevention

**Load references:** [integrations/github-actions.md](../integrations/github-actions.md), [references/tool-integrations.md](../references/tool-integrations.md).

## 1. Objective
Prevent re-introduction of deprecated algorithms, unsafe cipher modes, disabled certificate checks, and secret leaks after remediation.

## 2. Recommended Controls
1. **Skill & schema self-checks (mandatory for skill repo):**
   - Run `python scripts/validate_skill.py --root .`
   - Run `python -m unittest discover -s tests -v`
2. **Static pattern guard (optional Semgrep CE CI step):**
   - Run `semgrep scan --config rules/ --sarif --sarif-output crypto-findings.sarif` on pull requests touching cryptographic or TLS files.
3. **Dependency & SBOM/CBOM tracking (optional CI step):**
   - Run `osv-scanner` or `syft` + `generate_cbom.py` on release builds to detect unapproved cryptographic libraries or new CVEs.
4. **Secret-leak guard:**
   - Ensure pre-commit / CI checks fail if private keys or unredacted credentials appear in commits or report artifacts.
5. **Standards review cadence:**
   - Periodically re-check NIST CSRC errata/revisions (SP 800-131A Rev. 3, SP 800-57 Rev. 6, SP 800-52 Rev. 3) and IETF RFC errata before updating rules.

## 3. Safety Boundary
CI workflows MUST report findings and fail PR checks rather than auto-merging security patches or auto-deploying keys/configurations.
