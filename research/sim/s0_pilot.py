"""S0: environment and data pipeline + timing pilot (Article 1).

Done when the pipeline runs end to end on 10 cases. Also measures what the
compute budget in Article 1 assumed (steps per second, GPU memory, inference
time), so later simulations are planned on measured numbers.

Outputs in /kaggle/working:
  federation.csv   every case: source, real site, hospital H01-H17/UNSEEN,
                   split, cropped shape, voxels per label
  s0_report.json   counts, checks, timings
"""
import csv, json, os, subprocess, sys, time
from pathlib import Path

OUT = Path(os.environ.get("FEDGLIO_OUT", "/kaggle/working"))
OUT.mkdir(parents=True, exist_ok=True)
REPORT = {"started": time.strftime("%Y-%m-%d %H:%M:%S")}
LOG = open(OUT / "s0_log.txt", "a")


def log(*a):
    s = " ".join(str(x) for x in a)
    print(s, flush=True)
    LOG.write(s + "\n"); LOG.flush()


def save():
    (OUT / "s0_report.json").write_text(json.dumps(REPORT, indent=1))


def main():
    subprocess.run([sys.executable, "-m", "pip", "install", "-q", "--no-deps", "monai==1.5.2", "nibabel"], check=True)
    import numpy as np, torch
    REPORT["env"] = {"torch": torch.__version__, "cuda": torch.cuda.is_available(),
                     "gpus": [torch.cuda.get_device_name(i) for i in range(torch.cuda.device_count())],
                     "cpus": os.cpu_count()}
    log("env", REPORT["env"])

    # ---- data -----------------------------------------------------------
    t0 = time.time()
    brats = get_brats21(log)
    ds = get_ds007045(log)
    africa = find_input("BraTS-Africa")
    log("BraTS-Africa input:", africa)
    fets = Path("/tmp/fets_partitioning_1.csv"); fets.write_text(FETS_PARTITION_CSV)
    rows = federation_table(fets, brats, RAW / "ds007045" / "derivatives", africa)
    by_src = {}
    for r in rows:
        by_src[r["source"]] = by_src.get(r["source"], 0) + 1
    REPORT["cases_found"] = by_src
    log("cases found", by_src)
    roots = {"brats21": brats, "ds007045": RAW / "ds007045", "africa": africa}
    metas = build_cache(roots, [(r["source"], r["case"]) for r in rows], workers=os.cpu_count(), log=log)
    metas = {m["case"]: m for m in metas}
    REPORT["data_seconds"] = round(time.time() - t0)
    rows = make_splits(rows, metas, seed=0)

    # ---- checks ---------------------------------------------------------
    expect = {"brats21": 1251, "ds007045": 363, "africa": 146}
    checks = {f"n_{k}": by_src.get(k, 0) == v for k, v in expect.items()}
    per_h = {}
    for r in rows:
        h = per_h.setdefault(r["hospital"], {"train": 0, "val": 0, "test": 0})
        h[r["split"]] += 1
    expect_h = {"H01": 511, "H02": 382, "H03": 47, "H04": 35, "H05": 35, "H06": 34, "H07": 33, "H08": 30,
                "H09": 144, "H10": 171, "H11": 110, "H12": 39, "H13": 14, "H14": 11, "H15": 8, "H16": 7, "H17": 3}
    checks["hospital_counts"] = all(sum(per_h.get(h, {}).values()) == n for h, n in expect_h.items())
    checks["every_hospital_has_test"] = all(v["test"] >= 1 for v in per_h.values())
    raw = {}
    for m in metas.values():
        raw.setdefault(m["source"], set()).update(m["raw_labels"])
    REPORT["raw_labels_by_source"] = {k: sorted(v) for k, v in raw.items()}
    checks["labels"] = raw.get("brats21", set()) <= {0, 1, 2, 4} and raw.get("ds007045", set()) <= {0, 1, 2, 3}
    sp = {}
    for m in metas.values():
        sp.setdefault(m["source"], set()).add(tuple(round(z, 3) for z in m["spacing"]))
    REPORT["spacings"] = {k: sorted(v) for k, v in sp.items()}
    empty = [m["case"] for m in metas.values() if m["vox_ncr"] + m["vox_ed"] + m["vox_et"] == 0]
    REPORT["empty_masks"] = empty
    REPORT["per_hospital"] = per_h
    REPORT["checks"] = checks
    shapes = np.array([m["shape"] for m in metas.values()])
    REPORT["crop_shape"] = {"min": shapes.min(0).tolist(), "median": np.median(shapes, 0).tolist(),
                            "max": shapes.max(0).tolist()}
    log("checks", checks); log("per hospital", per_h)
    with open(OUT / "federation.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["case", "source", "site", "hospital", "hospital_name", "split", "shape",
                    "vox_ncr", "vox_ed", "vox_et"])
        for r in rows:
            m = metas[r["case"]]
            w.writerow([r["case"], r["source"], r["site"], r["hospital"], H_NAMES[r["hospital"]], r["split"],
                        "x".join(map(str, m["shape"])), m["vox_ncr"], m["vox_ed"], m["vox_et"]])
    save()

    # ---- pipeline end to end on 10 cases ----------------------------------
    dev = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    tr10 = [r["case"] for r in rows if r["split"] == "train"][:: max(1, 1000 // 10)][:10]
    te2 = [r["case"] for r in rows if r["split"] == "test" and r["source"] == "ds007045"][:1] + \
          [r["case"] for r in rows if r["split"] == "test" and r["source"] == "brats21"][:1]
    loss_fn = DiceBCE()
    timings = {}
    for patch in (96, 128):
        torch.manual_seed(0)
        model = make_unet().to(dev)
        opt = torch.optim.AdamW(model.parameters(), lr=2e-4, weight_decay=1e-5)
        scaler = torch.amp.GradScaler("cuda")
        dl = torch.utils.data.DataLoader(PatchDataset(tr10, patch, 10_000), batch_size=2,
                                         num_workers=os.cpu_count(), persistent_workers=True)
        it = iter(dl)
        # data loader throughput alone
        t = time.time()
        for _ in range(20):
            next(it)
        load_s = (time.time() - t) / 20
        torch.cuda.reset_peak_memory_stats()
        losses = []
        n_warm, n_time = 10, 60
        for step in range(n_warm + n_time):
            if step == n_warm:
                torch.cuda.synchronize(); t = time.time()
            x, y = next(it)
            x, y = x.to(dev, non_blocking=True), y.to(dev, non_blocking=True)
            x, y = flip_pair(x, y)
            x = gpu_augment(x)
            model.train()
            with torch.autocast("cuda", dtype=torch.float16):
                out = model(x)
            loss = ds_loss(loss_fn, out.float(), regions(y))
            opt.zero_grad(set_to_none=True)
            scaler.scale(loss).backward()
            scaler.step(opt); scaler.update()
            losses.append(float(loss))
        torch.cuda.synchronize()
        sps = n_time / (time.time() - t)
        mem = torch.cuda.max_memory_allocated() / 2**30
        # inference + metrics on 2 test cases
        inf = []
        for cid in te2:
            img = np.load(CACHE / f"{cid}_img.npy"); lab = np.load(CACHE / f"{cid}_lab.npy")
            for tta in (False, True):
                torch.cuda.synchronize(); t = time.time()
                pred = predict(model, img, patch, tta=tta)
                torch.cuda.synchronize()
                inf.append({"case": cid, "tta": tta, "seconds": round(time.time() - t, 1),
                            "metrics": dice_hd95(pred, ref_regions(lab), metas[cid]["spacing"])})
        timings[patch] = {"steps_per_s": round(sps, 3), "loader_s_per_batch": round(load_s, 3),
                          "peak_gpu_gb": round(mem, 2), "loss_first": round(losses[0], 3),
                          "loss_last": round(float(np.mean(losses[-10:])), 3), "inference": inf}
        log(f"patch {patch}:", json.dumps(timings[patch]))
        del model, opt, dl, it
        torch.cuda.empty_cache()
        REPORT["timing"] = timings
        save()

    # ---- budget from measured speed ---------------------------------------
    steps_run = 150 * 8 * 50
    REPORT["budget"] = {f"patch{p}": {"hours_per_fed_run_1gpu": round(steps_run / v["steps_per_s"] / 3600, 1)}
                        for p, v in timings.items()}
    REPORT["pipeline_end_to_end_10_cases"] = True
    REPORT["finished"] = time.strftime("%Y-%m-%d %H:%M:%S")
    save()
    log("S0 done", json.dumps(REPORT["budget"]))


if __name__ == "__main__":
    main()
