"""Bundle fedglio.py + embedded metadata + one simulation script into a single
file for a Kaggle script kernel (Kaggle uploads only one code file)."""
import sys
from pathlib import Path
here = Path(__file__).parent
script, out = Path(sys.argv[1]), Path(sys.argv[2])
lib = (here / "fedglio.py").read_text().replace("from __future__ import annotations\n", "")
fets = (here.parent / "data/metadata/fets_partitioning_1.csv").read_text()
body = script.read_text()
out.write_text("from __future__ import annotations\n" + lib +
               f"\n\nFETS_PARTITION_CSV = {fets!r}\n\n" + body)
print("wrote", out, out.stat().st_size, "bytes")
