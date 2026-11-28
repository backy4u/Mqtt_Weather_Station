"""Bundle fedglio.py (+ fl.py) + embedded metadata + one script into a single
file for a Kaggle script kernel (Kaggle uploads only one code file).

  python build_kernel.py SCRIPT OUT [RUNS_JSON]
RUNS_JSON (optional) is embedded as the RUNS constant for run_kernel.py."""
import json, sys
from pathlib import Path
here = Path(__file__).parent
script, out = Path(sys.argv[1]), Path(sys.argv[2])
strip = lambda t: t.replace("from __future__ import annotations\n", "")
parts = [strip((here / "fedglio.py").read_text())]
if script.name == "run_kernel.py":
    parts.append(strip((here / "fl.py").read_text()))
fets = (here.parent / "data/metadata/fets_partitioning_1.csv").read_text()
consts = f"\n\nFETS_PARTITION_CSV = {fets!r}\n"
if len(sys.argv) > 3:
    consts += f"RUNS = {json.loads(Path(sys.argv[3]).read_text())!r}\n"
out.write_text("from __future__ import annotations\n" + "\n\n".join(parts) + consts + "\n\n" + script.read_text())
print("wrote", out, out.stat().st_size, "bytes")
