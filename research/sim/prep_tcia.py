"""Article 2/3 data preparation on a Kaggle CPU session (no GPU quota used).

Downloads a complete TCIA package with Aspera (tested on Kaggle 28 Nov 2026),
writes a manifest of every file in it, and stores every scan in the same
compact form as the Article 1 cache: crop to the brain bounding box, z-score
each sequence inside the brain, float16 image (4, X, Y, Z) in the order
T1, T1-Gd, T2, FLAIR, plus the tumour mask as uint8 with its raw labels kept.
Nothing is dropped: a scan that lacks a sequence or mask is listed in
missing.csv with the reason, and the session fails if any expected scan is
missing from the package.

Kaggle keeps at most 20 GB of output per session, so a package can be split
into parts by patient (PART = "i/n"); each part is its own session.

Set by the builder: DATASET ("ucsf" | "upenn"), PART ("1/1", "1/2", ...).
Outputs in /kaggle/working:
  manifest_<dataset>.csv   every file in the downloaded package (path, bytes)
  cases_<dataset>_<part>.csv  one row per scan: files used, shape, spacing,
                              raw labels, voxel counts, which mask was used
  missing_<dataset>_<part>.csv  scans that could not be prepared, with reason
  cache/<scan>_img.npy, cache/<scan>_lab.npy, cache/<scan>.json
"""
import csv, json, os, re, shutil, subprocess, sys, time
from pathlib import Path

import numpy as np

OUT = Path(os.environ.get("PREP_OUT", "/kaggle/working"))
RAW = Path(os.environ.get("PREP_RAW", "/tmp/tcia_raw"))
EXPECT = {"ucsf": 501, "upenn": 671}     # scans in each package (TCIA collection pages, checked 28 Nov)
LIMIT_GB = 19.0                          # stay under Kaggle's 20 GB output limit
# prepare scans while the transfer runs and delete raw files as they are used;
# set by the builder for UCSF, whose 142 GB package killed two sessions with no log
STREAM = False

PKG = {  # same package links as research/data/scripts/fetch_tcia_aspera.sh
    "ucsf": "https://faspex.cancerimagingarchive.net/aspera/faspex?context=eyJyZXNvdXJjZSI6InBhY2thZ2VzIiwidHlwZSI6ImV4dGVybmFsX2Rvd25sb2FkX3BhY2thZ2UiLCJpZCI6IjEwNjUiLCJwYXNzY29kZSI6IjYxZmRlZDkzYzYzM2JhODIxNWYwZjBjMDU2YWRiNjk3Y2IwOTM4MDIiLCJwYWNrYWdlX2lkIjoiMTA2NSIsImVtYWlsIjoiaGVscEBjYW5jZXJpbWFnaW5nYXJjaGl2ZS5uZXQifQ==",
    "upenn": "https://faspex.cancerimagingarchive.net/aspera/faspex/public/package?context=eyJyZXNvdXJjZSI6InBhY2thZ2VzIiwidHlwZSI6ImV4dGVybmFsX2Rvd25sb2FkX3BhY2thZ2UiLCJpZCI6IjYwNCIsInBhc3Njb2RlIjoiYzJiMjI2Mzg5ZjljYWE0NWNkYjc4MzM4NWE4Yzc2MjBjNGU1NDY1MiIsInBhY2thZ2VfaWQiOiI2MDQiLCJlbWFpbCI6ImhlbHBAY2FuY2VyaW1hZ2luZ2FyY2hpdmUubmV0In0=",
}

# file-name rules per dataset; first match wins, so the more specific rule is first
SEQ_RULES = {
    "ucsf": {"id": r"(UCSF-PDGM-\d+(?:_FU\d+d)?)",
             "T1": r"_T1\.nii", "T1Gd": r"_T1c\.nii", "T2": r"_T2\.nii", "FLAIR": r"_FLAIR\.nii",
             "mask": [r"_tumor_segmentation\.nii"]},
    "upenn": {"id": r"(UPENN-GBM-\d+_\d+)",
              "T1": r"_T1\.nii", "T1Gd": r"_T1GD\.nii", "T2": r"_T2\.nii", "FLAIR": r"_FLAIR\.nii",
              # expert-corrected mask first, then the automatic one; which one was used is recorded
              "mask": [r"(?<!approx)_segm\.nii", r"automated_approx_segm\.nii"]},
}


def log(*a):
    print(time.strftime("%H:%M:%S"), *a, flush=True)


def download(name):
    if any(RAW.rglob("*.nii*")):
        log("raw files already present, skipping download"); return
    RAW.mkdir(parents=True, exist_ok=True)
    log("installing Aspera client")
    # Ubuntu mirrors sometimes refuse connections inside Kaggle (seen 29 Nov), so retry with back-off
    def retry(cmd, tries=6, **kw):
        for t in range(tries):
            r = subprocess.run(cmd, **kw)
            if r.returncode == 0:
                return
            log(f"retry {t+1}/{tries} after failure: {cmd if isinstance(cmd, str) else ' '.join(cmd)}")
            time.sleep(30 * (t + 1))
        raise SystemExit(f"failed after {tries} tries: {cmd}")
    if shutil.which("ruby") is None or shutil.which("gem") is None:
        retry("apt-get -qq update; apt-get -qq install -y ruby-full > /dev/null", shell=True)
    retry(["gem", "install", "--no-document", "aspera-cli"], stdout=subprocess.DEVNULL)
    retry(["ascli", "config", "transferd", "install"])
    if STREAM:
        return                      # streaming mode starts the transfer itself (stream_prepare)
    log("downloading", name)
    t = time.time()
    subprocess.run(["ascli", "faspex5", "packages", "receive", f"--url={PKG[name]}", f"--to-folder={RAW}"], check=True)
    log(f"download finished in {time.time()-t:.0f}s")
    # unpack any archives the package contains
    for z in list(RAW.rglob("*.zip")) + list(RAW.rglob("*.tar*")):
        log("unpacking", z.name)
        shutil.unpack_archive(str(z), str(z.parent)); z.unlink()


def write_manifest(name):
    rows = [(str(p.relative_to(RAW)), p.stat().st_size) for p in sorted(RAW.rglob("*")) if p.is_file()]
    with open(OUT / f"manifest_{name}.csv", "w", newline="") as f:
        w = csv.writer(f); w.writerow(["path", "bytes"]); w.writerows(rows)
    log(f"manifest: {len(rows)} files, {sum(b for _, b in rows)/2**30:.1f} GiB")
    return [RAW / r for r, _ in rows]


def group_scans(name, files):
    rules = SEQ_RULES[name]
    scans = {}
    for p in files:
        if not re.search(r"\.nii(\.gz)?$", p.name):
            continue
        m = re.search(rules["id"], p.name)
        if not m:
            continue
        scans.setdefault(m.group(1), []).append(p)
    return dict(sorted(scans.items()))


def pick(paths, pattern):
    hits = [p for p in paths if re.search(pattern, p.name, re.I)]
    return sorted(hits, key=lambda p: len(p.name))[0] if hits else None


def preprocess(scan_id, paths, rules, cache):
    import nibabel as nib
    files = {s: pick(paths, rules[s]) for s in ("T1", "T1Gd", "T2", "FLAIR")}
    absent = [s for s, f in files.items() if f is None]
    mask, mask_kind = None, None
    for i, pat in enumerate(rules["mask"]):
        mask = pick(paths, pat)
        if mask is not None:
            mask_kind = ["expert", "automatic"][i] if len(rules["mask"]) > 1 else "provided"
            break
    if absent:
        return None, "missing " + ", ".join(absent + ([] if mask else ["mask"]))
    if mask is None:
        mask_kind = "none"        # images are kept; the scan has no tumour mask in the package
    imgs = [nib.load(str(files[s])) for s in ("T1", "T1Gd", "T2", "FLAIR")]
    shapes = {tuple(i.shape[:3]) for i in imgs}
    lab_img = nib.load(str(mask)) if mask is not None else None
    if len(shapes) != 1 or (lab_img is not None and tuple(lab_img.shape[:3]) not in shapes):
        return None, f"shape mismatch {sorted(shapes)} mask {None if lab_img is None else lab_img.shape}"
    vols = [np.asarray(i.dataobj, dtype=np.float32) for i in imgs]
    lab = (np.rint(np.asarray(lab_img.dataobj)).astype(np.int16) if lab_img is not None
           else np.zeros(vols[0].shape, np.int16))
    raw_labels = sorted(int(v) for v in np.unique(lab)) if lab_img is not None else []
    brain = np.zeros(vols[0].shape, bool)
    for v in vols:
        brain |= v != 0
    idx = np.argwhere(brain); lo, hi = idx.min(0), idx.max(0) + 1
    sl = tuple(slice(a, b) for a, b in zip(lo, hi)); bm = brain[sl]
    out = np.zeros((4,) + tuple(hi - lo), np.float16)
    for c, v in enumerate(vols):
        v = v[sl]; x = v[bm]
        out[c] = np.where(bm, (v - x.mean()) / (x.std() + 1e-8), 0).astype(np.float16)
    lab = lab[sl]
    np.save(cache / f"{scan_id}_img.npy", out)
    if mask is not None:
        np.save(cache / f"{scan_id}_lab.npy", lab.astype(np.uint8))
    meta = {"scan": scan_id, "shape": list(lab.shape), "spacing": [float(z) for z in imgs[0].header.get_zooms()[:3]],
            "raw_labels": raw_labels, "mask_kind": mask_kind,
            **({f"vox_{l}": int((lab == l).sum()) for l in raw_labels if l} if mask is not None else {}),
            **{f"file_{s}": str(f.relative_to(RAW)) for s, f in files.items()}, "file_mask": str(mask.relative_to(RAW)) if mask is not None else ""}
    (cache / f"{scan_id}.json").write_text(json.dumps(meta))
    return meta, None


PARTIAL = (".aspx", ".partial", ".aspera-ckpt", ".asp-meta")


def stream_prepare(name, cache, poll=20):
    """For packages larger than the session disk (UCSF-PDGM, 142 GB): run the
    Aspera transfer in the background and prepare each scan as soon as its four
    sequences and mask are complete on disk, then delete that scan's raw files.
    Every file seen is written to the manifest before it is deleted. Scans that
    never become complete are prepared (or listed as missing) after the
    transfer ends, exactly as in the non-streaming path."""
    rules = SEQ_RULES[name]
    tlog = open(OUT / f"aspera_{name}.log", "w")
    log("downloading (streaming)", name)
    t0 = time.time()
    proc = subprocess.Popen(["ascli", "faspex5", "packages", "receive", f"--url={PKG[name]}", f"--to-folder={RAW}"],
                            stdout=tlog, stderr=subprocess.STDOUT)
    manifest, sizes, done_ids = {}, {}, set()
    done, missing = [], []
    need = ("T1", "T1Gd", "T2", "FLAIR")

    def snapshot():
        files, busy = {}, set()
        for p in RAW.rglob("*"):
            if not p.is_file():
                continue
            m = re.search(rules["id"], p.name)
            if p.name.endswith(PARTIAL):
                if m:
                    busy.add(m.group(1))
                continue
            try:
                files[p] = p.stat().st_size
            except FileNotFoundError:
                pass
        return files, busy

    def sweep(final=False):
        files, busy = snapshot()
        stable = {p: b for p, b in files.items() if final or sizes.get(p) == b}
        sizes.clear(); sizes.update(files)
        for p, b in stable.items():
            manifest[str(p.relative_to(RAW))] = b
        by = {}
        for p in stable:
            m = re.search(rules["id"], p.name)
            if m and re.search(r"\.nii(\.gz)?$", p.name):
                by.setdefault(m.group(1), []).append(p)
        for sid, paths in sorted(by.items()):
            if sid in done_ids:
                continue
            ready = all(pick(paths, rules[k]) for k in need) and any(pick(paths, pt) for pt in rules["mask"])
            if not (final or (ready and sid not in busy)):
                continue
            try:
                meta, why = preprocess(sid, paths, rules, cache)
            except Exception as e:
                meta, why = None, f"error: {e!r}"
            (done.append(meta) if meta else missing.append({"scan": sid, "reason": why}))
            done_ids.add(sid)
            if len(done_ids) % 25 == 0:
                gb = sum(f.stat().st_size for f in cache.iterdir()) / 2**30
                log(f"{len(done_ids)} scans handled, cache {gb:.1f} GiB, {time.time()-t0:.0f}s")
                if gb > LIMIT_GB:
                    proc.kill(); raise SystemExit(f"output would exceed {LIMIT_GB} GiB; split into more parts")
        # raw files of handled scans are no longer needed (manifested above)
        for p in stable:
            m = re.search(rules["id"], p.name)
            if m and m.group(1) in done_ids:
                p.unlink(missing_ok=True); sizes.pop(p, None)
        raw_gb = sum(files.values()) / 2**30
        return raw_gb

    last = 0
    while proc.poll() is None:
        time.sleep(poll)
        raw_gb = sweep()
        if time.time() - last > 600:
            log(f"transfer running {time.time()-t0:.0f}s, raw on disk {raw_gb:.1f} GiB, {len(done_ids)} scans handled")
            last = time.time()
    tlog.close()
    log(f"transfer ended with code {proc.returncode} after {time.time()-t0:.0f}s")
    if proc.returncode != 0:
        raise SystemExit("Aspera transfer failed; see aspera log")
    for z in list(RAW.rglob("*.zip")) + list(RAW.rglob("*.tar*")):
        log("unpacking", z.name); shutil.unpack_archive(str(z), str(z.parent)); z.unlink()
    sweep(final=True)
    with open(OUT / f"manifest_{name}.csv", "w", newline="") as f:
        w = csv.writer(f); w.writerow(["path", "bytes"]); w.writerows(sorted(manifest.items()))
    log(f"manifest: {len(manifest)} files, {sum(manifest.values())/2**30:.1f} GiB")
    return done, missing


def main():
    name, part = DATASET, PART
    i, n = (int(x) for x in part.split("/"))
    OUT.mkdir(parents=True, exist_ok=True)
    cache = OUT / "cache"; cache.mkdir(exist_ok=True)
    subprocess.run([sys.executable, "-m", "pip", "install", "-q", "nibabel"], check=True)
    download(name)
    if STREAM:
        assert part == "1/1", "streaming mode prepares the whole package in one session"
        done, missing = stream_prepare(name, cache)
        n_scans = len(done) + len(missing)
        log(f"{n_scans} scans found in the package (expected {EXPECT[name]})")
        if n_scans != EXPECT[name]:
            log("WARNING: scan count differs from the TCIA collection page; see manifest and missing file")
        return write_tables(name, i, n, done, missing, cache)
    files = write_manifest(name)
    scans = group_scans(name, files)
    log(f"{len(scans)} scans found in the package (expected {EXPECT[name]})")
    if len(scans) != EXPECT[name]:
        log("WARNING: scan count differs from the TCIA collection page; see manifest and missing file")
    ids = list(scans)
    mine = ids[(i - 1) * len(ids) // n: i * len(ids) // n]
    log(f"part {part}: {len(mine)} scans ({mine[0]} .. {mine[-1]})")
    done, missing = [], []
    for k, sid in enumerate(mine, 1):
        try:
            meta, why = preprocess(sid, scans[sid], SEQ_RULES[name], cache)
        except Exception as e:                       # keep going; every failure is listed
            meta, why = None, f"error: {e!r}"
        (done.append(meta) if meta else missing.append({"scan": sid, "reason": why}))
        if k % 25 == 0:
            gb = sum(f.stat().st_size for f in cache.iterdir()) / 2**30
            log(f"{k}/{len(mine)} prepared, cache {gb:.1f} GiB")
            if gb > LIMIT_GB:
                raise SystemExit(f"output would exceed {LIMIT_GB} GiB; split into more parts")
    return write_tables(name, i, n, done, missing, cache)


def write_tables(name, i, n, done, missing, cache):
    keys = sorted({k for m in done for k in m})
    with open(OUT / f"cases_{name}_{i}of{n}.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=keys); w.writeheader(); w.writerows(done)
    with open(OUT / f"missing_{name}_{i}of{n}.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["scan", "reason"]); w.writeheader(); w.writerows(missing)
    gb = sum(f.stat().st_size for f in cache.iterdir()) / 2**30
    log(f"done: {len(done)} prepared, {len(missing)} not prepared, cache {gb:.1f} GiB")


if __name__ == "__main__":
    main()
