# Orders, Swaps, and Order Lifecycle

## Placing limit orders

Limit orders require a BalanceManager with deposited funds. Prices and quantities must respect the pool's tick size and lot size.

### Maker order (POST_ONLY)

A `POST_ONLY` order guarantees the order rests on the book as a maker. If it would cross the spread and fill immediately, the transaction aborts with `EPOSTOrderCrossesOrderbook` and nothing is placed.

```typescript
import { OrderType, SelfMatchingOptions } from "@mysten/deepbook-v3";

const tx = new Transaction();
client.deepbook.deepBook.placeLimitOrder({
  poolKey: "DEEP_SUI",
  balanceManagerKey: "MANAGER_1",
  clientOrderId: "123",         // must be numeric string
  price: 0.03,                  // below market for a bid
  quantity: 100,                // in base asset units
  isBid: true,
  orderType: OrderType.POST_ONLY,
  selfMatchingOption: SelfMatchingOptions.CANCEL_TAKER,
})(tx);

await signAndExecute(tx);
```

### Taker order (NO_RESTRICTION)

A `NO_RESTRICTION` order fills what it can immediately and rests the remainder.

```typescript
const tx = new Transaction();
client.deepbook.deepBook.placeLimitOrder({
  poolKey: "DEEP_SUI",
  balanceManagerKey: "MANAGER_1",
  clientOrderId: "124",
  price: 0.05,                  // at or above market for a bid to cross
  quantity: 50,
  isBid: true,
  orderType: OrderType.NO_RESTRICTION,
})(tx);

await signAndExecute(tx);
```

### Order type options

| Type | Behavior |
|------|----------|
| `NO_RESTRICTION` | Fills what it can, rests the remainder |
| `POST_ONLY` | Must rest entirely — aborts (`EPOSTOrderCrossesOrderbook`) if it would cross |
| `IMMEDIATE_OR_CANCEL` | Fills what it can immediately, cancels the rest |
| `FILL_OR_KILL` | Must fill entirely or the whole order is rejected |

### Pool constraints

Each pool has minimum size, tick size, and lot size constraints. For example, DEEP/SUI has tick=0.00001, lot=1, minimum=10 DEEP. Orders that don't align are rejected.

## Placing market orders

Market orders fill against existing liquidity. On localnet/sandbox, the market maker has a ~15-second rebalance cycle where liquidity temporarily disappears. Use retry logic:

```typescript
const tx = new Transaction();
client.deepbook.deepBook.placeMarketOrder({
  poolKey: "DEEP_SUI",
  balanceManagerKey: "MANAGER_1",
  clientOrderId: "125",
  quantity: 10,
  isBid: true,
  selfMatchingOption: SelfMatchingOptions.CANCEL_TAKER,
})(tx);

// Retry pattern for sandbox market maker rebalance window
const maxRetries = 3;
for (let attempt = 0; attempt < maxRetries; attempt++) {
  try {
    await signAndExecute(tx);
    break;
  } catch (e) {
    if (attempt < maxRetries - 1) {
      await new Promise((r) => setTimeout(r, 5000));
    }
  }
}
```

Market order fills are proven by BalanceManager balance deltas, not just transaction digests.

## Swaps

Swaps operate directly on wallet `Coin` objects without a BalanceManager. They provide an AMM-like interface on top of the order book.

### Simple swap (no BalanceManager)

```typescript
const tx = new Transaction();
const [baseCoin, quoteCoin, deepCoin] = tx.add(
  client.deepbook.deepBook.swapExactQuoteForBase({
    poolKey: "DEEP_SUI",
    amount: 1,            // quote amount (SUI)
    deepAmount: 0.1,      // DEEP for fees (overestimate — unused is returned)
    minOut: 0,            // minimum base received
  })
);

// Transfer returned coins back to sender — unused coin results make the transaction fail (UnusedValueWithoutDrop)
tx.transferObjects([baseCoin, quoteCoin, deepCoin], keypair.toSuiAddress());
await signAndExecute(tx);
```

### Swap rules

- **Base to quote:** `base_in` must be positive; `quote_in` must be zero
- **Quote to base:** `quote_in` must be positive; `base_in` must be zero
- `deepAmount` (Move `deep_in`) pays the trading fee in DEEP — overestimating is safe since unused DEEP is returned. With `deepAmount: 0` the fee comes from the input token at a 25% premium
- Whitelisted pools (DEEP/SUI, DEEP/USDC) have 0% fees, so a swap there costs no fee in either DEEP or the input token

### Swap with BalanceManager

Swaps that draw from a BalanceManager use the `*WithManager` builders. They take the manager's `TradeCap`, `DepositCap` and `WithdrawCap` instead of a DEEP coin, pay the fee in DEEP from the manager's balance, and return two coins, base and quote:

```typescript
const tx = new Transaction();
const [baseCoin, quoteCoin] = tx.add(
  client.deepbook.deepBook.swapExactBaseForQuoteWithManager({
    poolKey: "DEEP_SUI",
    balanceManagerKey: "MANAGER_1",
    tradeCap: TRADE_CAP_ID,
    depositCap: DEPOSIT_CAP_ID,
    withdrawCap: WITHDRAW_CAP_ID,
    amount: 100,          // base amount
    minOut: 0,
  })
);

tx.transferObjects([baseCoin, quoteCoin], keypair.toSuiAddress());
await signAndExecute(tx);
```

### Simulating swaps

Use `getQuantityOut` to simulate a swap and determine the exact DEEP required for fees before executing:

```typescript
const result = await client.deepbook.getQuantityOut("DEEP_SUI", 100, 0); // (poolKey, baseQuantity, quoteQuantity)
```

## Querying the order book

### Order book depth

```typescript
const { bid_prices, bid_quantities, ask_prices, ask_quantities } =
  await client.deepbook.getLevel2TicksFromMid("DEEP_SUI", 100); // depth: number of ticks from mid
```

### Mid price calculation

Calculate mid price from the best bid and ask:

```typescript
const { bid_prices, ask_prices } =
  await client.deepbook.getLevel2TicksFromMid("DEEP_SUI", 1); // depth of 1 for best bid/ask

if (bid_prices.length > 0 && ask_prices.length > 0) {
  const bestBid = bid_prices[0];
  const bestAsk = ask_prices[0];
  const midPrice = (bestBid + bestAsk) / 2;
}
```

## Order management

### Querying open orders

```typescript
const orderIds = await client.deepbook.accountOpenOrders("DEEP_SUI", "MANAGER_1");
// string[] of order IDs
```

### Getting order details

```typescript
const details = await client.deepbook.getAccountOrderDetails("DEEP_SUI", "MANAGER_1");
// each: order_id, client_order_id, quantity, filled_quantity, fee_is_deep, status, expire_timestamp, ...
```

### Canceling orders

Cancel a specific order by ID:

```typescript
const tx = new Transaction();
client.deepbook.deepBook.cancelOrder("DEEP_SUI", "MANAGER_1", "123456")(tx);

await signAndExecute(tx);
```

Cancel all open orders:

```typescript
const tx = new Transaction();
client.deepbook.deepBook.cancelAllOrders("DEEP_SUI", "MANAGER_1")(tx);

await signAndExecute(tx);
```

A cancel returns the order's locked funds to the BalanceManager in the same transaction.

## Complete order lifecycle

A typical spot trading session follows this flow:

1. **Create or reuse BalanceManager** — see `client-setup.md`
2. **Deposit funds** — deposit base/quote assets and DEEP for fees
3. **Place orders** — limit or market orders against the pool
4. **Monitor orders** — query `accountOpenOrders()` or `getAccountOrderDetails()`
5. **Cancel if needed** — cancel resting orders to unlock funds
6. **Withdraw** — call `withdrawAllFromManager()` to move settled balances back to wallet

Fills move funds into settled balances within the BalanceManager. Settled balances are available for withdrawal or further trading.

## Self-matching behavior

| Option | Behavior |
|--------|----------|
| `SelfMatchingOptions.SELF_MATCHING_ALLOWED` (default) | Allows self-trades — taker fills against own resting orders |
| `SelfMatchingOptions.CANCEL_TAKER` | Aborts the transaction (`ESelfMatchingCancelTaker`) if the taker would match its own resting order |
| `SelfMatchingOptions.CANCEL_MAKER` | Cancels the resting maker order on self-match and keeps matching |

The SDK defaults to `SelfMatchingOptions.SELF_MATCHING_ALLOWED`. Set explicitly to avoid unintended self-fills when the same account has resting orders on both sides.
