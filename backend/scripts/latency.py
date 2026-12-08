"""Where the time goes: reads data/log.jsonl and prints, per owner turn,
the front model time, the gap to a worker starting, each worker step and
the slowest tools. No model calls, pass/fail free: just numbers.

  python3 scripts/latency.py [data/log.jsonl] [--last N]
"""
import json
import sys


def load(path):
    rows = []
    with open(path, encoding="utf-8") as f:
        for ln in f:
            try:
                rows.append(json.loads(ln))
            except ValueError:
                pass
    return rows


def summarize(rows):
    """-> list of turn dicts: start ts, front_s (handle_start to the first
    llm_turn), spawn_s (turn start to task_start), worker steps and the
    tool time split."""
    turns, cur = [], None
    for r in rows:
        ev = r.get("event")
        if ev == "handle_start":
            cur = {"ts": r["ts"], "text": r.get("text", "")[:40],
                   "front_s": None, "spawn_s": None, "tools": [],
                   "steps": 0, "last_ts": r["ts"]}
            turns.append(cur)
        elif cur is None:
            continue
        elif ev == "llm_turn" and cur["front_s"] is None:
            cur["front_s"] = round(r["ts"] - cur["ts"], 2)
        elif ev == "task_start" and cur["spawn_s"] is None:
            cur["spawn_s"] = round(r["ts"] - cur["ts"], 2)
        elif ev == "worker_step":
            cur["steps"] += 1
        elif ev == "tool_call" and r.get("ms") is not None:
            cur["tools"].append((r.get("tool", "?"), r["ms"]))
        if "ts" in r:
            cur["last_ts"] = r["ts"]
    for t in turns:
        t["total_s"] = round(t["last_ts"] - t["ts"], 1)
        t["tool_s"] = round(sum(ms for _n, ms in t["tools"]) / 1000, 1)
        t["slowest"] = sorted(t["tools"], key=lambda x: -x[1])[:3]
    return turns


def main(argv):
    last = 10
    args = [a for a in argv if not a.startswith("--")]
    if "--last" in argv:
        last = int(argv[argv.index("--last") + 1])
        args = [a for a in args if a != str(last)]
    path = args[0] if args else "data/log.jsonl"
    turns = summarize(load(path))[-last:]
    for t in turns:
        print(f"{t['total_s']:>6}s total  front {t['front_s']}s  "
              f"spawn {t['spawn_s']}s  steps {t['steps']}  "
              f"tools {t['tool_s']}s  | {t['text']}")
        for n, ms in t["slowest"]:
            print(f"          {ms:>6} ms  {n}")


if __name__ == "__main__":
    main(sys.argv[1:])
