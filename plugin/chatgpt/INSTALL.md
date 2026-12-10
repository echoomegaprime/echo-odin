# Install — ChatGPT

Researched 2026-12-03 against OpenAI's current help/docs coverage of
ChatGPT MCP (the developer-mode flow is gone; custom MCP servers are now
added from the **Plugins** page and saved as plugins).

## The honest shape of it

- ChatGPT connects only to **remote** MCP servers over public HTTPS
  (streamable HTTP or SSE). A server that runs only on your computer —
  like Odin's stdio server — cannot be added by address.
- Auth is OAuth 2.1 or none. ChatGPT cannot send a typed-in API key.
- Plan support as documented late 2026: Business / Enterprise / Edu get
  full MCP (read and write tools); Pro can connect custom MCP servers
  with read/fetch tools only. Odin's tools are all read-only, so Odin
  fits the Pro rule as well. Plus/Go/Free coverage is not stated on the
  help page — check your plan's Plugins page.
- For a private server like Odin's, OpenAI's route is the **Secure MCP
  Tunnel**, which bridges a ChatGPT plugin to a local MCP server.

## Route A — Secure MCP Tunnel (the working route for Odin today)

1. On the machine that runs the Odin MCP server (QUENCH or any tailnet
   node), start the server normally — the tunnel client wraps it; no
   code changes are needed.
2. In ChatGPT on the web, open **Plugins** → **Add** → **Add custom MCP
   server**.
3. Choose the **Tunnel** connection option and follow OpenAI's tunnel
   setup for the local server command:

       python3 server/odin_mcp_server.py

   with environment `ODIN_API_BASE=http://127.0.0.1:8977` on QUENCH
   (or the Tailscale/LAN address from another node).
4. Authentication: **No authentication** (the Odin API is keyless and
   sits on the private tailnet behind the tunnel).
5. Create it as a plugin, install it, then type `@` in a new chat and
   ask "What is the Sun doing right now?"

## In-chat UI on ChatGPT

The server ships an MCP Apps view (`ui://odin/gods-eye`, linked from
`odin_status`, `odin_zones` and `odin_gods_eye`) — MCP Apps is the
extension OpenAI co-authored, and ChatGPT's app surface is one of its
reference hosts. Reached through the tunnel above, a tool call that
carries the UI link should render the God's Eye dashboard inline in
the chat, with Inline / Widescreen / Fullscreen controls. If the
surface or plan does not render apps, the tools return their normal
text results — the UI never gates the data. This combination (tunnel
+ app rendering) has not been run end-to-end against a live ChatGPT
account in this pass; it is stated as the documented behaviour of the
two standards involved, not as a verified screenshot.

## Route B — Hosted HTTPS MCP endpoint (future)

If Odin is ever exposed through a public HTTPS MCP endpoint (streamable
HTTP transport, usually ending in `/mcp`), the file
`chatgpt/mcp.remote.json` in this folder is the config note for it:
server URL, no-auth or OAuth, and the tool surface it must expose. The
stdio server in `../server/` would sit behind a small HTTP bridge; that
bridge is **not built yet** and is not claimed here.

## Files in this folder

- `plugin.json` — DRAFT manifest for an OpenAI plugin submission,
  following the current plugins layout (manifest + MCP wiring + skill).
  Its exact directory-submission schema was **not verifiable** from
  public docs in this pass — treat it as a starting draft to reconcile
  against the submission dashboard, not a validated artifact.
- `mcp.remote.json` — remote-server config note for Route B.
- `ai-plugin.json` + `openapi.json` — the **legacy 2023** ChatGPT
  plugin format, included as a draft for reference only. OpenAI shut
  that format down in April 2024; it is **not** a live install route.
  The OpenAPI document itself is accurate for the Odin HTTP API and is
  useful to any OpenAPI-based tooling.
