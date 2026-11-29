"""Duplicate check across the collections (Kaggle CPU session, no GPU quota).

Question: does a patient in UPenn-GBM or ds007045 also appear in BraTS 2021
(training archive, 1,251 cases), and does ds007045 overlap BraTS-Africa?
BraTS 2021 includes UPenn and UCSF data; UPenn-GBM has no BraTS IDs, so
duplicates must be found from the images.

Method (decided before seeing any result):
  * every scan is in the same cached form (brain bounding-box crop, z-score
    per sequence inside the brain; fedglio.preprocess_case / prep_tcia.py);
  * fingerprint = FLAIR and T1-Gd crops resampled to 32^3 (linear), each
    standardised; similarity = Pearson correlation of the concatenated
    fingerprints, maximum over the 8 axis flips (collections differ in voxel
    orientation); also reported: the physical crop size and tumour volumes;
  * positive control: UCSF-PDGM lists its BraTS 2021 ID in the metadata.
    The 262 UCSF scans in the BraTS 2021 training cohort must be found by the
    same method; their scores against their true match and against the best
    non-match give the decision threshold, which is then applied unchanged to
    UPenn and ds007045.
Outputs (/kaggle/working): fingerprint score tables per query collection
(top 5 BraTS matches per scan), control.json, summary.json.
"""
import csv, json, os, time
from pathlib import Path

import numpy as np

OUT = Path("/kaggle/working")
G = 32


def log(*a):
    print(time.strftime("%H:%M:%S"), *a, flush=True)


def fingerprint(img):
    from scipy.ndimage import zoom
    v = []
    for c in (3, 1):                      # FLAIR, T1-Gd (channel order T1, T1Gd, T2, FLAIR)
        x = img[c].astype(np.float32)
        x = zoom(x, [G / s for s in x.shape], order=1)[:G, :G, :G]
        x = (x - x.mean()) / (x.std() + 1e-8)
        v.append(x)
    return np.stack(v)                    # (2, G, G, G)


def flips(fp):
    for fx in (False, True):
        for fy in (False, True):
            for fz in (False, True):
                a = fp
                if fx: a = a[:, ::-1]
                if fy: a = a[:, :, ::-1]
                if fz: a = a[:, :, :, ::-1]
                yield (fx, fy, fz), np.ascontiguousarray(a).reshape(-1)


def load_set(cache, ids, lab_suffix="_lab.npy"):
    fps, info = [], []
    for k, cid in enumerate(ids, 1):
        img = np.load(cache / f"{cid}_img.npy", mmap_mode="r")
        meta = json.loads((cache / f"{cid}.json").read_text())
        lp = cache / f"{cid}{lab_suffix}"
        vol = None
        if lp.exists():
            lab = np.load(lp)
            vol = int((lab > 0).sum())
        sp = meta.get("spacing", [1, 1, 1])
        size_mm = [round(s * z, 1) for s, z in zip(img.shape[1:], sp)]
        fps.append(fingerprint(np.asarray(img)))
        info.append({"id": cid, "size_mm": size_mm, "tumour_vox": vol,
                     "tumour_ml": None if vol is None else round(vol * float(np.prod(sp)) / 1000, 2)})
        if k % 200 == 0:
            log(f"  {k}/{len(ids)} fingerprints")
    return np.stack(fps), info


def scores(q, r):
    """max-over-flips Pearson correlation, q (n, ...) vs r (m, ...) -> (n, m), flip index"""
    R = r.reshape(len(r), -1).astype(np.float32)
    R = (R - R.mean(1, keepdims=True)) / (R.std(1, keepdims=True) + 1e-8)
    best = np.full((len(q), len(r)), -2, np.float32); arg = np.zeros((len(q), len(r)), np.int8)
    for fi, flist in enumerate(zip(*[list(flips(x)) for x in q])):
        Q = np.stack([v for _, v in flist]).astype(np.float32)
        Q = (Q - Q.mean(1, keepdims=True)) / (Q.std(1, keepdims=True) + 1e-8)
        s = Q @ R.T / Q.shape[1]
        upd = s > best; best[upd] = s[upd]; arg[upd] = fi
    return best, arg


def top_table(name, qinfo, rinfo, S, A, k=5):
    rows = []
    for i, qi in enumerate(qinfo):
        order = np.argsort(-S[i])[:k]
        for rank, j in enumerate(order, 1):
            rows.append({"query": qi["id"], "rank": rank, "match": rinfo[j]["id"], "score": round(float(S[i, j]), 4),
                         "flip": int(A[i, j]), "query_size_mm": qi["size_mm"], "match_size_mm": rinfo[j]["size_mm"],
                         "query_tumour_ml": qi["tumour_ml"], "match_tumour_ml": rinfo[j]["tumour_ml"]})
    with open(OUT / f"top_{name}.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
    return rows


def main():
    import subprocess, sys
    subprocess.run([sys.executable, "-m", "pip", "install", "-q", "nibabel"], check=True)
    t0 = time.time()
    # --- Article 1 cache: BraTS 2021, ds007045, BraTS-Africa (same code as the GPU sessions)
    brats = get_brats21(log); get_ds007045(log)
    africa = find_input("BraTS-Africa")
    fets = Path("/tmp/fets_partitioning_1.csv"); fets.write_text(FETS_PARTITION_CSV)
    rows = federation_table(fets, brats, RAW / "ds007045" / "derivatives", africa)
    roots = {"brats21": brats, "ds007045": RAW / "ds007045", "africa": africa}
    build_cache(roots, [(r["source"], r["case"]) for r in rows], workers=os.cpu_count(), log=log)
    by = {}
    for r in rows:
        by.setdefault(r["source"], []).append(r["case"])
    log({k: len(v) for k, v in by.items()}, f"cache ready {time.time()-t0:.0f}s")
    # --- TCIA caches from the CPU prep sessions (kernel outputs mounted as inputs)
    def tcia(prefix):
        caches = sorted({p.parent for p in Path("/kaggle/input").rglob(f"{prefix}*_img.npy")})
        ids = sorted({p.name[:-8] for c in caches for p in c.glob(f"{prefix}*_img.npy")})
        where = {p.name[:-8]: p.parent for c in caches for p in c.glob(f"{prefix}*_img.npy")}
        return ids, where
    up_ids, up_where = tcia("UPENN-GBM-"); uc_ids, uc_where = tcia("UCSF-PDGM-")
    log(f"UPenn {len(up_ids)} scans, UCSF {len(uc_ids)} scans in the prep outputs")

    def load_tcia(ids, where):
        fps, info = [], []
        for d in sorted(set(where[i] for i in ids)):
            sub = [i for i in ids if where[i] == d]
            f, inf = load_set(d, sub); fps.append(f); info += inf
        order = {x["id"]: n for n, x in enumerate(info)}
        info = [info[order[i]] for i in ids]; F = np.concatenate(fps)[[order[i] for i in ids]]
        return F, info

    log("fingerprints: BraTS 2021"); Rb, Ib = load_set(CACHE, by["brats21"])
    log("fingerprints: BraTS-Africa"); Ra, Ia = load_set(CACHE, by["africa"])
    log("fingerprints: ds007045"); Qd, Id = load_set(CACHE, by["ds007045"])
    log("fingerprints: UCSF"); Qc, Ic = load_tcia(uc_ids, uc_where)
    log("fingerprints: UPenn"); Qu, Iu = load_tcia(up_ids, up_where)

    # --- positive control: UCSF scans with a BraTS 2021 training ID
    meta = list(csv.DictReader(open(OUT_META)))
    truth = {m["ID"]: m["BraTS21 ID"] for m in meta if m["BraTS21 Segmentation Cohort"] == "Training"}
    meta_ids = {m["ID"] for m in meta}
    log("scoring UCSF vs BraTS 2021"); Sc, Ac = scores(Qc, Rb)
    top_table("ucsf_vs_brats21", Ic, Ib, Sc, Ac)
    bid = {x["id"]: j for j, x in enumerate(Ib)}
    def ucsf_key(scan):
        # cache ids are file-name ids (UCSF-PDGM-0004, UCSF-PDGM-0429_FU003d); the metadata writes
        # baseline scans with three digits (UCSF-PDGM-004) and follow-ups with four
        if scan in truth or scan in meta_ids:
            return scan
        base = scan.split("_")[0]; p = base.split("-"); fu = scan[len(base):]
        return f"{p[0]}-{p[1]}-{int(p[2]):03d}{fu}"
    ctrl = []
    for i, x in enumerate(Ic):
        k = ucsf_key(x["id"])
        if k in truth and truth[k] in bid:
            j = bid[truth[k]]; s = Sc[i].copy(); true = float(s[j]); s[j] = -2
            ctrl.append({"ucsf": x["id"], "brats": truth[k], "true_score": true, "best_other": float(s.max()),
                         "rank_of_true": int((Sc[i] > true).sum()) + 1})
    unmatched = [x["id"] for x in Ic if ucsf_key(x["id"]) not in meta_ids]
    log("UCSF scans whose id is not in the metadata:", unmatched)
    # UCSF scans with no BraTS 2021 ID at all (not in training or validation): negative control
    no_brats = {m["ID"] for m in meta if not m["BraTS21 ID"]}
    nonmatch = [float(Sc[i].max()) for i, x in enumerate(Ic) if ucsf_key(x["id"]) in no_brats]
    ts = np.array([c["true_score"] for c in ctrl]); bo = np.array([c["best_other"] for c in ctrl])
    control = {"pairs": len(ctrl), "top1": int(sum(c["rank_of_true"] == 1 for c in ctrl)),
               "true_score_min": float(ts.min()), "true_score_p01": float(np.quantile(ts, 0.01)),
               "best_other_max": float(bo.max()),
               "ucsf_not_in_brats_training_best_max": float(max(nonmatch)) if nonmatch else None,
               "ucsf_not_in_brats_training_n": len(nonmatch)}
    with open(OUT / "control_pairs.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(ctrl[0])); w.writeheader(); w.writerows(ctrl)
    (OUT / "control.json").write_text(json.dumps(control, indent=1)); log("control", control)

    # --- the questions
    summary = {"control": control, "queries": {}}
    for name, Q, I, R, RI in [("upenn_vs_brats21", Qu, Iu, Rb, Ib), ("ds007045_vs_brats21", Qd, Id, Rb, Ib),
                              ("ds007045_vs_africa", Qd, Id, Ra, Ia)]:
        log("scoring", name); S, A = scores(Q, R); top_table(name, I, RI, S, A)
        b = S.max(1)
        summary["queries"][name] = {"n": len(I), "best_score_quantiles": {q: float(np.quantile(b, q)) for q in (0, .5, .9, .99, 1)},
                                    "n_above_true_score_min": int((b >= control["true_score_min"]).sum()),
                                    "n_above_best_other_max": int((b > control["best_other_max"]).sum())}
    (OUT / "summary.json").write_text(json.dumps(summary, indent=1)); log("summary", json.dumps(summary["queries"]))
    log(f"done in {time.time()-t0:.0f}s")


OUT_META = "/tmp/UCSF-PDGM-metadata_v5.csv"

if __name__ == "__main__":
    Path(OUT_META).write_text(UCSF_META_CSV)
    main()
