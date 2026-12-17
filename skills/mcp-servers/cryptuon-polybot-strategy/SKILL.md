---
name: polybot-strategy
description: Write, change and test a PolyBot trading strategy (a BaseStrategy subclass with scan and should_exit), register it, unit-test it offline and run it in shadow (paper) mode only. Use when creating or editing files in src/polybot/strategies/, or when a strategy misbehaves.
---

# Write a PolyBot strategy

> **Safety.** A new strategy must reach the executor only in shadow (paper) mode. Do not disable shadow mode, do not run the executor with a funded wallet, and do not put keys in code, tests or fixtures. Promoting a strategy to live is the user's decision and the user's command (`polybot strategy shadow <name> --disable`), after they have reviewed shadow results.

## Where things are

- `src/polybot/strategies/base.py`: `BaseStrategy` and `StrategyConfig` (`max_position_size`, `max_positions`). Read it before writing; the docs page can lag behind it.
- `src/polybot/strategies/<name>.py`: one file per strategy. `momentum.py` and `volume_spike.py` are compact examples of a typed config dataclass, per-market state and exit rules.
- `src/polybot/strategies/__init__.py`: `STRATEGY_REGISTRY`. A strategy that is not registered there is invisible to the CLI, the strategy runner and the MCP tools.
- `src/polybot/models/messages.py`: `PriceUpdate`, `Signal`, `SignalAction`. `src/polybot/models/position.py`: `Position`.

## Shape

```python
from dataclasses import dataclass

from polybot.models.messages import PriceUpdate, Signal, SignalAction
from polybot.models.position import Position
from polybot.strategies.base import BaseStrategy, StrategyConfig


@dataclass
class MyConfig(StrategyConfig):
    order_size: float = 20.0


class MyStrategy(BaseStrategy):
    name = "my_strategy"  # registry key; snake_case
    description = "One line on the edge it trades"

    def _get_config(self) -> StrategyConfig:
        return MyConfig()

    async def scan(self, update: PriceUpdate) -> list[Signal]:
        return []  # empty list when there is no opportunity

    async def should_exit(self, position: Position, update: PriceUpdate) -> bool:
        return False
```

Then add `"my_strategy": MyStrategy` to `STRATEGY_REGISTRY` and to `__all__`.

## Pitfalls (checked against the code)

- `PriceUpdate` has `market_id`, `token_id`, `bid`, `ask`, `mid`, `spread` and `timestamp` (milliseconds). It has **no volume field**, whatever older docs say.
- `Signal.size` is in **USD**; `Position.size` is in **shares**. Convert with the price; do not compare them directly.
- `Signal.confidence` must be within 0..1 (pydantic rejects other values). `action` is `SignalAction.BUY`, `SELL` or `CLOSE`.
- `Position.side` is `YES`/`NO` for live positions but `BUY`/`SELL` for shadow ones. Handle both in exit and PnL logic.
- `Position.unrealized_pnl` and `current_price` can be `None`; `cost_basis` is a property (`size * entry_price`). Guard divisions.
- `scan` runs on every price update: keep it cheap, keep per-market state in a dict on `self`, and rate-limit signals per market (see `signal_cooldown_sec` in `momentum.py`).
- `_on_start` / `_on_stop` are the hooks for loading models or clients. Do not open network connections in `__init__`; tests construct strategies directly.
- Polymarket prices are probabilities in 0..1 with a tick size; a target price outside the book will not fill.

## Test offline

Strategies can be constructed and called without the services, NNG or the network. Follow `tests/unit/strategies/test_exit_checks.py`: build a `PriceUpdate` and a `Position` by hand and `await strategy.scan(...)` / `should_exit(...)`.

```sh
uv sync --extra dev
mkdir -p data && AUTH_ENABLED=false POLYMARKET_PRIVATE_KEY= uv run pytest tests/unit/strategies -q
uv run ruff check src/ tests/ && uv run ruff format --check src/ tests/
```

Cover: no signal on a flat market, a signal on the condition you designed for, the cooldown, and each exit rule.

## Run it in shadow mode

The user starts the services (`polybot start`) in their own terminal. Then:

1. `polybot strategy enable my_strategy` (new strategies keep `shadow: true`), and `polybot strategy shadow my_strategy --enable` to be explicit.
2. Confirm with `polybot strategy list` or the MCP `get_strategies` tool that it shows `shadow: true`. If it does not, stop and tell the user.
3. Follow it with `get_positions`, `get_orders` and the user's dashboard (`get_strategy_logs`, `get_strategy_signals` and `get_strategy_performance` fail until [#74](https://github.com/cryptuon/polybot/issues/74) is fixed), and judge the result with the `polybot-review` skill.

The executor treats a strategy as shadow unless its stored config says `shadow = False` explicitly; keep it that way (`_is_shadow_mode` in `services/executor.py` must fail closed).
