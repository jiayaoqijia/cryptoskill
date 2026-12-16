# Commands

Canonical command surface:

- Bootstrap repo install: `./scripts/eth2qs.sh bootstrap --non-interactive`
- Configure scripts: `./scripts/eth2qs.sh configure --non-interactive`
- Detect the next safe install step: `./scripts/eth2qs.sh plan --json`
- List supported clients and tested presets: `./scripts/eth2qs.sh client-options --json`
- Preview/apply the next safe step: `./scripts/eth2qs.sh ensure` or `./scripts/eth2qs.sh ensure --apply --confirm`
- Run Phase 1 hardening: `sudo ./scripts/eth2qs.sh phase1`
- Run Phase 2 install: `./scripts/eth2qs.sh phase2 --execution=geth --consensus=prysm --mev=mev-boost`
- Run explicit Monad install: `./scripts/eth2qs.sh monad-install`
- List active validators on the current node: `./scripts/eth2qs.sh validators --json`
- Filter validators by balance / withdrawal type / status: `./scripts/eth2qs.sh validators --json --min-balance 32 --withdrawal-type 0x01 --status active_ongoing` (withdrawal-type: 0x00 BLS / 0x01 execution / 0x02 compounding)
- Read-only validator listing for agents (MCP): tool `eth2qs_validators(min_balance, max_balance, withdrawal_type, status)`
- Deploy validators + generate keys/deposit data (0x01 or 0x02): `./scripts/eth2qs.sh validator-deploy --num-validators 1 --withdrawal-type 0x02 --amount 64 --withdrawal-address 0xYourAddr --import-keys` (set keystore password via `ETHQS_KEYSTORE_PASSWORD`; `--amount` 32-2048 ETH for 0x02 only; `--import-keys` prints the client-specific import command, and the deposit data path/instructions are always printed; no auto-submit)
- Focused exit checklist / client-specific voluntary exit flow: `./scripts/eth2qs.sh validator-exit`
- Preview, generate, or submit BLS-to-execution changes for 0x00 validators: `./scripts/eth2qs.sh validator-withdrawal-changes --dry-run --generate --submit --yes`
- Focused 0x02 compounding validator creation flow: `./scripts/eth2qs.sh validator-create-0x02`
- Combined validator menu (list / exit / consolidate): `./scripts/eth2qs.sh validator-manage [--exit|--consolidate]`; use `validator-withdrawal-changes` for credential changes
- Agent preview of a funds-affecting validator op (MCP, returns the CLI command, never executes): tool `eth2qs_validator_op_preview(operation)` where operation is exit|withdrawal-change|consolidate|create-0x02|deploy
- Health/status: `./scripts/eth2qs.sh doctor --json`
- Monitoring/triage: `./scripts/eth2qs.sh stats --json`
- Structured service debug: `./scripts/eth2qs.sh debug --json --service cl`
- Update freshness / repo drift: `./scripts/eth2qs.sh update-check --json`
- Compact monitor summary: `./scripts/eth2qs.sh monitor export --json`
- Save a monitor snapshot: `./scripts/eth2qs.sh monitor snapshot --json`
- Review recent monitor history: `./scripts/eth2qs.sh monitor history --json --limit 5`
- Smart repair preview/apply: `./scripts/eth2qs.sh repair` or `./scripts/eth2qs.sh repair --apply --confirm`
- Human-readable status: `./scripts/eth2qs.sh status`
- Start services: `./scripts/eth2qs.sh start`
- Stop services: `./scripts/eth2qs.sh stop`
- Restart services: `./scripts/eth2qs.sh restart` or `./scripts/eth2qs.sh restart --smart`
- Service/system stats: `./scripts/eth2qs.sh stats`
- View logs: `./scripts/eth2qs.sh logs --run2 -n 200`
- Clean default data dirs only: `./scripts/eth2qs.sh clean-data --dry-run`
- Confirm cleanup after review: `./scripts/eth2qs.sh clean-data --confirm`
- Host cleanup for stale root-managed installs: `sudo ./scripts/eth2qs.sh cleanup-host --dry-run`
- Confirm host cleanup after review: `sudo ./scripts/eth2qs.sh cleanup-host --confirm`
- Update installed components: `./scripts/eth2qs.sh update-all`

Prefer these commands over direct utility-script paths unless a task specifically needs the lower-level script.
