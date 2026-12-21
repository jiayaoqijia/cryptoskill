# Contributing to Thamara MCP

Thank you for helping improve the public MCP manifests, zero-dependency SDKs, agent skills, and independent verification scripts.

## Repository Scope

This repository intentionally hosts **only public integration & verification assets**:
- MCP / Registry manifests (`server.json`, `mcp.json`, `glama.json`, `smithery.yaml`, `SKILL.md`)
- Zero-dependency client SDKs (`sdk/thamara.py`, `sdk/thamara.mjs`) and bot examples (`examples/`)
- External verification workflows & ledgers (`scripts/`, `oracle/`, `benchmarks/`, `broker/`)

**Never commit:**
- Private model weights or checkpoints (`*.pt`, `*.pth`, `*.onnx`, `*.safetensors`, `*.ckpt`)
- API keys, `.env` files, database files (`*.db`, `*.sqlite*`), or personal/broker account identifiers
- Edits to generated ledger files (`oracle/`, `benchmarks/`, `broker/`) — those are updated strictly by GitHub Actions bots to preserve hash-chain integrity.

## Local Development & Verification

Requires Python 3.9+ (zero third-party runtime dependencies for the SDK; `pytest` for tests):

```bash
pip install pytest
pytest -v tests/
```

## Pull Request Guidelines

1. Keep PRs focused and minimal.
2. Ensure all tests in `tests/` pass (CI also checks for forbidden binary weights).
3. Update `README.md`, `SKILL.md`, or `server.json` when changing client-facing tool interfaces.
4. For security issues, follow [SECURITY.md](./SECURITY.md) instead of opening a public PR or issue.
