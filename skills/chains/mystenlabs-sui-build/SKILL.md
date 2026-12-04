---
name: sui-build
description: >
  Builds, tests, and debugs Sui Move packages with the sui CLI: sui move build,
  sui move test, --build-env, code coverage, Move Analyzer for VS Code, and
  debugging tools. Use when the user asks how to build or compile Move code,
  write or run Move tests (`sui move test`), use test_scenario or unit_test
  assertions, measure coverage, fix build-environment errors, install or set
  up Move Analyzer, or debug/replay Sui transactions. For in-depth test
  writing, see the `move-unit-testing` skill.
---

# Building and Testing Sui Move Packages

If the Sui docs MCP server (`https://sui.mcp.kapa.ai`) is available, use it to verify details. Sources: docs.sui.io and move-book.com.

## Build

```bash
sui move build
```

This compiles the package and checks it. Fix any errors before proceeding. For the hello-world repo, run the command from `sui-stack-hello-world/move/hello-world`.

Dependencies resolve for the active CLI environment. `testnet` and `mainnet` are always defined; other networks (such as devnet or localnet) need a matching entry in the `[environments]` section of `Move.toml`. Devnet and localnet chain IDs change when the network resets; for those, prefer `sui client test-publish` or update the entry after a reset. To build for a specific environment, pass `--build-env` (`-e`). This also works with `sui move test`:

```bash
sui move build --build-env testnet
sui move test --build-env testnet
```

If the active environment (for example, devnet or localnet) matches no environment in the package, the build fails with "Could not determine the correct dependencies". Pass `--build-env testnet` (or another environment the package defines) to fix it.

## Test

Mark test functions with `#[test]`, then run:

```bash
sui move test
```

- **`sui::test_scenario`** handles multi-transaction, multi-sender test scenarios using `begin`, `next_tx`, and `end`.
- **`std::unit_test`** provides the assertion macros `assert_eq!` and `assert_ref_eq!`, plus `destroy` for discarding values in tests.

Coverage:

```bash
sui move test --coverage
sui move coverage source --module <name>
```

## Move Analyzer (VS Code)

Install the **Move** extension by Mysten Labs (`mysten.move`) from the VS Code Marketplace (`code --install-extension mysten.move`). The extension installs its bundled `move-analyzer` binary into `~/.sui/bin`, so no separate install is needed. It provides code completion, go-to-definition, inline diagnostics, and hover documentation, and activates for `.move` files and `Move.toml` workspaces.

To use a standalone binary instead (for example from `suiup install move-analyzer`, which installs to `~/.local/bin`), set the `move.server.path` setting to its path. Install the `sui` CLI for the extension's build, test and trace commands.

## Debugging

- **Move Trace Debugger** steps through execution traces and lets you inspect variables.
- **`sui replay`** re-executes a past onchain transaction locally and compares its effects.
- **`std::debug::print`** prints values during tests.
