import argparse
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

from agent import ASK, MENU, NAMES, plan, run


def main():
    p = argparse.ArgumentParser()
    p.add_argument("mode", choices=["demo", "call", "db", "retry", "traces"])
    p.add_argument("--file", default="calls.json")
    args = p.parse_args()
    day = datetime.now(timezone(timedelta(hours=5, minutes=30))).date() + timedelta(
        days=1
    )
    if args.mode == "call":
        k = input(MENU + "\n> ").strip()
        t = q = ""
        if k in ("1", "3"):
            t = input(ASK + "\n> ")
            q = input("Question (optional) > ")
        data = run([k, t, q])
    elif args.mode == "traces":
        from traces import publish

        publish()
        return
    elif args.mode == "retry":
        from store import flush

        flush()
        return
    else:
        rows = json.loads(Path(args.file).read_text(encoding="utf-8"))
        if args.mode == "db":
            from store import flush, inspect, save

            save(day, rows)
            flush()
            data = inspect(day)
        else:
            data = {n: s for n, s in zip(NAMES, plan(rows))}
    print(json.dumps(data, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
