"""Build and push one Kaggle session (2x T4) for a runs file.

  python launch.py KERNEL_SLUG runs/<file>.json [--source backy4u/<kernel> ...] [--dry]

--source: earlier kernels whose outputs hold <run>/state.pt for runs to
resume (list only the most recent kernel per run). Kernel folders are written
under $FEDGLIO_KDIR (default ./kernels, kept out of git)."""
import argparse, json, os, subprocess, sys
from pathlib import Path

here = Path(__file__).parent
ap = argparse.ArgumentParser()
ap.add_argument("slug"); ap.add_argument("runs"); ap.add_argument("--source", nargs="*", default=[])
ap.add_argument("--dry", action="store_true")
a = ap.parse_args()
runs = json.loads(Path(a.runs).read_text())
assert 1 <= len(runs) <= 2, "one entry per GPU"
kd = Path(os.environ.get("FEDGLIO_KDIR", here / "kernels")) / a.slug
kd.mkdir(parents=True, exist_ok=True)
subprocess.run([sys.executable, str(here / "build_kernel.py"), str(here / "run_kernel.py"), str(kd / "run.py"), a.runs], check=True)
meta = {"id": f"backy4u/{a.slug}", "title": a.slug, "code_file": "run.py", "language": "python",
        "kernel_type": "script", "is_private": True, "enable_gpu": True, "enable_tpu": False,
        "machine_shape": "NvidiaTeslaT4", "enable_internet": True,
        "dataset_sources": ["dschettler8845/brats-2021-task1", "evgeniynn/brats-africa"],
        "competition_sources": [], "kernel_sources": a.source}
(kd / "kernel-metadata.json").write_text(json.dumps(meta, indent=1))
print(json.dumps(meta, indent=1))
if not a.dry:
    subprocess.run(["kaggle", "kernels", "push", "-p", str(kd)], check=True)
