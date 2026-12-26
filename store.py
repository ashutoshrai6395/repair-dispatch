import hashlib
import json
import os
from pathlib import Path

import psycopg
from psycopg.types.json import Jsonb
from pymongo import MongoClient

from agent import NAMES, ORIGINAL, TECHS, WAIT, plan


def connect():
    return psycopg.connect(os.environ["PG_URL"], connect_timeout=5)


def mongo():
    return MongoClient(os.environ["MONGO_URL"], serverSelectionTimeoutMS=3000)


def save(day, rows):
    digest = hashlib.sha256(json.dumps(rows).encode()).hexdigest()
    with connect() as db:
        db.execute(Path("schema.sql").read_text())
        db.execute("SELECT pg_advisory_xact_lock(51704)")
        existing = db.execute(
            "SELECT fingerprint FROM batches WHERE day=%s", (day,)
        ).fetchone()
        if existing:
            if existing[0] != digest:
                raise ValueError("Day already committed with different calls")
            return
        blocked = {
            i for (i,) in db.execute("SELECT id FROM customers WHERE do_not_call")
        }
        safe = [
            ["Do not call me again", "", ""] if i in blocked else r
            for i, r in enumerate(rows, 1)
        ]
        results = plan(safe)
        db.execute("INSERT INTO batches VALUES(%s,%s)", (day, digest))
        for tech in TECHS:
            db.execute(
                "INSERT INTO technicians VALUES(%s) ON CONFLICT DO NOTHING", (tech,)
            )
        for i, s in enumerate(results, 1):
            if i in blocked:
                s["messages"] = ["Skipped before dial: previous opt-out"]
            db.execute(
                "INSERT INTO customers VALUES(%s,%s,%s) ON CONFLICT(id) DO UPDATE SET do_not_call=customers.do_not_call OR excluded.do_not_call",
                (i, NAMES[i - 1], s.get("optout", False)),
            )
            db.execute(
                "INSERT INTO visits VALUES(%s,%s,%s,%s,%s)",
                (
                    day,
                    i,
                    int(ORIGINAL[i - 1]) if i <= 10 else None,
                    s["status"],
                    s["reason"],
                ),
            )
            if i > 10:
                db.execute(
                    "INSERT INTO waiting_list VALUES(%s,%s,%s,%s)",
                    (day, i, int(WAIT[i - 11]), i - 10),
                )
            elif i not in blocked:
                db.execute(
                    "INSERT INTO responses VALUES(%s,%s,%s,%s,%s)",
                    (day, i, *rows[i - 1]),
                )
            if "slot" in s:
                db.execute(
                    "INSERT INTO schedule VALUES(%s,%s,%s,%s)",
                    (day, s["tech"], int(s["slot"]), i),
                )
            doc = dict(_id=f"{day}-{i}", day=str(day), customer=i, **s)
            db.execute(
                "INSERT INTO outbox(day,customer,payload) VALUES(%s,%s,%s)",
                (day, i, Jsonb(doc)),
            )


def flush():
    # Crash after upsert but before acknowledgement is safe to replay.
    with connect() as db, mongo() as client:
        for day, i, doc in db.execute(
            "SELECT day,customer,payload FROM outbox WHERE NOT sent FOR UPDATE SKIP LOCKED"
        ).fetchall():
            client.dispatch.events.replace_one({"_id": doc["_id"]}, doc, upsert=True)
            db.execute(
                "UPDATE outbox SET sent=true WHERE day=%s AND customer=%s", (day, i)
            )


def inspect(day):
    with connect() as db, mongo() as client:
        events = client.dispatch.events
        return dict(
            day=str(day),
            schedule=db.execute(Path("schedule.sql").read_text()).fetchall(),
            document=events.find_one({"day": str(day), "customer": 2}),
            review=list(
                events.find(
                    {"day": str(day), "human": True},
                    {"customer": 1, "status": 1, "reason": 1},
                )
            ),
            counts={
                t: db.execute("SELECT count(*) FROM " + t).fetchone()[0]
                for t in [
                    "customers",
                    "visits",
                    "technicians",
                    "waiting_list",
                    "responses",
                    "schedule",
                ]
            },
        )
