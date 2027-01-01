"""Optional critique only. Reviewers receive aggregate metrics and no raw records."""
import http.client
import json
import os
import time
from pathlib import Path

# Standard USD per million tokens. No tool use, cache discounts or subscription credits.
RATES = {"grok-4.3": (1.25, 2.50), "gpt-5.4-mini": (0.75, 4.50),
         "claude-sonnet-5-6": (2, 10), "muse": (0, 0)}


def estimate(calls, inputs=2000, outputs=500):
    if any(type(v) is not int or v < 0 for v in (calls, inputs, outputs)):
        raise ValueError("invalid token plan")
    return dict(calls=calls, input_tokens=calls*inputs, output_tokens=calls*outputs,
                alternative_usd={k: round(calls*(a*inputs+b*outputs)/1e6, 6)
                                 for k, (a,b) in RATES.items()})


def send(provider, body):
    headers = {"Content-Type": "application/json"}
    if provider == "muse":
        conn = http.client.HTTPConnection("127.0.0.1", 11439, timeout=90)
        path = "/api/chat"
    elif provider == "grok-4.3":
        conn = http.client.HTTPSConnection("api.x.ai", timeout=90)
        headers["Authorization"] = "Bearer "+os.environ["XAI_API_KEY"]
        path = "/v1/chat/completions"
    else:
        raise ValueError("reviewer unavailable")
    try:
        conn.request("POST", path, json.dumps(body), headers)
        r = conn.getresponse()
        if r.status != 200:
            raise RuntimeError(f"review HTTP {r.status}, no retries")
        return json.loads(r.read(131072))
    finally:
        conn.close()


def review(db, run_id, provider, result, transport=send):
    if provider not in ("muse", "grok-4.3"):
        raise ValueError("reviewer unavailable")
    if provider == "grok-4.3":
        # No paid operation without an explicit single-run grant and fresh usage review.
        if os.getenv("ECHO_APPROVED_XAI_RUN") != run_id or not os.getenv("XAI_API_KEY"):
            raise PermissionError("xAI disabled")
        age = time.time()-float(os.getenv("ECHO_XAI_LIMITS_CHECKED_AT","0"))
        if not 0 <= age <= 900:
            raise PermissionError("fresh quota check required")
    prompt = ("Audit this experimental global M6+ daily Brier comparison. "
              "Both arms use seismic history; one adds GOES M1+ at a two-day lag. "
              "Identify leakage, confounds and one falsification test. No predictions. "
              + json.dumps(result, sort_keys=True))
    if len(prompt.encode()) > 1500:
        raise ValueError("review too large")
    body = dict(messages=[dict(role="user", content=prompt)], stream=False)
    if provider == "muse":
        body.update(model="nexus-prime", options=dict(num_predict=500))
    else:
        body.update(model=provider, max_tokens=500)
    # Reserve before network I/O. Timeouts are ambiguous and must not be replayed.
    with db:
        db.execute("insert into reviews values (?,?,?,?)", (run_id,provider,"reserved",None))
    reply = transport(provider, body)
    critique = (reply["message"] if provider=="muse" else reply["choices"][0]["message"])["content"]
    if not isinstance(critique,str) or not critique.strip():
        raise ValueError("empty review")
    with db:
        db.execute("update reviews set status='done', receipt=? where run=? and provider=?",
                   (json.dumps(dict(text=critique, usage=reply.get("usage"),
                                    eval_count=reply.get("eval_count"))), run_id,provider))
    return critique
