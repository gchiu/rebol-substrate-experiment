"""GL-FV2 Phase 4 pilot: DeepSeek arm, off-peak only, existing balance, hard cap US$1.00.

Usage: DEEPSEEK_API_KEY=... python3 run_deepseek.py PROMPTS_JSONL OUT_JSONL [--dry-run]
Each prompt is sent twice (rep 1, rep 2), in the frozen file order, one call at a time.

Prices and schedule: DeepSeek official pricing page (api-docs.deepseek.com/quick_start/pricing),
read 2026-12-22. deepseek-flash, USD per 1M tokens:
  off-peak: input cache hit 0.003, cache miss 0.15, output 0.60   (peak: exactly double)
  peak hours: 01:00-04:00 and 06:00-10:00 UTC, Monday-Friday (excluding Chinese public holidays);
  every other hour is off-peak.
Safeguards (frozen stopping rules):
  - a call is sent only outside the peak windows, and only if at least 3 minutes remain before
    the next peak window; otherwise the run waits (it never pays the peak rate);
  - spend stop: cumulative cost (usage x off-peak price) plus a worst-case allowance for the
    next call must stay <= US$1.00, else the run stops; the account balance is read before and
    after (GET /user/balance) so the actual deduction is recorded;
  - no top-ups are made by this script (it cannot make them).
The key is read from the environment only and never written anywhere.
"""
REPS = 2
import sys, os, json, time, datetime, urllib.request

MODEL = "deepseek-flash"
URL = "https://api.deepseek.com"
OFF = {"hit": 0.003, "miss": 0.15, "out": 0.60}
CAP_USD = 1.00
NEXT_CALL_ALLOWANCE = 0.03          # 2k input + 48k output tokens at off-peak prices, rounded up
PEAK = [(1, 4), (6, 10)]            # UTC hours, Monday-Friday

def in_peak(t):
    return t.weekday() < 5 and any(a <= t.hour < b for a, b in PEAK)

def safe_now():
    t = datetime.datetime.now(datetime.timezone.utc)
    soon = t + datetime.timedelta(minutes=3)
    return not in_peak(t) and not in_peak(soon)

def req(path, body=None):
    key = os.environ["DEEPSEEK_API_KEY"]
    r = urllib.request.Request(URL + path, data=json.dumps(body).encode() if body else None,
                               headers={"Authorization": f"Bearer {key}",
                                        "Content-Type": "application/json"},
                               method="POST" if body else "GET")
    with urllib.request.urlopen(r, timeout=1800) as f:
        return json.loads(f.read())

def cost(u):
    hit = u.get("prompt_cache_hit_tokens", 0)
    miss = u.get("prompt_cache_miss_tokens", u.get("prompt_tokens", 0) - hit)
    return (hit * OFF["hit"] + miss * OFF["miss"] + u.get("completion_tokens", 0) * OFF["out"]) / 1e6

def main():
    prompts_path, out_path = sys.argv[1], sys.argv[2]
    dry = "--dry-run" in sys.argv
    global REPS
    REPS = int(sys.argv[sys.argv.index("--reps") + 1]) if "--reps" in sys.argv else 2
    prompts = [json.loads(l) for l in open(prompts_path)]
    done, spent = set(), 0.0
    if os.path.exists(out_path):
        for l in open(out_path):
            r = json.loads(l)
            if "pid" in r:
                done.add((r["pid"], r["rep"])); spent += r.get("billed_usd", 0.0)
    todo = [(p, rep) for rep in range(1, REPS + 1) for p in prompts if (p["pid"], rep) not in done]
    print(f"{len(todo)} calls to make; spent so far ${spent:.4f}")
    if dry:
        for h in range(24):
            t = datetime.datetime(2026, 12, 22, h, 30, tzinfo=datetime.timezone.utc)
            print(f"Tue {h:02d}:30 UTC peak={in_peak(t)}", end="; ")
        print()
        print("cost check, 1000 miss + 8000 output tokens:", cost({"prompt_tokens": 1000,
              "completion_tokens": 8000}))
        return
    bal0 = req("/user/balance")
    with open(out_path, "a") as f:
        f.write(json.dumps({"balance_before": bal0, "t_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}) + "\n")
    for p, rep in todo:
        if spent + NEXT_CALL_ALLOWANCE > CAP_USD:
            print(f"STOP (spend stop): ${spent:.4f} spent"); break
        while not safe_now():
            print("peak window: waiting"); time.sleep(300)
        t0 = time.time()
        try:
            j = req("/chat/completions", {"model": MODEL, "messages": [
                {"role": "system", "content": p["system"]}, {"role": "user", "content": p["user"]}],
                "stream": False})
            u = j.get("usage", {})
            msg = j["choices"][0]["message"]
            res = {"reply": msg.get("content", ""), "usage": {
                       "input_tokens": u.get("prompt_tokens", 0),
                       "output_tokens": u.get("completion_tokens", 0),
                       "reasoning_tokens": (u.get("completion_tokens_details") or {}).get("reasoning_tokens"),
                       "cache_hit_tokens": u.get("prompt_cache_hit_tokens", 0), "raw": u},
                   "model_reported": j.get("model"), "billed_usd": cost(u), "notional_usd": cost(u)}
        except Exception as e:                      # recorded, counted against the harness stop
            res = {"error": str(e)[:300], "usage": {}, "billed_usd": 0.0, "notional_usd": 0.0}
        res["elapsed_s"] = time.time() - t0
        spent += res["billed_usd"]
        rec = {"pid": p["pid"], "item": p["item"], "cond": p["cond"], "model": MODEL, "rep": rep,
               "t_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), **res}
        with open(out_path, "a") as f:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
        print(p["pid"], rep, f"{res['elapsed_s']:.1f}s ${spent:.4f}")
    bal1 = req("/user/balance")
    with open(out_path, "a") as f:
        f.write(json.dumps({"balance_after": bal1, "spent_by_usage": spent}) + "\n")

if __name__ == "__main__":
    main()
