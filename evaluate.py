import json
from pathlib import Path

from language import classify
from test_agent import cases

evaluation = [
    ("fridge has stopped cooling", "cooling"),
    ("AC cooling issue", "cooling"),
    ("fan making strange noise", "noise"),
    ("मोटर शोर करती है", "noise"),
    ("washer leaking water", "leak"),
    ("नल से पानी टपकता है", "leak"),
    ("microwave has no power", "power"),
    ("मशीन चालू नहीं होती", "power"),
    ("drum rattles", "noise"),
    ("screen flickers", "unknown"),
]
if __name__ == "__main__":

    def save(name, data):
        Path("evidence", name + ".json").write_text(
            json.dumps(data, indent=2, ensure_ascii=False), encoding="utf8"
        )

    save("cases", cases())
    scores = [
        dict(text=x, gold=y, predicted=classify.invoke({"problem": x}).category)
        for x, y in evaluation
    ]
    save(
        "faults",
        dict(
            correct=sum(s["predicted"] == s["gold"] for s in scores),
            total=len(scores),
            constant_noise=sum(y == "noise" for x, y in evaluation),
            examples=scores,
        ),
    )
