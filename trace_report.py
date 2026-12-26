"""Validate parent links and render the two local LangSmith SDK exports."""
import json
from datetime import datetime
from pathlib import Path

folder = Path("evidence")
lines = [
    "# LangSmith trace review",
    "",
    "Local SDK exports from two mock calls. Timings describe this run only. "
    "Nested timings overlap. Public LangSmith dashboard links require a separate authenticated run.",
    "",
]


def rows(node, root_id, parent=None, depth=0):
    assert node["trace_id"] == root_id and node["parent_run_id"] == parent
    elapsed = datetime.fromisoformat(node["end"]) - datetime.fromisoformat(node["start"])
    assert elapsed.total_seconds() >= 0
    ms = elapsed.total_seconds() * 1000
    status = "Failed" if node["error"] else "OK"
    lines.append(f"| {depth} | {node['name']} | {node['run_type']} | {ms:.2f} | {status} |")
    for child in node["children"]:
        rows(child, root_id, node["id"], depth + 1)


for name, title in [("success", "Confirmed visit"), ("failure", "Rejected input")]:
    node = json.loads((folder / f"{name}.json").read_text(encoding="utf8"))
    if name == "success":
        assert node["outputs"]["status"] == "scheduled" and not node["error"]
        note = "Key 1 confirmed a noisy fan near River Gate. The agent scheduled the visit for 11 am."
    else:
        assert len(node["inputs"]["row"][1]) == 501 and "ValueError" in node["error"]
        note = "A 501-character reply exceeded the 500-character limit. Validation failed before scheduling. This was an intentional boundary test."
    lines.extend([
        f"## {title}", "", note, "",
        f"[Inspect the JSON export]({name}.json) · Run `{node['id']}`", "",
        "| Depth | Step | Type | Milliseconds | Result |",
        "|---:|---|---|---:|---|",
    ])
    rows(node, node["id"])
    lines.append("")

(folder / "traces.md").write_text("\n".join(lines), encoding="utf8")
