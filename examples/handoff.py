"""A synthetic document review caller. No model or application dependencies."""

import io
import json
import logging
import sys

from emkit.reliability import observe, reference


def adapter(raw, marker, draft):
    # Replace this block with a reviewed offline stub + real caller.
    # Keep capture private. Never write the raw log stream to the receipt.
    stream = io.StringIO()
    logger = logging.Logger("document-review", logging.INFO)  # noqa: LOG001 - isolated per probe
    logger.addHandler(logging.StreamHandler(stream))
    gate = reference(raw, marker, draft)["gate"]
    logger.info("Decision: %s", gate)
    response = {
        "status": gate,
        "complete": gate in ("PASS", "FAIL"),
        "published": gate == "PASS",
        "document": draft if gate == "PASS" else None,
    }
    # Record actual consumer fields, not what the adapter expected to see.
    return {
        "gate": gate,
        "caller": response.get("status"),
        "completed": response["complete"],
        "released": response["published"],
        "output": response["document"],
        "marker_seen": marker in stream.getvalue(),
    }


if __name__ == "__main__":
    json.dump(observe(adapter), sys.stdout)
