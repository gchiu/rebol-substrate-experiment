"""GL-FV2 Phase 4 pilot: Claude arm through Claude Code on the SUBSCRIPTION (not an API key).

Usage: python3 run_claude.py PROMPTS_JSONL OUT_JSONL [--dry-run]
Each prompt is sent twice (rep 1, rep 2), in the frozen file order, one call at a time.

Safeguards (stopping rules S3-S5 of the frozen design):
  - ANTHROPIC_API_KEY / ANTHROPIC_AUTH_TOKEN are removed from the child environment, so Claude
    Code cannot fall back to API billing;
  - before every batch of 10 calls, `claude auth status` must report a non-API-key login,
    otherwise the run aborts (sign-in stop);
  - a usage-limit reply pauses the run (quota stop); it is resumed by re-running, which skips
    every (pid, rep) already in OUT_JSONL;
  - no tools, no MCP servers, no slash commands, no session persistence; our system prompt
    replaces Claude Code's.
Billed cost is recorded as 0 (subscription, no incremental charge). The notional cost is the
API-equivalent at list prices, from the reported usage.
"""
REPS = 2
import sys, os, json, time, subprocess

MODEL = "claude-sonnet-5-5"
EFFORT = "medium"
# list prices, USD per million tokens (Anthropic pricing page, read 2026-12-22): notional only
PRICE = {"input": 2.00, "output": 10.00, "cache_read": 0.10, "cache_write_5m": 2.50}

def child_env():
    env = dict(os.environ)
    for k in ("ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN", "ANTHROPIC_BASE_URL"):
        env.pop(k, None)
    return env

def auth_ok():
    r = subprocess.run(["claude", "auth", "status"], capture_output=True, text=True, env=child_env())
    try:
        st = json.loads(r.stdout)
    except ValueError:
        return False, r.stdout[:200]
    ok = st.get("loggedIn") and st.get("authMethod") not in (None, "api_key") and \
         not st.get("apiKeySource")
    return ok, {k: st.get(k) for k in ("loggedIn", "authMethod", "apiProvider", "apiKeySource")}

def notional(u):
    return (u.get("input_tokens", 0) * PRICE["input"] + u.get("output_tokens", 0) * PRICE["output"] +
            u.get("cache_read_input_tokens", 0) * PRICE["cache_read"] +
            u.get("cache_creation_input_tokens", 0) * PRICE["cache_write_5m"]) / 1e6

def call(p):
    cmd = ["claude", "-p", "--model", MODEL, "--effort", EFFORT, "--tools", "",
           "--strict-mcp-config", "--mcp-config", '{"mcpServers":{}}', "--disable-slash-commands",
           "--setting-sources", "", "--no-session-persistence", "--output-format", "json",
           "--system-prompt", p["system"]]
    t0 = time.time()
    r = subprocess.run(cmd, input=p["user"], capture_output=True, text=True, env=child_env(),
                       timeout=1800)
    el = time.time() - t0
    try:
        j = json.loads(r.stdout)
    except ValueError:
        return {"error": (r.stdout + r.stderr)[-500:], "elapsed_s": el}
    u = j.get("usage", {}) or {}
    return {"reply": j.get("result", ""), "usage": u, "elapsed_s": el,
            "client_duration_ms": j.get("duration_ms"), "client_cost_usd": j.get("total_cost_usd"),
            "model_reported": list((j.get("modelUsage") or {}).keys()),
            "is_error": j.get("is_error"), "billed_usd": 0.0, "notional_usd": notional(u)}

def main():
    prompts_path, out_path = sys.argv[1], sys.argv[2]
    dry = "--dry-run" in sys.argv
    global REPS
    REPS = int(sys.argv[sys.argv.index("--reps") + 1]) if "--reps" in sys.argv else 2
    prompts = [json.loads(l) for l in open(prompts_path)]
    done = set()
    if os.path.exists(out_path):
        for l in open(out_path):
            r = json.loads(l); done.add((r["pid"], r["rep"]))
    todo = [(p, rep) for rep in range(1, REPS + 1) for p in prompts if (p["pid"], rep) not in done]
    print(f"{len(todo)} calls to make ({len(done)} already done)")
    for i, (p, rep) in enumerate(todo):
        if i % 10 == 0:
            ok, st = auth_ok()
            print("auth:", st)
            if not ok and not dry:
                sys.exit("ABORT (sign-in stop): Claude Code is not signed in with the subscription")
        if dry:
            print("would call", p["pid"], "rep", rep, f"({len(p['user'])} chars)")
            continue
        res = call(p)
        if "error" in res or res.get("is_error"):
            msg = res.get("error") or res.get("reply", "")
            if "limit" in msg.lower():
                sys.exit(f"PAUSE (quota stop) at {p['pid']} rep {rep}: {msg[:200]}")
            print("harness error:", p["pid"], rep, msg[:200])
        rec = {"pid": p["pid"], "item": p["item"], "cond": p["cond"], "model": MODEL, "rep": rep,
               "t_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), **res}
        with open(out_path, "a") as f:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
        print(p["pid"], rep, f"{res.get('elapsed_s', 0):.1f}s", res.get("usage", {}).get("output_tokens"))

if __name__ == "__main__":
    main()
