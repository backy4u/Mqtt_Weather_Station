"""fedglio: shared code for the federated glioma simulations (Article 1, S0-S6).

Everything a simulation needs that is not specific to one federated strategy:
data discovery on Kaggle, preprocessing into a memory-mapped cache, the
17-hospital federation table and splits, the backbone, loss, augmentation,
sliding-window inference and the BraTS metrics.

Label conventions (checked on the files, 2026-11-28):
  BraTS 2021      1 necrosis, 2 oedema, 4 enhancing
  ds007045        1 necrosis, 2 oedema, 3 enhancing (README: "BraTS labeling
                  convention"; confirmed from images: label 3 is bright on
                  T1-Gd, label 1 is dark on T1-Gd and enclosed by label 3)
  BraTS-Africa    1 necrosis, 2 oedema, 3 enhancing (BraTS 2023)
All are stored in the cache as 0 background, 1 NCR, 2 ED, 3 ET.
Regions: ET = 3; TC = 1 + 3; WT = 1 + 2 + 3.
"""
from __future__ import annotations

import csv, glob, json, os, re, subprocess, tarfile, time, urllib.parse, urllib.request
import xml.etree.ElementTree as ET
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

CACHE = Path(os.environ.get("FEDGLIO_CACHE", "/tmp/fedglio_cache"))
RAW = Path(os.environ.get("FEDGLIO_RAW", "/tmp/fedglio_raw"))
SEQ = ("t1", "t1ce", "t2", "flair")

# --------------------------------------------------------------------------
# Federation: 17 hospitals (Article 1, "Data and federated setup")
# --------------------------------------------------------------------------
FETS_TO_H = {"1": "H01", "18": "H02", "4": "H03", "13": "H04", "21": "H05",
             "6": "H06", "20": "H07", "16": "H08"}           # others -> H09
DS_TO_H = {"BO": "H10", "KA": "H11", "NSK": "H12", "TO": "H13", "JS": "H14",
           "FO": "H15", "ME": "H16", "BA": "H17"}
H_NAMES = {"H01": "FeTS inst. 1", "H02": "FeTS inst. 18 (UCSF)", "H03": "FeTS inst. 4",
           "H04": "FeTS inst. 13", "H05": "FeTS inst. 21", "H06": "FeTS inst. 6",
           "H07": "FeTS inst. 20", "H08": "FeTS inst. 16", "H09": "FeTS 15 small inst. pooled",
           "H10": "Bologna", "H11": "Karlsruhe", "H12": "Novosibirsk", "H13": "Turin",
           "H14": "Tarragona", "H15": "Foggia", "H16": "Messina", "H17": "Bari",
           "UNSEEN": "BraTS-Africa"}


# --------------------------------------------------------------------------
# Finding the raw data on Kaggle
# --------------------------------------------------------------------------
def find_input(pattern: str) -> Path | None:
    """Kaggle mounts datasets under /kaggle/input/<slug> (older) or
    /kaggle/input/datasets/<owner>/<slug> (newer); search both."""
    for root in ("/kaggle/input",):
        hits = glob.glob(f"{root}/**/{pattern}", recursive=True)
        if hits:
            return Path(sorted(hits, key=len)[0])
    return None


def get_brats21(log=print) -> Path:
    """Extract the complete BraTS 2021 training archive (1,251 cases)."""
    out = RAW / "brats21"
    if (out / "DONE").exists():
        return out
    tar = find_input("BraTS2021_Training_Data.tar")
    if tar is None:
        raise FileNotFoundError("BraTS2021_Training_Data.tar not found under /kaggle/input")
    out.mkdir(parents=True, exist_ok=True)
    t = time.time()
    subprocess.run(["tar", "-xf", str(tar), "-C", str(out)], check=True)
    (out / "DONE").write_text("ok")
    log(f"BraTS 2021 extracted in {time.time()-t:.0f}s")
    return out


S3 = "https://s3.amazonaws.com/openneuro.org"
DS_PREFIXES = ("ds007045/derivatives/processing_MNI152_skull-stripped_N4/",
               "ds007045/derivatives/segmentation/",
               "ds007045/participants.tsv")


def _s3_list(prefix: str) -> list[tuple[str, int]]:
    keys, token = [], None
    ns = "{http://s3.amazonaws.com/doc/2006-03-01/}"
    while True:
        q = f"{S3}?list-type=2&prefix={urllib.parse.quote(prefix)}"
        if token:
            q += "&continuation-token=" + urllib.parse.quote(token)
        root = ET.fromstring(urllib.request.urlopen(q, timeout=120).read())
        for c in root.findall(f"{ns}Contents"):
            keys.append((c.find(f"{ns}Key").text, int(c.find(f"{ns}Size").text)))
        if root.findtext(f"{ns}IsTruncated") == "true":
            token = root.findtext(f"{ns}NextContinuationToken")
        else:
            return keys


def _fetch(args):
    key, size, dest = args
    p = dest / key
    if p.exists() and p.stat().st_size == size:
        return 0
    p.parent.mkdir(parents=True, exist_ok=True)
    for attempt in range(5):
        try:
            tmp = p.with_suffix(p.suffix + ".part")
            with urllib.request.urlopen(f"{S3}/{urllib.parse.quote(key)}", timeout=300) as r, open(tmp, "wb") as f:
                while chunk := r.read(1 << 20):
                    f.write(chunk)
            if tmp.stat().st_size != size:
                raise IOError(f"size mismatch {key}")
            tmp.rename(p)
            return size
        except Exception:
            time.sleep(2 ** attempt)
    raise IOError(f"failed {key}")


def get_ds007045(log=print) -> Path:
    """Download ds007045 skull-stripped N4 MNI images (all 4 sequences) and the
    neuroradiologist-reviewed masks for all patients from OpenNeuro's public S3,
    and verify every file size."""
    out = RAW / "ds007045"
    if (out / "DONE").exists():
        return out
    from concurrent.futures import ThreadPoolExecutor
    t = time.time()
    keys = []
    for pre in DS_PREFIXES:
        keys += _s3_list(pre)
    keys = [(k, s) for k, s in keys if not k.endswith("/")]
    with ThreadPoolExecutor(16) as ex:
        got = sum(ex.map(_fetch, [(k, s, RAW) for k, s in keys]))
    bad = [k for k, s in keys if (RAW / k).stat().st_size != s]
    if bad:
        raise IOError(f"{len(bad)} ds007045 files incomplete")
    (out / "DONE").write_text(json.dumps({"files": len(keys), "bytes": got}))
    log(f"ds007045: {len(keys)} files verified, {got/1e9:.1f} GB downloaded in {time.time()-t:.0f}s")
    return out


# --------------------------------------------------------------------------
# Preprocessing to a memory-mapped cache
# --------------------------------------------------------------------------
def _case_files(source: str, cid: str, root: Path) -> tuple[list[Path], Path]:
    if source == "brats21":
        d = next(root.glob(f"**/{cid}"))
        return [d / f"{cid}_{s}.nii.gz" for s in SEQ], d / f"{cid}_seg.nii.gz"
    if source == "ds007045":
        img = root / "derivatives/processing_MNI152_skull-stripped_N4/processing_MNI152_skull-stripped_N4"
        seg = root / "derivatives/segmentation"
        return ([img / f"sub-{cid}/sub-{cid}_{s}_MNI152_brain_n4.nii.gz" for s in SEQ],
                seg / f"sub-{cid}/sub-{cid}_MNI152_tumor-mask.nii.gz")
    if source == "africa":
        d = next(root.glob(f"**/{cid}"))
        m = {"t1": "t1n", "t1ce": "t1c", "t2": "t2w", "flair": "t2f"}
        f = lambda s: next(iter(sorted(d.glob(f"{cid}-{s}.nii*"))))
        return [f(m[s]) for s in SEQ], f("seg")
    raise ValueError(source)


def preprocess_case(args) -> dict:
    """Load 4 sequences + mask; crop to the brain bounding box (union of
    non-zero voxels over sequences); z-score each sequence inside the brain;
    store float16 image (4,X,Y,Z) and uint8 label (X,Y,Z) as .npy."""
    import nibabel as nib
    source, cid, root = args
    out_i, out_l = CACHE / f"{cid}_img.npy", CACHE / f"{cid}_lab.npy"
    meta_p = CACHE / f"{cid}.json"
    if meta_p.exists():
        return json.loads(meta_p.read_text())
    imgs, segp = _case_files(source, cid, Path(root))
    vols = [np.asarray(nib.load(str(p)).dataobj, dtype=np.float32) for p in imgs]
    lab = np.asarray(nib.load(str(segp)).dataobj).astype(np.int16)
    zooms = nib.load(str(imgs[0])).header.get_zooms()[:3]
    raw_labels = sorted(int(v) for v in np.unique(lab))
    if source == "brats21":
        lab[lab == 4] = 3
    if not set(np.unique(lab)) <= {0, 1, 2, 3}:
        raise ValueError(f"{cid}: unexpected labels {raw_labels}")
    brain = np.zeros(vols[0].shape, bool)
    for v in vols:
        brain |= v != 0
    idx = np.argwhere(brain)
    lo, hi = idx.min(0), idx.max(0) + 1
    sl = tuple(slice(a, b) for a, b in zip(lo, hi))
    out = np.zeros((4,) + tuple(hi - lo), np.float16)
    bm = brain[sl]
    for c, v in enumerate(vols):
        v = v[sl]
        x = v[bm]
        out[c] = np.where(bm, (v - x.mean()) / (x.std() + 1e-8), 0).astype(np.float16)
    lab = lab[sl].astype(np.uint8)
    np.save(out_i, out)
    np.save(out_l, lab)
    meta = {"case": cid, "source": source, "shape": list(lab.shape), "spacing": [float(z) for z in zooms],
            "raw_labels": raw_labels, "vox_ncr": int((lab == 1).sum()), "vox_ed": int((lab == 2).sum()),
            "vox_et": int((lab == 3).sum())}
    meta_p.write_text(json.dumps(meta))
    return meta


def build_cache(roots: dict, cases: list[tuple[str, str]], workers: int = 4, log=print) -> list[dict]:
    CACHE.mkdir(parents=True, exist_ok=True)
    t = time.time()
    jobs = [(s, c, str(roots[s])) for s, c in cases]
    metas = []
    with ProcessPoolExecutor(workers) as ex:
        for i, m in enumerate(ex.map(preprocess_case, jobs, chunksize=4), 1):
            metas.append(m)
            if i % 200 == 0:
                log(f"  preprocessed {i}/{len(jobs)} ({time.time()-t:.0f}s)")
    log(f"cache: {len(metas)} cases in {time.time()-t:.0f}s")
    return metas


# --------------------------------------------------------------------------
# Federation table and splits
# --------------------------------------------------------------------------
def federation_table(fets_csv: Path, brats_root: Path, ds_root: Path, africa_root: Path | None):
    part = {int(r["Subject_ID"].split("_")[1]): r["Partition_ID"] for r in csv.DictReader(open(fets_csv))}
    rows = []
    for d in sorted(brats_root.glob("**/BraTS2021_?????")):
        if not d.is_dir():
            continue
        n = int(d.name.split("_")[1])
        inst = part[n]
        rows.append({"case": d.name, "source": "brats21", "site": f"FeTS{inst}",
                     "hospital": FETS_TO_H.get(inst, "H09")})
    for line in list(csv.DictReader(open(ds_root.parent / "participants.tsv"), delimiter="\t")):
        sid = line["participant_id"].replace("sub-", "")
        site = re.match(r"[A-Z]+", sid).group(0)
        rows.append({"case": sid, "source": "ds007045", "site": site, "hospital": DS_TO_H[site]})
    if africa_root is not None:
        for d in sorted({p.parent for p in africa_root.glob("**/BraTS-SSA-*-seg.nii*")}):
            rows.append({"case": d.name, "source": "africa", "site": d.parent.name, "hospital": "UNSEEN"})
    return rows


def make_splits(rows: list[dict], metas: dict, seed: int = 0) -> list[dict]:
    """70/15/15 patient-level split inside each hospital, stratified by tumour
    volume tertile; hospitals with < 10 patients keep at least 1 test patient.
    BraTS-Africa is test-only (unseen)."""
    rng = np.random.default_rng(seed)
    by_h = {}
    for r in rows:
        by_h.setdefault(r["hospital"], []).append(r)
    for h, rs in by_h.items():
        if h == "UNSEEN":
            for r in rs:
                r["split"] = "test"
            continue
        vol = np.array([sum(metas[r["case"]][k] for k in ("vox_ncr", "vox_ed", "vox_et")) for r in rs])
        tert = np.digitize(vol, np.quantile(vol, [1 / 3, 2 / 3])) if len(rs) >= 3 else np.zeros(len(rs), int)
        for t in np.unique(tert):
            ids = np.flatnonzero(tert == t)
            rng.shuffle(ids)
            n = len(ids)
            n_te, n_va = round(0.15 * n), round(0.15 * n)
            for j, i in enumerate(ids):
                rs[i]["split"] = "test" if j < n_te else ("val" if j < n_te + n_va else "train")
        if not any(r["split"] == "test" for r in rs):
            tr = [r for r in rs if r["split"] == "train"]
            tr[int(rng.integers(len(tr)))]["split"] = "test"
    return rows


# --------------------------------------------------------------------------
# Model, loss, augmentation
# --------------------------------------------------------------------------
def make_unet():
    """Residual 3D U-Net (MONAI DynUNet), 5 levels, 32-320 channels, instance
    norm with learnable affine (needed so FedBN / local-norm methods have
    parameters to keep local), LeakyReLU 0.01, deep supervision on 2 extra
    decoder levels."""
    from monai.networks.nets import DynUNet
    return DynUNet(spatial_dims=3, in_channels=4, out_channels=3,
                   kernel_size=[3] * 5, strides=[1, 2, 2, 2, 2], upsample_kernel_size=[2, 2, 2, 2],
                   filters=[32, 64, 128, 256, 320], norm_name=("instance", {"affine": True}),
                   act_name=("leakyrelu", {"negative_slope": 0.01, "inplace": True}),
                   deep_supervision=True, deep_supr_num=2, res_block=True)


def regions(lab):
    """uint8/long label (B,X,Y,Z) -> float (B,3,X,Y,Z) for ET, TC, WT."""
    import torch
    return torch.stack([lab == 3, (lab == 1) | (lab == 3), lab > 0], 1).float()


class DiceBCE:
    def __init__(self):
        import torch
        self.bce = torch.nn.BCEWithLogitsLoss()

    def __call__(self, logits, target):
        import torch
        p = torch.sigmoid(logits.float())
        dims = (0, 2, 3, 4)  # batch Dice per region
        inter = (p * target).sum(dims)
        dice = 1 - (2 * inter + 1e-5) / (p.sum(dims) + target.sum(dims) + 1e-5)
        return dice.mean() + self.bce(logits.float(), target)


def ds_loss(loss, out, target):
    """Deep-supervision loss: weights 1, 0.5, 0.25 (normalized)."""
    import torch.nn.functional as F
    w = [1.0, 0.5, 0.25]
    if out.dim() == 5:
        return loss(out, target)
    tot = 0
    for i in range(out.shape[1]):
        tot = tot + w[i] * loss(out[:, i], target)
    return tot / sum(w[: out.shape[1]])


class PatchDataset:
    """Random patches from the cache; 1/3 of patches are centred on a tumour
    voxel (nnU-Net style foreground oversampling), the rest uniformly random.
    CPU-side augmentation: rotation +-15 deg (p 0.2). Flips, intensity and noise
    are applied on the GPU (gpu_augment)."""

    def __init__(self, cases, patch=128, samples_per_epoch=10_000, seed=0, fg_frac=1 / 3):
        self.cases, self.patch, self.n, self.seed, self.fg = list(cases), patch, samples_per_epoch, seed, fg_frac

    def __len__(self):
        return self.n

    def __getitem__(self, i):
        import torch
        import torch.utils.data as tud
        wi = tud.get_worker_info()
        rng = np.random.default_rng((self.seed, i, wi.id if wi else 0))
        cid = self.cases[rng.integers(len(self.cases))]
        img = np.load(CACHE / f"{cid}_img.npy", mmap_mode="r")
        lab = np.load(CACHE / f"{cid}_lab.npy", mmap_mode="r")
        p, sh = self.patch, np.array(lab.shape)
        if rng.random() < self.fg and lab.any():
            fg = np.argwhere(lab[::4, ::4, ::4] > 0) * 4
            c = fg[rng.integers(len(fg))]
            lo = np.clip(c - p // 2, 0, np.maximum(sh - p, 0))
        else:
            lo = np.array([rng.integers(0, max(s - p, 0) + 1) for s in sh])
        sl = tuple(slice(a, a + p) for a in lo)
        x = np.zeros((4, p, p, p), np.float32)
        y = np.zeros((p, p, p), np.uint8)
        xi, yi = np.asarray(img[(slice(None),) + sl], np.float32), np.asarray(lab[sl])
        x[(slice(None),) + tuple(slice(0, s) for s in yi.shape)] = xi
        y[tuple(slice(0, s) for s in yi.shape)] = yi
        if rng.random() < 0.2:
            from scipy.ndimage import rotate
            ang, ax = rng.uniform(-15, 15), [(0, 1), (0, 2), (1, 2)][rng.integers(3)]
            x = np.stack([rotate(c, ang, axes=ax, reshape=False, order=1) for c in x])
            y = rotate(y, ang, axes=ax, reshape=False, order=0)
        return torch.from_numpy(x), torch.from_numpy(y.astype(np.int64))


def gpu_augment(x):
    """Flips on 3 axes (p 0.5 each), intensity scale and shift +-10% (p 0.5),
    Gaussian noise sigma 0.1 (p 0.15). Applied per batch element."""
    import torch
    for b in range(x.shape[0]):
        if torch.rand(1) < 0.5:
            x[b] = x[b] * (1 + (torch.rand(4, 1, 1, 1, device=x.device) - 0.5) * 0.2) + \
                   (torch.rand(4, 1, 1, 1, device=x.device) - 0.5) * 0.2
        if torch.rand(1) < 0.15:
            x[b] = x[b] + torch.randn_like(x[b]) * 0.1
    return x


def flip_pair(x, y):
    import torch
    for ax in (2, 3, 4):
        if torch.rand(1) < 0.5:
            x, y = x.flip(ax), y.flip(ax - 1)
    return x, y


# --------------------------------------------------------------------------
# Inference and metrics
# --------------------------------------------------------------------------
def predict(model, img, patch=128, tta=True):
    """Sliding window (50% overlap, Gaussian weighting), optional 8-flip TTA.
    img: float16 numpy (4,X,Y,Z). Returns bool (3,X,Y,Z) for ET, TC, WT."""
    import torch
    from monai.inferers import sliding_window_inference
    dev = next(model.parameters()).device
    x = torch.from_numpy(np.asarray(img, np.float32))[None].to(dev)
    model.eval()
    flips = [()] + ([(2,), (3,), (4,), (2, 3), (2, 4), (3, 4), (2, 3, 4)] if tta else [])
    acc = 0
    with torch.no_grad(), torch.autocast("cuda", dtype=torch.float16, enabled=dev.type == "cuda"):
        for f in flips:
            xi = x.flip(f) if f else x
            o = sliding_window_inference(xi, (patch,) * 3, 2, model, overlap=0.5, mode="gaussian")
            o = torch.sigmoid(o.float())
            acc = acc + (o.flip(f) if f else o)
    return (acc / len(flips))[0].cpu().numpy() > 0.5


def dice_hd95(pred, ref, spacing=(1.0, 1.0, 1.0)):
    """BraTS conventions: both empty -> Dice 1, HD95 0; one empty -> Dice 0,
    HD95 373 mm."""
    from scipy import ndimage
    out = {}
    for k, name in enumerate(("ET", "TC", "WT")):
        p, r = pred[k].astype(bool), ref[k].astype(bool)
        if not p.any() and not r.any():
            out[name] = (1.0, 0.0)
            continue
        if not p.any() or not r.any():
            out[name] = (0.0, 373.0)
            continue
        d = 2 * (p & r).sum() / (p.sum() + r.sum())
        sp = p ^ ndimage.binary_erosion(p)
        ref_surface = r ^ ndimage.binary_erosion(r)
        dt_r = ndimage.distance_transform_edt(~ref_surface, sampling=spacing)
        dt_p = ndimage.distance_transform_edt(~sp, sampling=spacing)
        hd = max(np.percentile(dt_r[sp], 95), np.percentile(dt_p[ref_surface], 95))
        out[name] = (float(d), float(hd))
    return out


def seg_metrics(pred, ref, spacing=(1.0, 1.0, 1.0)):
    """Full per-region metric set for the test pass (Metrics Reloaded /
    BraTS practice). For each of ET, TC, WT:
      dice, hd95 (mm), nsd1 and nsd2 (normalized surface Dice at 1 and 2 mm,
      Nikolov et al. 2021; voxel-surface approximation), sens (recall),
      prec (precision), volp and volr (predicted and reference volume, mL).
    Empty conventions: both empty -> dice 1, hd95 0, nsd 1, sens/prec
    undefined (NaN); one empty -> dice 0, hd95 373 mm, nsd 0, and sens or prec
    0 where defined, NaN where its denominator is 0."""
    from scipy import ndimage
    nan = float("nan"); vox_ml = float(np.prod(spacing)) / 1000.0
    out = {}
    for k, name in enumerate(("ET", "TC", "WT")):
        p, r = pred[k].astype(bool), ref[k].astype(bool)
        tp, np_, nr = int((p & r).sum()), int(p.sum()), int(r.sum())
        m = {"volp": np_ * vox_ml, "volr": nr * vox_ml,
             "sens": tp / nr if nr else nan, "prec": tp / np_ if np_ else nan}
        if not np_ and not nr:
            m.update(dice=1.0, hd95=0.0, nsd1=1.0, nsd2=1.0)
        elif not np_ or not nr:
            m.update(dice=0.0, hd95=373.0, nsd1=0.0, nsd2=0.0)
        else:
            sp = p ^ ndimage.binary_erosion(p); sr = r ^ ndimage.binary_erosion(r)
            d_p2r = ndimage.distance_transform_edt(~sr, sampling=spacing)[sp]
            d_r2p = ndimage.distance_transform_edt(~sp, sampling=spacing)[sr]
            m["dice"] = 2 * tp / (np_ + nr)
            m["hd95"] = float(max(np.percentile(d_p2r, 95), np.percentile(d_r2p, 95)))
            for tau, key in ((1.0, "nsd1"), (2.0, "nsd2")):
                m[key] = float(((d_p2r <= tau).sum() + (d_r2p <= tau).sum()) / (len(d_p2r) + len(d_r2p)))
        out[name] = m
    return out


def metric_row(hospital, case, mm):
    """Flatten seg_metrics output to one CSV row (dice_ET, hd95_ET, ...)."""
    row = {"hospital": hospital, "case": case}
    for key in ("dice", "hd95", "nsd1", "nsd2", "sens", "prec", "volp", "volr"):
        for reg in ("ET", "TC", "WT"):
            row[f"{key}_{reg}"] = mm[reg][key]
    return row


def ref_regions(lab):
    return np.stack([lab == 3, (lab == 1) | (lab == 3), lab > 0])
