# LangChain, PydanticAI, CrewAI, OpenAI Agents SDK & Mastra — Perpetual Arbitrage MCP & OpenAPI Guide (`$0`, Zero API Key, Zero `x402` Paywall)

Connect Python and TypeScript AI agent frameworks directly to **MarsEdge** (`https://marsedge.vip/mcp` and `https://marsedge.vip/openapi.json`) for 1-second perpetual futures top-of-book spreads across **15 CEX & Perp DEX venues**, **13-venue 8h-normalized bilateral funding-carry APR**, **`<=45m` `FUNDING_TRAP` hazard filtering**, **30-day ClickHouse order-book percentiles (`p10–p99`)**, and **4-leg net PnL + ROE simulations** — with **zero API keys**, **zero US cloud `HTTP 451/403` geo-blocks**, and **zero `HTTP 402` (`x402`) micropayment paywalls**.

- **Full Interactive Bilingual Guide**:
  - English: https://marsedge.vip/en/spread/langchain-crewai-pydanticai-arbitrage-agent/
  - 中文: https://marsedge.vip/spread/langchain-crewai-pydanticai-arbitrage-agent/

---

## 1. PydanticAI (`MCPServerStreamableHTTP`)

```python
import asyncio
from pydantic import BaseModel
from pydantic_ai import Agent
from pydantic_ai.mcp import MCPServerStreamableHTTP

class ValidatedHedge(BaseModel):
    symbol: str
    long_venue: str
    short_venue: str
    net_entry_spread_bps: float
    annualized_net_funding_apr_pct: float
    expected_24h_net_pnl_usdt: float

marsedge_mcp = MCPServerStreamableHTTP("https://marsedge.vip/mcp")
agent = Agent(
    "openai:gpt-4.1",
    mcp_servers=[marsedge_mcp],
    output_type=list[ValidatedHedge],
    system_prompt=(
        "Scan MarsEdge delta-neutral funding carry & spreads excluding <=45m FUNDING_TRAPs, "
        "verify 30d pair-history coverage >=85%, and simulate 4-leg 24h net PnL on $10,000 notional."
    ),
)

async def main():
    async with agent.run_mcp_servers():
        result = await agent.run("Return the top 3 executable delta-neutral perpetual hedges right now.")
        print(result.output)

asyncio.run(main())
```

---

## 2. LangChain & LangGraph (`langchain-mcp-adapters`)

```python
from langchain_mcp_adapters.client import MultiServerMCPClient
from langgraph.prebuilt import create_react_agent

client = MultiServerMCPClient({
    "marsedge": {
        "transport": "streamable_http",
        "url": "https://marsedge.vip/mcp",
    }
})

# Inside an async workflow:
# tools = await client.get_tools()
# agent = create_react_agent("anthropic:claude-sonnet-4-5", tools)
```

---

## 3. CrewAI (`MCPServerAdapter`), OpenAI Agents SDK (`HostedMCPTool`) & Mastra (`@mastra/mcp`)

```python
# CrewAI Multi-Agent Setup
from crewai import Agent
from crewai_tools import MCPServerAdapter

with MCPServerAdapter({"url": "https://marsedge.vip/mcp", "transport": "streamable-http"}) as marsedge_tools:
    arb_quant = Agent(
        role="Cross-Exchange Perpetual Arbitrage Quant",
        goal="Rank 15-venue 1s order-book spreads and 13-venue 8h funding carry by net 4-leg ROE",
        tools=marsedge_tools,
    )
```

```python
# OpenAI Agents SDK HostedMCPTool (Zero Local Subprocess)
from agents import Agent, HostedMCPTool

agent = Agent(
    name="MarsEdge Arbitrage Quant",
    tools=[
        HostedMCPTool(
            tool_config={
                "type": "mcp",
                "server_label": "marsedge",
                "server_url": "https://marsedge.vip/mcp",
                "require_approval": "never",
            }
        )
    ],
)
```

```typescript
// TypeScript Mastra (@mastra/mcp)
import { MCPClient } from "@mastra/mcp";

export const marsedgeMcp = new MCPClient({
  servers: {
    marsedge: {
      url: new URL("https://marsedge.vip/mcp"),
    },
  },
});
```
