"""Generate the public demo from packaged fixtures, never from user input."""

from pathlib import Path
from shutil import copy

from identity import cube

from emkit import exact, refund, route
from emkit.reports import render
from evalmutant import audit


def amount(expected, actual):
    """For this one-call fixture, require the route and integer refund amount."""
    if not route(expected, actual):
        return False
    cents = actual["calls"][0].get("arguments", {}).get("amount_cents")
    return type(cents) is int and cents == expected["calls"][0]["arguments"]["amount_cents"]


report = audit(refund(), route, include_outputs=True)
report["example"] = "refund"
report["amount"] = audit(refund(), amount)
report["comparison"] = dict(audit(refund(), exact), scorer="exact")
assert [r["caught"] for r in (report, report["amount"], report["comparison"])] == [2, 4, 9]
for other in (report["amount"], report["comparison"]):
    assert [r["mutation"] for r in report["results"]] == [r["mutation"] for r in other["results"]]
out = Path("dist/playground")
out.mkdir(exist_ok=True, parents=True)
brand = Path("docs/brand")
for asset in ("manrope.woff2", "manrope-license.txt"):
    copy(brand / asset, out)


def load(name):
    return (brand / name).read_text(encoding="utf8")


def replace_section(page, start, end, value):
    left = page.index(start)
    return page[:left] + value + "\n" + page[page.index(end, left) :]


page = render(report, "route")
page = replace_section(
    page,
    "<title>",
    "<style>",
    """<title>EvalMutant | Test your AI tests</title>
<meta name="description" content="Would your AI evaluation catch a one-cent refund error? Compare three scorers on nine synthetic edits, then run EvalMutant offline.">""",
)
page = page.replace("</style>", load("product.css") + "</style>")
hero = load("hero.html").replace("__CHANGED__", cube(14)).replace("__ALIGNED__", cube(0))
page = replace_section(page, "<header>", '<div class="meter"', hero)
page = replace_section(page, "<footer>", "<noscript>", load("install.html"))
page = replace_section(page, "if(data.example===", "let mode=", load("product.js"))
page = page.replace("(i?'Exact JSON':'Route only')", "labels[i]")
page = page.replace("selected=i;", "selected=i;syncCube(reports[mode].results[i]);")
page = page.replace("else{text('name','No matching", "else{syncCube(null);text('name','No matching")
(out / "index.html").write_text(page, encoding="utf8")
