# Minimal fixture

Save a JSON array of known-good cases. For a simple demonstration:

    [{"id":"shipping","expected":{"calls":[{"name":"quote","arguments":{"units":2}}]},"output":{"calls":[{"name":"quote","arguments":{"units":2}}]},"operators":["change_arg","drop_arg","drop_tool"]}]

Example reviewed adapter in checks.py for a contract that requires one quote with an exact integer quantity but permits unrelated metadata:

    def grade(expected, actual):
        calls = actual.get("calls", [])
        if len(calls) != 1 or calls[0]["name"] != "quote":
            return False
        units = calls[0]["arguments"].get("units")
        return type(units) is int and units == expected["calls"][0]["arguments"]["units"]

Use --scorer checks:grade from that directory. Try --scorer route --compare checks:grade first. A changed citation ID is not a claim about factual support, and a missing optional argument may be valid. Inspect all probes before setting a budget.
