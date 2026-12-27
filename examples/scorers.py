"""Two contracts for the same fixed-format invoice task."""


def smoke(expected, actual):
    return all(t in actual["tools"] for t in expected["tools"]) and (
        "$" not in expected["text"] or "$" in actual["text"]
    )


def exact(expected, actual):
    # Appropriate for this fixed template, not free-form prose.
    return expected["tools"] == actual["tools"] and expected["text"] == actual["text"]
