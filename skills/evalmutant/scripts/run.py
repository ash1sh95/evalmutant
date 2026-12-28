"""Launch the bundled engine, repository checkout or installed Python package."""

import sys
from pathlib import Path

here = Path(__file__).resolve().parent
if (here / "evalmutant.py").is_file():
    sys.path.insert(0, str(here))
elif (
    here.parent.name == "evalmutant"
    and here.parent.parent.name == "skills"
    and (here.parent.parent.parent / "evalmutant.py").is_file()
):
    sys.path.insert(0, str(here.parents[2]))

if __name__ == "__main__":
    if sys.argv[1:2] == ["handoff"]:
        from emkit.reliability import main

        raise SystemExit(main(sys.argv[2:]))
    if sys.argv[1:2] == ["parity"]:
        from emkit.parity import main

        raise SystemExit(main(sys.argv[2:]))
    from evalmutant import main

    raise SystemExit(main())
