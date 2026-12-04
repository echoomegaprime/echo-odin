# Odin SCPM plugin

Live, read-only access to the **Odin Solar-Capacitor Projection Model**
for AI agents — Claude, ChatGPT, Grok, Gemini, Codex, Qwen Code and any
other MCP client. Ask your agent what the Sun is doing, which watch
zones are charged, what USGS just recorded, what Odin predicts, and how
the model's scored track record stands, and it answers from the live
system instead of memory.

**Credits — Jason: Coding Innovator and Designer. Echo: Builder and
Finisher.**

## What is inside

| Path | What it is |
|---|---|
| `server/odin_mcp_server.py` | The MCP server. Python standard library only — no dependencies to install. Speaks MCP JSON-RPC over stdio and mirrors the Odin HTTP API as 9 read-only tools. |
| `server/test_odin_mcp.py` | End-to-end test client: spawns the server, runs initialize → tools/list → live tool calls, prints the real values. |
| `.claude-plugin/plugin.json` | Claude plugin manifest (the plugin root is this folder). |
| `.mcp.json` | Claude wiring for the MCP server. |
| `skills/odin-scpn/SKILL.md` | Companion skill: when to call which tool and how to read the numbers honestly. Ships with the Claude package; other platforms may reuse it as guidance. |
| `claude/INSTALL.md` | Claude install steps, including which Claude surfaces load a local server. |
| `chatgpt/` | ChatGPT packaging: install guide (Secure MCP Tunnel route), draft plugin manifest, remote-server config note, and the legacy 2023 ai-plugin draft + OpenAPI document, clearly marked. |
| `grok/` | Grok (xAI) MCP config snippet + install steps. |
| `generic/` | Standard `mcpServers` block + per-client notes for Gemini, Codex, Qwen Code, Claude Desktop, Cursor and others. |

## Tools

| Tool | What it returns |
|---|---|
| `odin_health` | API up/down plus state freshness (age, stale and sample flags). |
| `odin_status` | The full live state document: sun, zones, USGS, score, alerts. |
| `odin_sun` | GOES flux, flare class, 24h flare peak, solar wind density and speed, Kp, polar absorption share. |
| `odin_zones` | All five watch zones with load, saturation, status and Odin verdict. |
| `odin_zone` | One zone by name (case-insensitive). |
| `odin_flares` | Current flare class, flux, 24h peak and flare alerts. |
| `odin_usgs` | M5+ quakes in the last 24h, the 7-day M5+ count, quakes near the zones. |
| `odin_predictions` | Per-zone prediction view: status, load, verdict, saturation now and 24h max. |
| `odin_score` | The scoring loop's record: hits, total scored, accuracy. |

## Configuration

Environment variables only — there are no config files with secrets in
this package, by design.

| Variable | Default | Meaning |
|---|---|---|
| `ODIN_API_BASE` | `http://100.74.111.86:8977` | Odin API base URL. Tailnet address by default; use `http://192.168.1.211:8977` on the LAN or `http://127.0.0.1:8977` on QUENCH itself. |
| `ODIN_API_KEY` | *(unset)* | Optional. Sent as an `Authorization: Bearer` header if set. The API needs no key today. |
| `ODIN_TIMEOUT_S` | `20` | Per-request HTTP timeout in seconds. |

There are two routes to Odin data in the fleet. This plugin uses the
**direct API route** (the HTTP API above) by default. The **Echo SDK
route** — the same data registered as the governed `echo.odin.*`
capabilities — is the alternate: fleet AIs with SDK access invoke those
caps through the SDK gate instead of this plugin. Live SDK invocation
requires the `odin.read` scope on the caller's key; until that grant
lands, the direct route in this plugin is the working one for plugin
clients.

## Security notes

- **Read-only, structurally.** The server only ever issues HTTP GETs
  against the nine documented endpoints. There is no tool that writes,
  runs, deletes or configures anything, and tool annotations declare
  `readOnlyHint`.
- **No secrets in the package.** No keys or tokens appear in any file.
  Platform files that need an auth value use an environment-variable
  placeholder. Never commit a real key into `.mcp.json` or a client
  config copied from this package — those files travel with installs.
- **Network exposure.** The Odin API listens on QUENCH's LAN and
  Tailscale addresses with no authentication today. That is a deliberate
  posture for a private tailnet/LAN: anyone who can reach those
  addresses can read Odin's state. Do not port-forward the API, and do
  not point a public tunnel at it, without adding authentication first
  (`ODIN_API_KEY` support is already wired into this server for that
  day). ChatGPT's tunnel route keeps the API private — the tunnel, not
  the API, faces OpenAI.
- **Direct connections.** The server bypasses HTTP proxies on purpose:
  the API is a LAN/tailnet address and a proxy would break or leak the
  path.
- **Honest data.** State older than 15 minutes is flagged stale by
  `odin_health`; a zone load of null means unknown, not zero. The skill
  file teaches agents to surface those flags instead of smoothing them
  over.

## Test proof

Verified live on QUENCH on 2026-12-03 (Python 3.14, server talking to
the Odin API at `http://127.0.0.1:8977`), running
`server/test_odin_mcp.py`:

- `initialize` → server `odin-mcp-server` v0.1.0, protocol 2024-11-05.
- `tools/list` → exactly the 9 tools above.
- `odin_health` → ok, state age ~7 seconds, not stale, not sample data.
- `odin_status` → state written 2026-12-04T05:46:21Z, 5 zones, 0 alerts.
- `odin_sun` → flare class B8.5, 24h peak C8.9, density 3.04 p/cm³,
  speed 618.56 km/s, Kp 2.33, polar absorption share 0.667.
- `odin_zone` (Midland) → dissipating, saturation 0.484, verdict null
  (expected while dissipating).
- `odin_score` → **2 hits of 10, accuracy 0.2**, the model's recorded
  score under its own rules at test time.

Re-run any time with `python3 server/test_odin_mcp.py <api_base>`.

## License

No license has been set for this package yet — that is the owner's
decision, and the manifest carries `UNLICENSED` until he sets one. A
license (or a `LICENSE` file) is required before any public plugin
directory submission.
