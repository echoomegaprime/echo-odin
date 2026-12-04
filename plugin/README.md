# Odin SCPM plugin

Live, read-only access to the **Odin Solar-Capacitor Projection Model**
for AI agents — Claude, ChatGPT, Grok, Gemini, Codex, Qwen Code and any
other MCP client. Ask your agent what the Sun is doing, which watch
zones are charged, what USGS just recorded, what Odin predicts, and how
the model's scored track record stands, and it answers from the live
system instead of memory. In hosts that support MCP Apps, the God's
Eye also renders **inside the chat** — see "In-chat UI" below.

**Credits — Jason: Coding Innovator and Designer. Echo: Builder and
Finisher.**

## What is inside

| Path | What it is |
|---|---|
| `server/odin_mcp_server.py` | The MCP server. Python standard library only — no dependencies to install. Speaks MCP JSON-RPC over stdio and mirrors the Odin HTTP API as 10 read-only tools, and serves the God's-eye in-chat app as an MCP Apps UI resource. |
| `server/odin_gods_eye_app.html` | The in-chat God's Eye view (MCP Apps): a single self-contained HTML file, no external assets. Served by the server as `ui://odin/gods-eye`. |
| `server/test_odin_mcp.py` | End-to-end test client: spawns the server, runs initialize → tools/list → resources/list → resources/read → live tool calls, prints the real values. |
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
| `odin_gods_eye` | Opens the God's Eye in-chat view in MCP Apps hosts; returns the full state as text everywhere else. |

## In-chat UI (MCP Apps)

The plugin ships a real user interface that renders **inside the
chat** in hosts that support the **MCP Apps** extension
(`io.modelcontextprotocol/ui`, spec **2026-01-26**) — the standard
co-authored by Anthropic and OpenAI, documented at
apps.extensions.modelcontextprotocol.io and implemented by the
`@modelcontextprotocol/ext-apps` SDK. This package implements the
server side of that spec directly, following its published flow:

- The server serves one UI resource, **`ui://odin/gods-eye`**, with
  MIME type **`text/html;profile=mcp-app`** via `resources/list` /
  `resources/read`. The HTML is a single self-contained file
  (`server/odin_gods_eye_app.html`) — no external assets, so it passes
  host pre-scanning and runs under a strict CSP.
- The tools `odin_status`, `odin_zones` and `odin_gods_eye` link to
  the resource via **`_meta.ui.resourceUri`** (the legacy flat
  `_meta["ui/resourceUri"]` key is sent too, for hosts that read it).
- Inside the chat, the view speaks the spec's postMessage JSON-RPC
  bridge: it opens with **`ui/initialize`** (protocol version
  `2026-01-26`), receives the host context (theme, display mode,
  container size), confirms with `ui/notifications/initialized`,
  renders the tool result the host forwards
  (`ui/notifications/tool-result`), and can call the server's tools
  back through the host (**`tools/call`**) — the Refresh button uses
  exactly that path. Tool results also carry `structuredContent` so
  the view reads data, not scraped text.

**What it shows.** A God's-eye dashboard of the live system: a
top-down world map (canvas) with the Odin corridor at −120.5° — the
10° Grid band and the 1.2° Direct core — plus its antipode and the
Thor band (drawn dashed and labelled placeholder; its Antarctic
junction is unpinned); the five watch zones as pulsing markers sized
and coloured by load and status, each ringed by its saturation arc
against the **0.8 full-release line** (red tick); the Sun strip
(flare class, 24h peak, GOES flux, density, wind speed, Kp, polar
absorption); per-zone cards with saturation bars; the alert list; and
the model's score, reported as recorded. The honest-data rules hold
in the view exactly as in the tools: a zone load of null shows as
unknown (hollow marker), a null verdict while dissipating is shown
as such, and stale or sample state is badged, never hidden.

**Display modes — inline, fullscreen, widescreen.** The view starts
inline. Its header carries three mode controls:

- **Fullscreen** — the view sends the spec's
  **`ui/request-display-mode`** request with `mode: "fullscreen"`
  and adopts the mode the host applies; the host can also switch
  modes itself, and the view follows `ui/notifications/host-context-changed`.
  In fullscreen the map stage grows to fill the surface.
- **Widescreen** — a layout mode of the view itself (the spec's mode
  set is inline/fullscreen; widescreen is how the view uses width).
  A Widescreen toggle — and automatic detection when the surface is
  much wider than tall — reflows the layout side-by-side: map left,
  score / zone cards / alerts in a two-column rail right, Sun chips
  in a single row. Narrow or tall surfaces stack vertically.
- **Inline** returns to the compact stacked card. In inline mode the
  view also reports its content height via
  `ui/notifications/size-changed`, per the spec.

**This view is not the photorealistic globe.** The full God's Eye
View app on QUENCH (port 4173, Esri satellite imagery) cannot be
embedded cross-origin into a chat sandbox reliably, so the in-chat
view is the app's own rendering of the same Odin data — schematic
map, live numbers — and it says so in its footer, with an **Open
full God's Eye View** button that asks the host to open the real
app (`ui/open-link`). One click from the chat card to the real globe.

**Which hosts render it today.** MCP Apps is a young standard
(finalized 2026-01-26) and support is per-surface, not per-brand:

- **Render the app:** hosts implementing the MCP Apps extension —
  per the spec's documentation and host docs, that includes Claude
  (Desktop / Code surfaces that load local MCP servers), ChatGPT's
  app surface, VS Code GitHub Copilot, Goose, Postman, and a growing
  list of third-party hosts. The view degrades to a labelled sample
  only when opened with no host at all (standalone preview).
- **Fall back to text:** any MCP client without MCP Apps support
  (today that includes the Grok and Gemini/Qwen CLI surfaces as far
  as public docs show) simply never renders the resource — the ten
  tools return their normal text results and nothing breaks. The UI
  is pure addition; no tool depends on it.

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

- `initialize` → server `odin-mcp-server` v0.2.0, protocol 2024-11-05.
- `tools/list` → exactly the 10 tools above; `odin_status`,
  `odin_zones` and `odin_gods_eye` carry the MCP Apps link
  (`_meta.ui.resourceUri` = `ui://odin/gods-eye`).
- `resources/list` → the God's-eye UI resource is present with MIME
  `text/html;profile=mcp-app`.
- `resources/read` → the app HTML (about 27 KB) containing the bridge
  handshake, display-mode requests and tool-call code.
- `odin_gods_eye` → live state, 5 zones.
- `odin_health` → ok, state age ~45 seconds, not stale, not sample data.
- `odin_status` → state written 2026-12-04T05:52:49Z, 5 zones, 0 alerts.
- `odin_sun` → flare class B8.5, 24h peak C8.9, density 3.24 p/cm³,
  speed 611.03 km/s, Kp 2.33, polar absorption share 0.667.
- `odin_zone` (Midland) → dissipating, saturation 0.484, verdict null
  (expected while dissipating).
- `odin_score` → **2 hits of 10, accuracy 0.2**, the model's recorded
  score under its own rules at test time.
- The app HTML was also rendered standalone in headless Chrome at
  inline (700×500), fullscreen (1920×1080) and widescreen (2560×1080)
  sizes with sample data and inspected visually: the layout reflows
  side-by-side in widescreen, fills in fullscreen, and stacks inline.

Re-run any time with `python3 server/test_odin_mcp.py <api_base>`.

## License

No license has been set for this package yet — that is the owner's
decision, and the manifest carries `UNLICENSED` until he sets one. A
license (or a `LICENSE` file) is required before any public plugin
directory submission.
