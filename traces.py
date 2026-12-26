"""Generate only the two synthetic review cases. Public sharing is opt-in."""

import getpass
import os
import time
import uuid

from langchain_core.tracers.langchain import wait_for_all_tracers
from langsmith import Client, tracing_context
from langsmith.utils import LangSmithError, LangSmithNotFoundError

from agent import run


class LocalOnly(Client):
    """Keep SDK RunTrees in memory. Discard transport calls from nested callbacks."""

    def create_run(self, *args, **kwargs):
        return None

    def update_run(self, *args, **kwargs):
        return None


def pair(on_end=None):
    ids = [uuid.uuid4(), uuid.uuid4()]
    result = run(
        ["1", "Fan making noise, near River Gate, 11 am", ""],
        langsmith_extra={"run_id": ids[0], "on_end": on_end},
    )
    if result["status"] != "scheduled":
        raise RuntimeError("Expected a successful dispatch")
    try:
        run(["1", "x" * 501, ""], langsmith_extra={"run_id": ids[1], "on_end": on_end})
    except ValueError as exc:
        print("Expected input rejection:", exc)
    else:
        raise RuntimeError("Input limit failed")
    return ids


def publish():
    workspace = os.getenv("LANGSMITH_WORKSPACE_ID", "").strip()
    if workspace:
        try:
            workspace = str(uuid.UUID(workspace))
        except ValueError:
            raise SystemExit("Invalid workspace ID. Use the UUID from Settings > General.") from None
    token = (
        os.getenv("LANGSMITH_API_KEY")
        or getpass.getpass("LangSmith API key (hidden, never saved): ").strip()
    )
    if not token:
        raise SystemExit("No key provided")
    try:
        client = Client(api_key=token, workspace_id=workspace or None)
        upload(client)
    except LangSmithError as exc:
        if "403" in str(exc) or "401" in str(exc):
            raise SystemExit(
                "LangSmith denied access. Check the region, workspace ID and personal "
                "token permissions. Tracing Only keys cannot read runs. "
                "If only sharing failed, check RepairDesk before retrying."
            ) from None
        raise SystemExit(f"LangSmith request failed ({type(exc).__name__}). Check RepairDesk.") from None


def upload(client):
    print("Using LangSmith endpoint", client.api_url)
    print("The next validation error is intentional for the failed trace.")
    with tracing_context(enabled=True, project_name="RepairDesk", client=client):
        ids = pair()
    wait_for_all_tracers()
    client.flush()
    for i, rid in enumerate(ids):
        for _ in range(20):
            try:
                trace = client.read_run(rid)
                if trace.end_time:
                    break
            except LangSmithNotFoundError:
                pass
            time.sleep(1)
        else:
            raise SystemExit(f"Check RepairDesk manually for {rid}")
        if bool(trace.error) != bool(i):
            raise SystemExit(f"Unexpected run status for {rid}")
        print("Verified", "failed" if i else "successful", rid)
    if (
        input("Share only these two synthetic traces publicly? Type YES: ").strip()
        == "YES"
    ):
        for label, rid in zip(["Success", "Failure"], ids):
            print(label, client.share_run(rid))


def local():
    """Export actual SDK RunTree fields without network access."""
    import json
    from pathlib import Path

    def safe(value):
        # Only serialize JSON primitives and containers from the synthetic calls.
        # Framework objects can contain callbacks or connection configuration.
        if isinstance(value, dict):
            return {str(k): safe(v) for k, v in value.items()}
        if isinstance(value, (tuple, list)):
            return [safe(v) for v in value]
        if value is None or isinstance(value, (str, int, float, bool)):
            return value
        return "<" + type(value).__name__ + ">"

    def summary(node):
        return dict(
            id=str(node.id),
            trace_id=str(node.trace_id),
            parent_run_id=str(node.parent_run_id) if node.parent_run_id else None,
            inputs=safe(node.inputs),
            outputs=safe(node.outputs),
            name=node.name,
            run_type=node.run_type,
            start=node.start_time.isoformat(),
            end=node.end_time.isoformat() if node.end_time else None,
            error=node.error.splitlines()[0] if node.error else None,
            children=[summary(c) for c in node.child_runs],
        )

    runs = []
    client = LocalOnly(api_url="http://127.0.0.1:1", auto_batch_tracing=False)
    with tracing_context(enabled="local", client=client):
        pair(runs.append)
    wait_for_all_tracers()
    assert len(runs) == 2 and not runs[0].error and runs[1].error
    for node, name in zip(runs, ["success", "failure"]):
        obj = summary(node)
        assert obj["trace_id"] == obj["id"]
        assert obj["end"] is not None
        Path("evidence", name + ".json").write_text(
            json.dumps(obj, ensure_ascii=False, indent=2, default=str), encoding="utf8"
        )


if __name__ == "__main__":
    local()
