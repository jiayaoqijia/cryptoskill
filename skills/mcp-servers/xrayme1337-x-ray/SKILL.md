---
name: x-ray
description: Answer questions about crypto and Web3 companies, protocols, tokens, exchanges, funds, DAOs and blockchains with live X-RAY data and the source of every fact. Use when the user asks who controls or can upgrade a protocol or a token, whether an exchange or a company is licensed, registered or sanctioned, whether a crypto address is on a sanctions list, where a project's money sits, who it is tied to, what changed in crypto this week, which unlocks and votes are coming, or wants due diligence, a comparison, a regulator's list, or the state of a chain, a sector or a narrative.
---

# X-RAY: crypto and Web3 research with sources

X-RAY (x-ray.me) is the live map of Web3. Its **players** are companies, protocols, exchanges, funds, chains and DAOs. Each carries parameters, relations and moves, read from the chains, the public registers and the sources' own change logs. A **turn** is seven days. Players sit in **scopes** (the market, a chain, a sector) and in **narratives** (memecoins, AI agents, RWA, restaking, perp DEXs).

The tools come from the X-RAY MCP server (`https://mcp.x-ray.me`, OAuth sign-in) and are read-only. `search_entities`, `get_turn` and `get_actor_status` answer at once; the others ask the user to sign in to X-RAY the first time, so call them whenever the question needs them. A new account gets full answers for its first week, then previews: lists cut to 3 rows, numbers held back, `paywalled: true`. When an answer carries `notice`, pass it on in one line; when it is a preview, say that the numbers are held back and link https://x-ray.me/pricing. Never guess a number that is held back.

## Resolve names first

Names are ambiguous (Jupiter the DEX, Jupiter the fund). Start with `search_entities(q)` to get slugs: it takes a name, an old name, a ticker, a link or a contract address. A merged or renamed slug answers as the player that holds it now, and an unknown one returns the closest names.

## What no source states is not read

An empty block means X-RAY has not read it, not that the answer is "none". Say "not read" and never turn a missing value into zero, safe or unlisted. Every fact names its source: keep that credit and the answer's `source` link.

## Recipes

### What changed this week
1. `get_turn()` for the strongest shifts of the turn against the one before, each with its numbers (`to` = a past turn's last day).
2. `get_radar()` for the moves the sources' change logs recorded: a token key handed over, a licence granted or withdrawn, a sanction, an L2 stage, a listing. `scope` and `slug` narrow it to a chain, a sector or one player.
3. `get_calendar()` for what is ahead: token unlocks and the DAO votes that close.
Lead with the shift, give its numbers, name the source. A week in which a source was not read is a gap, not a calm week.

### Is this company licensed, is this address sanctioned
1. `check_license(q)` with a name, a website, an LEI or a registration number: ESMA's MiCA file and the registers of Korea's FIU and Japan's FSA at once, also for a company X-RAY does not track. It says what each register states, since when, and how the entry matched.
2. `check_address(address)`: whether OFAC's sanctions list publishes the address and, for a token contract X-RAY reads, whether its code can be changed, who holds the keys and with what delay.
3. `get_actor_status(slug)` for a player's whole record: MiCA, OFAC, SEC filings, Japan, Korea, UK Companies House, legal entities.
No match is no verdict: a register that names no entry is neither a clearance nor a finding, and other states keep lists of their own. Say which list was read and on which date.

### Due diligence on one player
1. `search_entities` for the slug, then `get_due_diligence(slug)`: the whole check in one answer. `warnings` comes first, each with the section it stands in and its source; then `profile` (what it is, where it is based, its numbers), `control`, `capital`, `status` (licences, registers, sanctions, filings, legal entities and the regulators' events that name it), `relations`, `funding`, `hacks` (with the bug bounty) and `moves` of 90 days with the unlocks and votes ahead.
2. For one question alone the narrower tools are shorter. `get_actor_control(slug)`: who holds the token's upgrade and owner keys (one wallet, a multisig, a timelock, renounced), the DAO's quorum, threshold, voting period and timelock, multisig signers, an L2's upgrade keys. `get_actor_capital(slug)`: treasury and wallets, lending markets, liquidity pools, holders and their concentration, traded volume and open interest. `get_actor_status(slug)`: licences, sanctions, filings, registers, legal entities and parents. `get_actor_relations(slug)`: investors, parents and subsidiaries, key holders, dependencies, the venues that list it. `get_actor_moves(slug)`: what it did and what was done to it over 90 days. `get_actor(slug, tab)`: the card and every tab, page by page.
Report who can change the rules and how fast, where the money sits, which state has a say, and what moved lately. A block that says fog was not read, and an answer without warnings is no clearance: X-RAY gives no rating. One wallet holding a key is a fact about the contract, not an accusation: say what the chain shows and what it does not.

### A register in full
`get_register()` lists every list X-RAY keeps with its size and date. `get_register(key)` returns one in full with its source's credit: MiCA service providers, token issuers and white papers, Korea's and Japan's exchanges, OFAC's crypto entities, SEC filers, token and L2 upgrade keys, DAO governors and treasuries, DeFi exploits, stablecoins, new and gone exchange listings, funding rounds and more. `cut` keeps one home state, chain, venue or year (`key: "mica-casps", cut: "germany"`), `q` the rows that contain a text, `offset` the next page.

### An exchange's listings
`get_venue_listings(slug)` for Binance, Upbit and Hyperliquid: markets, new and gone ones in 30 days, warnings and halts, the top markets by volume, each with the player whose token it carries.

### Compare players, chains or sectors
`compare(items, range)` takes up to 4 items such as `actor:aave`, `chain:solana`, `sector:dex`, `narrative:memecoins`. State the dimension where they differ most, not every number. Add `get_actor_control` for each player when the question is about risk.

### State of a chain, a sector or the market
`list_scopes(index)` for slugs, `get_scope(type, slug)` for the overview and its tabs, `get_scope_metrics(type, slug, metrics, days)` for daily series, `list_actors(chain, sector, country, sort)` for the players, `list_recent_events(chain, sector, kinds)` for the feed, `get_board()` for the 50 most active players with their capital, links and risk flags.

### Narratives and the landscape
`list_narratives()` for the heat ranking, `get_narrative(slug, tab)` for members, movers and news, `get_landscape(section)` for the market regime, regulation, capital and security, `list_landscape_events(kind, jurisdiction)` for market-wide events, `get_landscape_brief()` for the weekly briefs with numbered sources: quote a brief with its sources rather than re-summarising raw events.

### One player's events and series
`get_company_events(actor, kinds, since)` for the dated feed (rounds, hacks, listings, governance, releases) and `get_company_metrics(actor, metrics, days)` for daily series (TVL, market cap, token price, commits).

### Hiring
`search_vacancies`, `get_vacancy(id)`, `hiring_stats(group_by)` and `salary_stats(group_by)` answer who hires, for what and at what pay.

## Conventions
- Slugs come from `search_entities`; never invent them.
- Feeds open on what has happened, newest first; what is only announced or scheduled comes from `get_calendar` or apart as `scheduled`.
- List tools page with `cursor` (`get_register` with `offset`); ask for more only when the user needs the full list.
- Dates are ISO, money is USD. An exchange's custodial assets are not TVL. Borrowed money is not money raised: a debt round is marked.
- X-RAY states what its sources record. It gives no price forecast and no trading or investment advice, and it never holds funds or signs transactions.
