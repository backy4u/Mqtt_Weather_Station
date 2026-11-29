"""Kaggle runner: prepare the full data cache once, then run up to two
simulations in parallel, one per T4 GPU (CUDA_VISIBLE_DEVICES=0 / 1).

Env/consts set by the builder:
  RUNS     list (max 2, one per GPU); each entry is {"name": ..., "cfg": {...}}
           or a list of such specs run one after another on that GPU
  RESUME   path pattern under /kaggle/input holding <name>/state.pt from a
           previous session (optional)
Outputs: /kaggle/working/<name>/{log.txt, state.pt, report.json,
         test_per_patient.csv, final_weights.pt}, federation.csv
"""
import glob, json, os, subprocess, sys, time
from pathlib import Path

OUT = Path(os.environ.get("FEDGLIO_OUT", "/kaggle/working"))
SESSION_TRAIN_H = 10.2  # from session start; data prep (~0.45 h) is inside this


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
        specs = json.loads(os.environ["FEDGLIO_WORKER"])
        specs = specs if isinstance(specs, list) else [specs]
        rows = json.loads(Path("/tmp/rows.json").read_text())
        deadline = float(os.environ["FEDGLIO_DEADLINE"])
        for spec in specs:
            out = OUT / spec["name"]; out.mkdir(parents=True, exist_ok=True)
            lf = open(out / "log.txt", "a")

            def log(*a, _n=spec["name"], _f=lf):
                s = time.strftime("%H:%M:%S ") + " ".join(str(x) for x in a)
                print(f"[{_n}] {s}", flush=True); _f.write(s + "\n"); _f.flush()
            cfg = dict(spec["cfg"])
            left_h = (deadline - time.time()) / 3600
            cfg["time_budget_h"] = min(cfg.get("time_budget_h", 10.0), left_h)
            if left_h < 0.25:
                log("no session time left; not started"); continue
            resume = None
            cands = sorted(glob.glob(f"/kaggle/input/**/{spec['name']}/state.pt", recursive=True))
            if len(cands) > 1:
                # several source kernels hold this run: take the most advanced state (rounds, then history length)
                import torch
                def progress(p):
                    st = torch.load(p, map_location="cpu", weights_only=False)
                    return (st.get("round", 0), len(st.get("personal") or {}), (st.get("partial") or {}).get("next", 0), len(st.get("history") or []))
                prog = {p: progress(p) for p in cands}
                log("several states found:", {p: v for p, v in prog.items()})
                resume = max(cands, key=lambda p: prog[p])
            elif cands:
                resume = cands[0]
            if resume:
                log("resume from", resume)
            res = run(cfg, rows, out, log, resume=resume)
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
    # training stops by this time so test evaluation still fits in Kaggle's 12 h limit
    deadline = t + SESSION_TRAIN_H * 3600
    procs = []
    for gpu, spec in enumerate(RUNS):
        env = {**os.environ, "CUDA_VISIBLE_DEVICES": str(gpu), "FEDGLIO_WORKER": json.dumps(spec),
               "FEDGLIO_NW": str(max(1, os.cpu_count() // len(RUNS))),
               "FEDGLIO_DEADLINE": str(deadline)}
        procs.append(subprocess.Popen([sys.executable, __file__], env=env))
    codes = [p.wait() for p in procs]
    print("worker exit codes", codes, flush=True)


if __name__ == "__main__":
    main()
