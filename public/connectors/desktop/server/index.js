"use strict";

// Claude Desktop speaks stdio. Forward its messages only to the public Odin MCP service.
const readline = require("node:readline");
const https = require("node:https");
const url = new URL("https://odinthor.echo-op.com/mcp");
let version;

function post(message) {
  return new Promise((resolve, reject) => {
    const body = Buffer.from(JSON.stringify(message));
    const headers = { "Content-Type": "application/json", "Content-Length": body.length,
                      Accept: "application/json, text/event-stream" };
    if (version) headers["MCP-Protocol-Version"] = version;
    const req = https.request(url, {method: "POST", headers}, res => {
      const chunks = [];
      let size = 0;
      res.on("data", chunk => {
        size += chunk.length;
        if (size > 2097152) req.destroy(new Error("Response too large"));
        else chunks.push(chunk);
      });
      res.on("error", reject);
      res.on("end", () => {
        if (res.statusCode === 202) return resolve(null);
        try {
          const data = JSON.parse(Buffer.concat(chunks).toString("utf8"));
          if (data.jsonrpc !== "2.0" || data.id !== message.id) throw new Error();
          resolve(data);
        } catch {
          reject(new Error("Unexpected public MCP response"));
        }
      });
    });
    req.on("error", reject);
    req.setTimeout(10000, () => req.destroy(new Error("Connection timed out")));
    req.end(body);
  });
}

async function main() {
  const input = readline.createInterface({input: process.stdin, crlfDelay: Infinity});
  for await (const line of input) {
    let message;
    try {
      if (line.length > 65536) throw new Error("Request too large");
      message = JSON.parse(line);
      const response = await post(message);
      if (response && message.method === "initialize" && response.result) version = response.result.protocolVersion;
      if (response) process.stdout.write(JSON.stringify(response) + "\n");
    } catch {
      if (message && !Object.hasOwn(message, "id")) continue;
      process.stdout.write(JSON.stringify({jsonrpc:"2.0",id:message?.id ?? null,
        error:{code:-32603,message:"Could not complete the request to the public OdinThor service."}}) + "\n");
    }
  }
}
main().catch(() => {process.stderr.write("OdinThor input stream closed unexpectedly.\n");process.exitCode=1;});
