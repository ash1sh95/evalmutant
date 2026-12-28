"""Bundle just the offline evaluator, templates, skill instructions and license."""

import zipfile
from pathlib import Path

base = Path(__file__).resolve().parents[1]
skill = base / "skills/evalmutant"
out = base / "dist/evalmutant-skill.zip"
out.parent.mkdir(exist_ok=True)
with zipfile.ZipFile(out, "w", compression=zipfile.ZIP_DEFLATED) as archive:
    for name in ["SKILL.md", "references/contract.md", "references/advanced.md", "scripts/run.py"]:
        archive.write(skill / name, "evalmutant/" + name)
    for name in [
        "evalmutant.py",
        "emkit/__init__.py",
        "emkit/reports.py",
        "emkit/metric.py",
        "emkit/parity.py",
        "emkit/reliability.py",
        "emkit/parity.html",
        "emkit/promptfoo.json",
        "emkit/refund.json",
        "emkit/template.html",
    ]:
        archive.write(base / name, "evalmutant/scripts/" + name)
    archive.write(base / "LICENSE", "evalmutant/LICENSE")
    archive.write(base / "LICENSE-NOTES.md", "evalmutant/LICENSE-NOTES.md")
print(out)
