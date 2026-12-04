#!/usr/bin/env python3
"""End-to-end test client for odin_mcp_server.py.

Spawns the server as a subprocess, speaks MCP JSON-RPC over stdio
(initialize -> tools/list -> tools/call), and calls odin_status,
odin_sun and odin_score (plus odin_health) against the LIVE Odin API.
Prints a compact PASS summary with the real values returned.

Usage:
  python test_odin_mcp.py [api_base]

api_base defaults to the ODIN_API_BASE environment variable, or
http://127.0.0.1:8977 when run on QUENCH itself.
Exit code 0 means every check passed.
"""

import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SERVER = os.path.join(HERE, "odin_mcp_server.py")


class McpClient:
    def __init__(self, proc):
        self.proc = proc
        self.next_id = 0

    def send(self, obj):
        self.proc.stdin.write((json.dumps(obj) + "\n").encode("utf-8"))
        self.proc.stdin.flush()

    def request(self, method, params=None):
        self.next_id += 1
        rid = self.next_id
        self.send({"jsonrpc": "2.0", "id": rid, "method": method, "params": params or {}})
        while True:
            line = self.proc.stdout.readline()
            if not line:
                raise RuntimeError(f"server closed stdout waiting for {method}")
            msg = json.loads(line.decode("utf-8"))
            if msg.get("id") == rid:
                if "error" in msg:
                    raise RuntimeError(f"{method} -> JSON-RPC error: {msg['error']}")
                return msg["result"]

    def notify(self, method):
        self.send({"jsonrpc": "2.0", "method": method})


def tool_json(result):
    text = result["content"][0]["text"]
    return json.loads(text)


def main():
    api_base = sys.argv[1] if len(sys.argv) > 1 else os.environ.get(
        "ODIN_API_BASE", "http://127.0.0.1:8977"
    )
    env = dict(os.environ)
    env["ODIN_API_BASE"] = api_base
    proc = subprocess.Popen(
        [sys.executable, SERVER],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
        env=env,
    )
    failures = []
    try:
        client = McpClient(proc)
        init = client.request(
            "initialize",
            {
                "protocolVersion": "2024-11-05",
                "capabilities": {},
                "clientInfo": {"name": "odin-test-client", "version": "0.1.0"},
            },
        )
        print(f"initialize: server={init['serverInfo']['name']} "
              f"v{init['serverInfo']['version']} protocol={init['protocolVersion']}")
        client.notify("notifications/initialized")

        listed = client.request("tools/list")
        names = [t["name"] for t in listed["tools"]]
        print(f"tools/list: {len(names)} tools: {', '.join(names)}")
        expected = {"odin_status", "odin_sun", "odin_zones", "odin_zone", "odin_flares",
                    "odin_usgs", "odin_predictions", "odin_score", "odin_health",
                    "odin_gods_eye"}
        if set(names) != expected:
            failures.append(f"tool set mismatch: {sorted(set(names) ^ expected)}")
        by_name = {t["name"]: t for t in listed["tools"]}
        for linked in ("odin_status", "odin_zones", "odin_gods_eye"):
            meta = (by_name.get(linked) or {}).get("_meta") or {}
            uri = (meta.get("ui") or {}).get("resourceUri")
            if uri != "ui://odin/gods-eye":
                failures.append(f"{linked} missing _meta.ui.resourceUri (got {uri!r})")
        print("tools/list: MCP Apps links present on odin_status, odin_zones, odin_gods_eye")

        resources = client.request("resources/list")
        res = resources.get("resources") or []
        ui_res = [r for r in res if r.get("uri") == "ui://odin/gods-eye"]
        if not ui_res:
            failures.append("resources/list missing ui://odin/gods-eye")
        elif ui_res[0].get("mimeType") != "text/html;profile=mcp-app":
            failures.append(f"UI resource MIME wrong: {ui_res[0].get('mimeType')!r}")
        else:
            print(f"resources/list: ui://odin/gods-eye present, MIME {ui_res[0]['mimeType']}")

        read = client.request("resources/read", {"uri": "ui://odin/gods-eye"})
        contents = read.get("contents") or []
        html = contents[0].get("text", "") if contents else ""
        if contents and contents[0].get("mimeType") != "text/html;profile=mcp-app":
            failures.append("resources/read MIME wrong")
        for needle in ("ui/initialize", "ui/request-display-mode", "tools/call",
                       "ui/notifications/size-changed", "ui/open-link", "Widescreen",
                       "Fullscreen", "odin_status"):
            if needle not in html:
                failures.append(f"app HTML missing {needle!r}")
        print(f"resources/read: app HTML {len(html)} bytes, bridge + display-mode code present")

        eye = tool_json(client.request("tools/call", {"name": "odin_gods_eye", "arguments": {}}))
        print(f"odin_gods_eye: updated_utc={eye.get('updated_utc')} zones={len(eye.get('zones') or [])}")
        if eye.get("updated_utc") is None:
            failures.append("odin_gods_eye returned no state")

        health = tool_json(client.request("tools/call", {"name": "odin_health", "arguments": {}}))
        print(f"odin_health: ok={health.get('ok')} state_age_seconds={health.get('state_age_seconds')} "
              f"stale={health.get('state_stale')} sample={health.get('state_sample')}")

        status = tool_json(client.request("tools/call", {"name": "odin_status", "arguments": {}}))
        zones = status.get("zones") or []
        print(f"odin_status: updated_utc={status.get('updated_utc')} zones={len(zones)} "
              f"alerts={len(status.get('alerts') or [])}")

        sun = tool_json(client.request("tools/call", {"name": "odin_sun", "arguments": {}}))
        print(f"odin_sun: flare_class={sun.get('flare_class')} 24h_peak={sun.get('flare_24h_peak')} "
              f"density={sun.get('density')} speed_km_s={sun.get('speed_km_s')} kp={sun.get('kp')} "
              f"polar_absorption_share={sun.get('polar_absorption_share')}")

        zone = tool_json(client.request("tools/call", {"name": "odin_zone", "arguments": {"name": "midland"}}))
        print(f"odin_zone(midland): name={zone.get('name')} status={zone.get('status')} "
              f"saturation={zone.get('saturation')} verdict_odin={zone.get('verdict_odin')}")

        score = tool_json(client.request("tools/call", {"name": "odin_score", "arguments": {}}))
        print(f"odin_score: hits={score.get('hits')} total={score.get('total')} accuracy={score.get('accuracy')}")
        if score.get("total") is None:
            failures.append("odin_score returned no total")
    except Exception as e:
        failures.append(str(e))
    finally:
        try:
            proc.stdin.close()
        except Exception:
            pass
        proc.wait(timeout=10)

    if failures:
        print("FAIL:", "; ".join(failures))
        return 1
    print("PASS: initialize, tools/list and live tool calls all succeeded")
    return 0


if __name__ == "__main__":
    sys.exit(main())
