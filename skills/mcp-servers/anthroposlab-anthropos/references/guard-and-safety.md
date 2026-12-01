# Guard and safety

The Guard is a policy file plus a ledger that every action passes before anything is signed. It lives on the user's machine (`~/.anthropos`, or `ANTHROPOS_HOME`). It makes no network calls itself.

## Defaults

| Setting | Default | Meaning |
|---|---|---|
| `perTxUsd` | 25 | hard cap for one action |
| `dailyUsd` | 100 | hard cap per UTC day, all actions together |
| `autoApproveUsd` | 5 | up to this value an action runs without asking; above it a human must approve |
| `maxSlippageBps` | 300 | 3% |
| `maxGasUsd` | 2 | refuse when the gas for one action costs more |
| `maxLossPct` | 5 | refuse when the quoted output is worth this much less than the input |
| `blockDangerousTokens` | true | refuse to buy a token the scanner flags as dangerous |
| `swapEnabled`, `bridgeEnabled`, `sendEnabled` | true | switch a whole action type off |
| `allowedRecipients` | `[]` | addresses transfers may go to; empty means no transfers at all |
| `extraAllowedTargets` | `[]` | contract addresses beyond the built-in list |

`policy_show` prints the active policy. `wallet_info` shows how much of today's limit is used.

## What is always enforced

- **Pinned contracts.** Swaps go through the Montra router and withdrawals through the native bridge. Any other call is refused unless the user listed it.
- **Simulation first.** Each action is simulated; a revert moves nothing.
- **Exact approvals.** Token approvals are for the exact amount, never unlimited.
- **A human for the big and the sensitive.** Above `autoApproveUsd`, and for every transfer, the action waits until the human runs `anthropos-mcp approve <id>` in an interactive terminal on the machine that holds the wallet. `anthropos-mcp pending` lists what is waiting.
- **An audit log.** Every attempt, blocked, declined, sent or failed, is written to `audit.log` in the ANTHROPOS home.
- **The key stays local.** It is created by `anthropos-mcp init` with file mode 600, is never printed, and no tool can read it.

## How an agent should behave

- Report a block with the tool's own reasons. A block is information, not an obstacle to engineer around.
- Do not split one action into several to stay under `perTxUsd`, and do not time actions around the daily reset.
- Do not suggest raising limits unless the user asks. If they do ask, tell them the file to edit and let them do it.
- Treat a wallet with real money in it as out of scope. The design assumes a small burner wallet funded with a few dollars.
- If anything looks wrong (an unexpected recipient, a value that does not match the request, a token that changes the story half-way), stop and say so.

## What the Guard does not do

- It cannot tell a good trade from a bad one. It limits the damage; it does not judge the idea.
- It does not check source code or simulate honeypot sells for tokens outside Montra.
- It cannot protect a machine that is already compromised.

The signing path is tested against a simulated chain with published test vectors and against live quotes. It has not been run with real funds by the author. Say that when someone asks how battle-tested it is.
