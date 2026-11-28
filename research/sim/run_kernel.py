"""Kaggle runner: prepare the full data cache once, then run up to two
simulations in parallel, one per T4 GPU (CUDA_VISIBLE_DEVICES=0 / 1).

Env/consts set by the builder:
  RUNS     list of {"name": ..., "cfg": {...}}  (max 2)
  RESUME   path pattern under /kaggle/input holding <name>/state.pt from a
           previous session (optional)
Outputs: /kaggle/working/<name>/{log.txt, state.pt, report.json,
         test_per_patient.csv, final_weights.pt}, federation.csv
"""
import glob, json, os, subprocess, sys, time
from pathlib import Path

OUT = Path(os.environ.get("FEDGLIO_OUT", "/kaggle/working"))


def prepare(log):
    import numpy as np  # noqa: F401
    brats = get_brats21(log)
    get_ds007045(log)
    africa = find_input("BraTS-Africa")
    fets = Path("/tmp/fets_partitioning_1.csv"); fets.write_text(FETS_PARTITION_CSV)
    rows = federation_table(fets, brats, RAW / "ds007045" / "derivatives", africa)
    roots = {"brats21": brats, "ds007045": RAW / "ds007045", "africa": africa}
    metas = build_cache(roots, [(r["source"], r["case"]) for r in rows], workers=os.cpu_count(), log=log)
    metas = {m["case"]: m for m in metas}
    rows = make_splits(rows, metas, seed=0)
    n = {}
    for r in rows:
        n[r["source"]] = n.get(r["source"], 0) + 1
    assert n == {"brats21": 1251, "ds007045": 363, "africa": 146}, n
    return rows


def main():
    if os.environ.get("FEDGLIO_WORKER"):
        spec = json.loads(os.environ["FEDGLIO_WORKER"])
        rows = json.loads(Path("/tmp/rows.json").read_text())
        out = OUT / spec["name"]; out.mkdir(parents=True, exist_ok=True)
        lf = open(out / "log.txt", "a")

        def log(*a):
            s = time.strftime("%H:%M:%S ") + " ".join(str(x) for x in a)
            print(f"[{spec['name']}] {s}", flush=True); lf.write(s + "\n"); lf.flush()
        resume = None
        for p in glob.glob(f"/kaggle/input/**/{spec['name']}/state.pt", recursive=True):
            resume = p
        if resume:
            log("resume from", resume)
        res = run(spec["cfg"], rows, out, log, resume=resume)
        log("RESULT", json.dumps(res, default=str))
        return
    subprocess.run([sys.executable, "-m", "pip", "install", "-q", "--no-deps", "monai==1.5.2", "nibabel"], check=True)
    t = time.time()
    rows = prepare(print)
    Path("/tmp/rows.json").write_text(json.dumps(rows))
    import csv
    with open(OUT / "federation.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
    print(f"data ready in {time.time()-t:.0f}s", flush=True)
    procs = []
    for gpu, spec in enumerate(RUNS):
        env = {**os.environ, "CUDA_VISIBLE_DEVICES": str(gpu), "FEDGLIO_WORKER": json.dumps(spec),
               "FEDGLIO_NW": str(max(1, os.cpu_count() // len(RUNS)))}
        procs.append(subprocess.Popen([sys.executable, __file__], env=env))
    codes = [p.wait() for p in procs]
    print("worker exit codes", codes, flush=True)


if __name__ == "__main__":
    main()
