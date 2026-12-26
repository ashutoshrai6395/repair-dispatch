import re
from typing import TypedDict

from langgraph.graph import END, START, StateGraph
from langsmith import traceable

from grounded import answer
from language import classify, extract, times

MENU = "Press 1 to confirm tomorrow’s visit, 2 to cancel, 3 to reschedule."
ASK = "What is the appliance problem, nearby landmark and preferred time? / समस्या, पास की जगह और समय बताएं।"
SLOTS = ["09", "11", "14", "16"]
TECHS = ["Asha", "Kabir", "Meera"]
NAMES = [
    "Anu",
    "Dev",
    "Ira",
    "Jai",
    "Kavi",
    "Leela",
    "Maya",
    "Neel",
    "Omi",
    "Pari",
    "Ravi",
    "Sia",
    "Tara",
    "Ved",
]
ORIGINAL = ["09"] * 3 + ["11"] * 3 + ["14"] * 3 + ["16"]
WAIT = ["11", "14", "09", "16"]


class State(TypedDict, total=False):
    key: str
    text: str
    question: str
    messages: list
    status: str
    reason: str
    details: dict
    prediction: dict
    evidence: list
    human: bool
    optout: bool
    urgent: bool
    original: str
    available: list
    slot: str
    tech: str


def result(status, reason):
    return dict(status=status, reason=reason)


def call(s):
    key = s["key"]
    text = " ".join([key, s["text"], s["question"]]).lower()
    stop = bool(
        re.search(
            r"do not call|don.t call|stop calling|never call|no more calls|फोन मत|कॉल मत|कॉल न करें|call mat",
            text,
        )
    )
    risk = bool(
        re.search(
            "burning|smoke|sparks?|electric shock|fire|जलने|जल रहा|धुआ|चिंगारी|करंट|jalne",
            text,
        )
    )
    reply = {
        "1": "Thanks for confirming.",
        "2": "Your visit is cancelled.",
        "3": "Let’s check another time.",
    }.get(key, "Invalid key. We could not confirm." if key else "No answer.")
    if stop:
        reply = "We will stop calling."
    if risk:
        reply = "Urgent report received. Escalating immediately."
    return dict(
        messages=[MENU, key or "[no answer]"]
        + ([ASK, s["text"]] if (risk or stop) and key in ("1", "3") else [])
        + [reply],
        optout=stop,
        urgent=risk,
    )


def detail(s):
    text = s["text"]
    q = s["question"]
    messages = s["messages"] + [ASK, text or "[silence]"]
    if "?" in text and not q:
        q = text
    evidence = answer(q) if q else []
    if q:
        messages += [
            q,
            evidence[0]["answer"]
            if evidence
            else "I don’t know. I will pass this to a person.",
        ]
    try:
        d = extract.invoke({"text": text})
        if d.slot and times(text) != [d.slot]:
            d.slot = None
        for field in ("problem", "landmark"):
            if getattr(d, field) and getattr(d, field).lower() not in text.lower():
                setattr(d, field, None)
        pred = classify.invoke({"problem": d.problem or ""})
        return dict(
            messages=messages,
            details=d.model_dump(),
            prediction=pred.model_dump(),
            evidence=evidence,
        )
    except Exception as exc:
        return dict(
            messages=messages,
            details={},
            evidence=evidence,
            reason="Extraction unavailable: " + type(exc).__name__,
        )


def decide(s):
    k = s["key"]
    t = s["text"].lower()
    if s["urgent"]:
        return result("urgent", "Possible hazard. Immediate human review.")
    if s["optout"]:
        return result("suppressed", "Do not call. Review booking without calling.")
    if k == "2":
        return result("cancelled", "Customer cancelled. Release slot.")
    if not k:
        return result("no_answer", "No answer. Hold for follow-up.")
    if k not in ("1", "3"):
        return result("invalid", "Wrong key. Confirmation required.")
    if re.search(
        "not be home|not home|won.t be home|unavailable|cancel|not available|घर पर नहीं|घर नहीं|नहीं रहू",
        t,
    ):
        return result("withdrawn", "Availability withdrawn. Clarify before dispatch.")
    if (s["question"] or "?" in t) and not s.get("evidence"):
        return result("unknown", "FAQ has no verified answer. Request human response.")
    if s.get("reason"):
        return result("review", s["reason"])
    d = s["details"]
    slot = d.get("slot")
    if not slot or re.search(
        "maybe|perhaps|after lunch|शायद|day after|next week|परसों|instead|except|not at",
        t,
    ):
        return result("unclear", "Need one definite time tomorrow.")
    if not d.get("landmark") or s["prediction"]["category"] == "unknown":
        return result("incomplete", "Verify landmark or fault before dispatch.")
    if k == "3" and slot == s["original"]:
        return result("unclear", "Reschedule needs a different time.")
    if slot not in s["available"]:
        return result("full", "Requested slot full. Ask before changing time.")
    return dict(
        slot=slot,
        **result("scheduled", "Requested time available and details verified."),
    )


def handoff(s):
    return dict(human=True, messages=s["messages"] + [s["reason"]])


g = StateGraph(State)
for fn in (call, detail, decide, handoff):
    g.add_node(fn.__name__, fn)
g.add_edge(START, "call")
g.add_conditional_edges(
    "call",
    lambda s: (
        "detail"
        if s["key"] in ("1", "3") and not (s["urgent"] or s["optout"])
        else "decide"
    ),
    ["detail", "decide"],
)
g.add_edge("detail", "decide")
g.add_conditional_edges(
    "decide",
    lambda s: END if s["status"] in ("scheduled", "cancelled") else "handoff",
    ["handoff", END],
)
g.add_edge("handoff", END)
graph = g.compile()


@traceable(name="repair-call")
def run(row, original="11", available=None):
    if (
        not isinstance(row, list)
        or len(row) != 3
        or any(not isinstance(x, str) or len(x) > 500 for x in row)
    ):
        raise ValueError("Expected three strings up to 500 characters")
    key, text, q = [x.strip() for x in row]
    s = graph.invoke(
        dict(
            key=key,
            text=text,
            question=q,
            original=original,
            available=SLOTS if available is None else available,
            human=False,
        )
    )
    if s["status"] == "scheduled":
        s["messages"].append("Booked for " + s["slot"] + ":00.")
    return s


def plan(rows):
    if len(rows) != 10:
        raise ValueError("Expected ten calls")
    # Keep every unresolved visit reserved. Process moves in booking order.
    free = {h: 3 - ORIGINAL.count(h) for h in SLOTS}
    output = [None] * 10
    order = sorted(range(10), key=lambda i: rows[i][0] != "2")
    for i in order:
        row, old = rows[i], ORIGINAL[i]
        free[old] += 1
        s = run(row, old, [h for h in SLOTS if free[h]])
        if s["status"] != "cancelled":
            free[s.get("slot", old)] -= 1
        output[i] = s
    for h in WAIT:
        if free[h]:
            free[h] -= 1
            output.append(
                dict(
                    slot=h,
                    human=False,
                    **result("promoted", "Preconfirmed FIFO match for open capacity."),
                )
            )
        else:
            output.append(
                dict(
                    human=False,
                    **result("waiting", "No available time matching preference."),
                )
            )
    for h in SLOTS:
        jobs = [s for s in output if s.get("slot") == h]
        assert len(jobs) <= len(TECHS)
        for tech, s in zip(TECHS, jobs):
            s["tech"] = tech
    return output
