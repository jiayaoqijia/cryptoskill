---
name: nirium-agentic-payments
description: >-
  Charge for an API per request on Stellar with x402, and pay for other
  x402 APIs with a spending limit. Scaffold a seller with nirium-cli,
  price each route with x402Serve() on your own server, check it with
  nirium doctor, and pay it from the terminal, from TypeScript or from an
  MCP client. Use when the user wants to sell an API, a dataset or a tool
  per call in USDC on Stellar, needs an app or an AI agent to pay an x402
  endpoint with a hard cap, gets an error from an x402 seller or buyer, or
  asks for Nirium's MCP server. Starts on testnet.
license: Apache-2.0
metadata:
  homepage: https://nirium.xyz
  repository: https://github.com/nirium-protocol/nirium
---

# Nirium: charge for your API, and pay for others, on Stellar

Two sides of x402, both open source and both on the user's own machine:

- **Sell:** `x402Serve()` is Express middleware. A request without payment gets a 402
  with the price. A paid one gets the data, and the USDC goes straight to the
  seller's account.
- **Buy:** `nirium pay` and `x402Fetch()` pay a 402 and return the response, with a
  limit per payment.

Nirium is not in that path. It does not host the API, hold the money or see the
requests. A facilitator (OpenZeppelin Channels by default) verifies and settles.

## Rules for the agent

1. **Stay on testnet.** It is the default everywhere below. Move to mainnet only when
   the user asks for it, and ask before each mainnet payment.
2. **Never print, log or commit a secret key.** Read it from an environment variable.
   The CLI has no flag for keys on purpose.
3. **Always set a limit when paying.** An agent pays what the 402 asks for, so the
   limit is what protects the user from a wrong or hostile price.
4. **A 402 does not prove that a seller works.** Say it works only after a payment
   settled and you have its transaction hash.
5. **The seller answers for their own compliance:** what they charge for, who receives
   the money, and the financial, tax and consumer rules where they operate.

## Sell: a paid API in one command

Needs Node.js 22.12 or later.

```bash
npx nirium-cli@latest create x402 --name my-paid-api
cd my-paid-api && npm install && npm install nirium@latest
```

Fill two values in `.env`:

| Variable | What it is |
|---|---|
| `STELLAR_PAY_TO` | The `G...` account that receives the money. It must exist and have a USDC trustline |
| `X402_FACILITATOR_API_KEY` | Free, one per network: [testnet](https://channels.openzeppelin.com/testnet/gen) or [mainnet](https://channels.openzeppelin.com/gen). A mainnet key returns 401 on testnet |

```bash
npm run dev     # prints the URL it charges on
```

## Sell: add it to an Express app you already have

```bash
npm install nirium @x402/express @x402/core @x402/stellar
```

```ts
import { x402Serve } from 'nirium';

app.use('/premium', x402Serve({
  payTo: process.env.STELLAR_PAY_TO!,
  facilitatorApiKey: process.env.X402_FACILITATOR_API_KEY!,
  network: 'stellar:testnet',                      // mainnet is 'stellar:pubnet'
  routes: {
    'GET /report': '$0.02',
    'POST /convert': { price: '$0.05', description: 'Convert a file' },
  },
}));

app.get('/premium/report', (_req, res) => res.json({ rows: [] }));
```

Only the routes listed in `routes` charge. Anything else under `/premium` is open.

- **Behind a proxy** (Fly, Railway, Render, nginx): add `app.set('trust proxy', 1)`, or
  the 402 says `http://` and clients may refuse it.
- **If a browser pays:** allow the header `PAYMENT-SIGNATURE` and expose
  `PAYMENT-REQUIRED` and `PAYMENT-RESPONSE` in CORS. Server-to-server clients do not need it.
- **Repeated payments and rate limits:** off by default. Pass `guard` with a shared
  store before taking real money
  ([how](https://github.com/nirium-protocol/nirium/tree/main/packages/sdk#replay-and-rate-limit-guard-optional)).
- **To be listed by the facilitator's x402 discovery:** add `input`, `inputSchema` or
  `output` to a route and install `@x402/extensions`.
- **Not using Express?** See the Next.js, FastAPI, Go and Rust projects in
  [examples/](https://github.com/nirium-protocol/nirium/tree/main/examples).

## Check a seller without paying

```bash
npx nirium-cli@latest doctor --seller https://api.example.com/premium/report
```

It reads the 402 and checks price, asset, network, `payTo`, the https URL and CORS. On
`localhost` the https check fails, which is expected.

## Buy: from the terminal

The buyer needs a Stellar account with USDC. For testnet: open
`https://friendbot.stellar.org?addr=G...` to fund it, add a USDC trustline and get USDC
from [Circle's faucet](https://faucet.circle.com).

```bash
NIRIUM_SECRET_KEY=S... npx nirium-cli@latest pay https://api.example.com/premium/report \
  --network stellar:testnet --max-amount 0.05 --json
```

Above `--max-amount` nothing is signed and the command exits 1. It exits 0 only if the
request after the payment succeeded.

## Buy: from TypeScript

```ts
import { Agent, X402SpendCapError } from 'nirium';

const agent = new Agent({ apiKey: '' });           // no Nirium key needed to pay
agent.initX402({
  secretKey: process.env.STELLAR_SECRET_KEY,       // on a server
  // signer: wallet,                               // in a browser: the wallet signs instead
  network: 'stellar:testnet',
  maxAmountPerPayment: '$0.05',                    // $1 if you leave it out
});

try {
  const res = await agent.x402Fetch('https://api.example.com/premium/report');
  console.log(await res.json());
} catch (e) {
  if (e instanceof X402SpendCapError) console.log('Too expensive, nothing was signed');
  else throw e;
}
```

For rules beyond a fixed limit (who can be paid, a daily budget, a human approval), pass
`policy`. It sees the exact payment before it is signed, and anything other than a valid
`ALLOW` signs nothing. It is experimental:
[docs](https://github.com/nirium-protocol/nirium/tree/main/packages/sdk#pre-sign-policy-hook-experimental),
[example with a daily budget](https://github.com/nirium-protocol/nirium/tree/main/examples/x402-policy-daily-budget).

## Nirium's MCP server

```json
{
  "mcpServers": {
    "nirium": {
      "command": "npx",
      "args": ["-y", "nirium-mcp"],
      "env": { "AGENT_API_URL": "https://nirium-agent.fly.dev" }
    }
  }
}
```

| Tool | What it does | Needs |
|---|---|---|
| `get_market_state` | XLM price, network fee, spread and rates | Nothing |
| `get_wallet_info` | Which wallet is set and which tools it can use | Nothing |
| `get_nodes`, `get_loop_status` | Status of Nirium's own node. The loop can be off, and that is normal | Nothing |
| `get_reporting_summary` | x402 receipts and anchors for a period | Nothing |
| `anchor_audit_record` | Anchors a hash or a small record, and can sign it | A key only to sign |
| `get_premium_market` | A paid request, to try x402 for real | $0.05 in USDC and `STELLAR_SECRET_KEY` |
| `check_x402_price` | Asks any x402 seller for its price, without paying | Nothing |
| `pay_x402_url` | Pays any x402 seller and returns the answer | `STELLAR_SECRET_KEY` and the limits below |

`check_x402_price` and `pay_x402_url` came in 0.11.0. Paying other sellers is off until the
user adds both limits, in USDC, to `env`: `NIRIUM_PAY_MAX_PER_PAYMENT` and
`NIRIUM_PAY_MAX_PER_DAY`. On mainnet `NIRIUM_PAY_ALLOWED_HOSTS` is required too. Ask the user
for these values, never choose or raise them yourself. If a payment is refused, tell the
user. If the result is `paid: "unknown"`, check the account before paying again.
[Details and what the limits do not cover](https://github.com/nirium-protocol/nirium/tree/main/packages/mcp#paying-any-x402-seller).

`get_mpp_market` (MPP) is experimental and can fail: use x402.
`anchor_audit_record` publishes to IPFS, so never pass it personal data.

## When something fails

| What you see | Why |
|---|---|
| `facilitatorApiKey is required` on start | The key is missing, and testnet needs one too |
| 503 that mentions the API key | Wrong key, or a key from the other network |
| The payment is rejected | The payer has no USDC, or `payTo` has no USDC trustline |
| `X402SpendCapError` or `exceeds --max-amount` | The price is above the limit. Nothing was signed |
| `410` from a Nirium endpoint | It was closed. Update `nirium-mcp` and do not offer it |

## What is true today

Nirium charges for its own market data with this same function. The payments it has
received on mainnet are tests by the team and by an integration partner, not customers
([first one, 9 July 2026](https://stellar.expert/explorer/public/tx/8a2487b8545e02324ced5d902fa350f0f5d8c2d5d2210272506a320b36d73170)).

`x402Serve()` sends Nirium nothing unless `NIRIUM_X402SERVE_TELEMETRY=true` is set
([what it sends](https://github.com/nirium-protocol/nirium/tree/main/packages/cli#charge-for-your-api-in-five-minutes)).

## Reference

- Record what a payment was for, or why one was refused: the
  [`nirium-receipts`](https://github.com/nirium-protocol/nirium/blob/main/skills/nirium-receipts/SKILL.md) skill
- Packages: [`nirium`](https://www.npmjs.com/package/nirium) ·
  [`nirium-cli`](https://www.npmjs.com/package/nirium-cli) ·
  [`nirium-mcp`](https://www.npmjs.com/package/nirium-mcp) ·
  [`nirium` for Python](https://pypi.org/project/nirium/)
- Source and examples: [github.com/nirium-protocol/nirium](https://github.com/nirium-protocol/nirium)
