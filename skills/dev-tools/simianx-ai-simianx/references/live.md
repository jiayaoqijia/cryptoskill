# Live analysis session

A live session puts the four live agents (indicator, intelligence, fundamental, decision) on one symbol and one
timeframe and runs them **at every candle close, for as long as you stay connected** (a US stock: at set times in
market hours, not at the candle close; `next_run` says when): the same engine as the live analysis room on the website. Each agent's result and each decision reach you the moment they land, as updates with
a `say` sentence; a `next_run` update tells you when the next analysis is. When the user asks for a symbol to be
watched live ("watch BTC on the 15m", "keep analysing NVDA", "盯着 BTC"), this is what you start; if the symbol or the
timeframe is unclear, ask first. No position is opened: the decision is analysis, which you
relay in full.

An autopilot is the same engine running server side without you (`references/autopilots.md`); a quick read is one pass
(`references/quick.md`).

## Start

`POST /v1/live/sessions` (scope `analysis:run`, metered per analysis like the website)

```json
{"asset": "crypto", "symbol": "BTC",
 "agents": ["indicator", "intelligence", "fundamental", "decision"], "language": "en"}
```

```json
{"code": 201, "notify": "Session created. Connect ws_url now and relay every frame …",
 "data": {"session": {"id": "<uuid>", "status": "waiting", "asset": "crypto", "symbol": "BTC", "timeframe": "15m",
                      "agents": [...], "models": {...}, "created_at": "…"},
          "ws_url": "wss://service.simianx.ai/ws/live/?pair_id=<uuid>&session_id=<uuid>&timeframe=15m",
          "updates_url": "/v1/updates?wait=30", "cursor": 0,
          "next_step": "Connect ws_url with the bearer header and stay connected; relay each frame …"}}
```

- `asset`, `symbol`, `timeframe`, `models`, `agents`, `language`: as for a quick read (models and timeframe default to the saved setup).
- `status` is `waiting` until the socket connects, `running` while it is connected (or within the grace window),
  `ended` afterwards (`ended_reason`: `stopped`, `agent_left`, `error`).
- `PATCH /v1/live/sessions/{id}` `{"models": {"decision": "<id>"}}` switches models while it runs (paid plans; the next
  analysis uses them; the saved setup in `GET /v1/settings` stays as it is).
- `GET /v1/live/sessions` lists the key's sessions (`?status=running`), `GET /v1/live/sessions/{id}` one of them,
  `DELETE /v1/live/sessions/{id}` (on request) stops it (also stops the analysis; the socket receives `session_end`).
  In `GET`, `PATCH` and `DELETE /v1/live/sessions/{id}`, `{id}` is the live session's `id` or the `session_id` in its
  `ws_url`. An autopilot's `session_id` is not a live session: there the answer is 404 with `data.autopilot_id` and
  `data.url`; read it with `GET /v1/autopilots/{id}`.

## Connect

Open `ws_url` with the same key the session was created with:

```
Authorization: Bearer simx_live_…        (header; no Origin header is needed for a key)
X-SimianX-Skill: 1.0.23
```

A reconnect needs no cursor: the session's unacked frames come first (`data.replay: true`). Every frame is JSON:

```json
{"id": 912, "kind": "decision", "notify_user": true,
 "say": "Decision on BTC (15m): open long. Entry 61000–61200, stop 60200, target 63000, confidence 7/10. …",
 "ask": null,
 "data": {"action": "open", "side": "long", "entry_low": 61000, "entry_high": 61200, "stop": 60200, "target": 63000,
          "confidence": 7, "invalidation": "…", "timeframe": "15m", "expires_at": "…", "market": "crypto", "symbol": "BTC"},
 "next_run_at": "2026-10-23T01:15:00Z", "cursor": 912, "ts": "2026-10-23T01:00:04Z"}
```

| field | meaning |
|---|---|
| `id` / `cursor` | the update id; what you ack and what you reconnect from |
| `kind` | `session_start`, `fundamental_done`, `indicator_done`, `intelligence_done`, `decision`, `next_run`, `session_end`, `heartbeat`, `tick` |
| `notify_user` | `true`: tell the user. `heartbeat` and `tick` are `false`: ignore them |
| `say` | the sentence to relay, in the request language |
| `ask` | a question for the user when there is one (a high-value news item offers a quick read); empty otherwise |
| `data` | the structured fields (`references/developers.md`) |
| `next_run_at` | when the next analysis runs: say it in the user's time zone |

Acknowledge what you relayed by sending a frame back: `{"ack": 912}` (the server answers with a frame of kind `ack`,
`data.acked` = rows acked). Acked ids are never resent, on the socket or through `/v1/updates`; the same rows also
sit in `/v1/updates` until acked, so a cut never loses a result. A reconnect needs no cursor: unacked rows of the
session come first, with `data.replay: true`. You never need to send pings or keep-alives: the open socket is your
presence, and `heartbeat` frames arrive from the server about every 15 s.

Order per candle: the three analysts (whichever finishes first is sent first), then `decision`, then `next_run`.
Relay each as it comes; on the decision, give the full plan and put the `ask` to the user.

## If you leave

The session needs a connection: that is what "live" means here. The agents run while the socket is open; when it
drops, the analysis **pauses** and the server keeps the session for a **grace window of 2 minutes**. Reconnect to the
same `ws_url` (same `session_id`) inside that window and it resumes on the same session; every unacked frame is
replayed first, so nothing is lost. After 2 minutes without a connection the session ends with `session_end`
(`data.reason: agent_left`), and its `say` tells the user that an autopilot keeps watching even when the agent is
away; offer to start one. The one-pass quick read and autopilots run on our side whatever your connection does.

Agents woken only when a background command exits (Grok Bot, dots, Muse) run the socket with a wrapper that exits on
every `notify_user: true` frame and reconnects at once to the same `ws_url` (well inside the 2 minutes); or they skip the
socket and poll `GET /v1/updates?ack=…&wait=30` (or every 10 s exactly) while a separate process keeps the socket
open for presence. `scripts/follow_run.py live <id>` is the HTTP fallback (`references/following.md`).

## Cuts, close codes and server restarts

- **Any close you did not ask for** (codes 1001, 1006, 1011, 1012, a reset, a refused connection) means reconnect to the
  **same `ws_url`**: wait 2 s, then 5, 10, 20, 30 s between attempts, for up to 3 minutes. While the server restarts
  (a deploy) the connection is refused or answers 502 for a minute or two; that is normal, keep retrying. Sessions are
  not ended for a restart: the grace window counts from the moment the server is back.
- **On reconnect** nothing is lost: every unacked frame is replayed first (`data.replay: true`), and anything that
  finished while you were away also sits in `GET /v1/updates` until acked.
- **Close 4014** = the session was stopped over the API (`DELETE`), **4003** = refused: no such session for this key,
  an unknown key, or a key without the `analysis:run` scope (the close reason says which): do not reconnect. Read `GET /v1/live/sessions/{id}`; if it is `ended`, tell
  the user why (`ended_reason`) and offer a new session or an autopilot.
- A `session_end` frame (reason `stopped`, `agent_left`, `never_connected`) also means the session is over.
- **Close 1008** = one address sent too much over all its sockets (more than 600 frames or 256 KB in 10 seconds, or more
  than 60 sockets open), **1009** = one frame over 64 KB. Send nothing but `{"ack": id}` frames and keep one socket per
  session; wait 10 s before you reconnect, and do not reconnect in a loop.
- Never send pings or keep-alives; the open socket is your presence.

## What to say

- On start: "Live analysis on BTC (15m) is running at every candle close until you stop it; I will report each agent
  and each decision as they land."
- On each `*_done`: the `say` line.
- On `decision`: the full plan, "analysis, not investment advice", and the next run time.
- On `session_end`: the `say` line; if the reason is `agent_left`, offer an autopilot.
- If the user asks what the session uses: it runs the four agents at every candle close (a US stock: at set times in market hours) until stopped; `GET /v1/usage`
  has the points so far.
