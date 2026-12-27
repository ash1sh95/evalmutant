"""Generate the public demo from packaged fixtures, never from user input."""

from pathlib import Path

from emkit import exact, refund, route
from emkit.reports import render
from evalmutant import audit

report = audit(refund(), route, include_outputs=True)
report["example"] = "refund"
report["comparison"] = dict(audit(refund(), exact), scorer="exact")
assert report["caught"] == 2 and report["comparison"]["caught"] == 9
out = Path("dist/playground")
out.mkdir(exist_ok=True, parents=True)
(out / "index.html").write_text(render(report, "route"), encoding="utf8")
