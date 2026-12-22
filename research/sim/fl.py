"""Federated simulation engine for Article 1 (S1-S5).

One process simulates every hospital in turn on one GPU (equivalent to the
Flower simulation engine running clients sequentially; implemented directly in
PyTorch so a run can checkpoint and resume across Kaggle sessions).

Methods: centralized, local, fedavg, fedprox, scaffold, fedbn, ditto, fedrep,
proposed. Settings follow Article 1 "Models, hyperparameters and simulation
settings"; deviations are listed in DEVIATIONS and written to the run report.

Run config (JSON in env FEDGLIO_CFG), e.g.
  {"method": "fedavg", "seed": 0, "rounds": 150, "patch": 128,
   "split": "real", "mu": 0.01, "lam": 1.0, "rank": 8, "tau": 1.0}
"""
import copy, json, math, os, time, zlib
from pathlib import Path

import numpy as np

DEVIATIONS = [
    "Flower replaced by an equivalent in-process sequential client loop (checkpoint/resume across Kaggle sessions).",
    "Instance norm uses learnable affine parameters (MONAI default is affine=False, which would leave FedBN nothing local).",
    "Patch sampling: 1/3 of patches centred on tumour (nnU-Net style); Article 1 did not specify.",
    "SCAFFOLD control-variate correction is added to the gradient before the AdamW step (shared optimizer across methods).",
    "SCAFFOLD uses the paper's Option I control variate (c_i = local gradient at the server model, averaged over scaf_grad_batches minibatches). Option II, (x - y)/(K*lr), assumes plain SGD steps and is invalid with AdamW (it diverged in the first seed-0 run, 22 Dec).",
    "Validation during training: every 10 rounds on up to 5 validation patients per hospital, without TTA.",
    "Normalized surface Dice uses a voxel-surface approximation (boundary voxels and Euclidean distance transforms), not a mesh surface.",
    "Local-only baseline: H15-H17 have no validation patients under the 70/15/15 split, so their local models keep the final weights (no checkpoint selection).",
]

def dhash(*a):
    """Deterministic seed from values (Python's hash() of str changes per process)."""
    return zlib.crc32(repr(a).encode()) % 2**31


DEFAULT = {"method": "fedavg", "seed": 0, "rounds": 150, "clients_per_round": 8, "local_steps": 50,
           "patch": 128, "batch": 2, "lr": 2e-4, "wd": 1e-5, "split": "real", "mu": 0.01, "lam": 1.0,
           "rank": 8, "tau": 1.0, "sigma": 0.1, "val_every": 10, "val_per_h": 5, "tta": True,
           "time_budget_h": 11.3, "central_steps": 7500, "test": True, "scaf_grad_batches": 10}


# ---------------------------------------------------------------- params
def is_norm(name):
    return ".norm" in name or name.startswith("norm")


def is_encoder(name):
    return name.split(".")[0] in ("input_block", "downsamples", "bottleneck") or name.startswith("adapters")


def is_head(name):
    return name.split(".")[0] in ("output_block", "deep_supervision_heads")


def local_keys(method, names):
    """Parameters that never leave the hospital."""
    if method == "fedbn":
        return {n for n in names if is_norm(n)}
    if method == "fedrep":
        return {n for n in names if is_head(n)}
    if method == "proposed":
        return {n for n in names if n.startswith("adapters") or (is_encoder(n) and is_norm(n))}
    return set()


# ---------------------------------------------------------------- adapters
def add_adapters(model, rank):
    """LoRA-style low-rank residual adapter after each encoder stage:
    x + B(A(x)), A: C->r, B: r->C (1x1x1 convs), B zero-initialised so the
    adapted model starts equal to the shared one."""
    import torch.nn as nn
    stages = [model.input_block] + list(model.downsamples) + [model.bottleneck]
    chans = [32, 64, 128, 256, 320]
    model.adapters = nn.ModuleList()
    for st, c in zip(stages, chans):
        a = nn.Sequential(nn.Conv3d(c, rank, 1, bias=False), nn.Conv3d(rank, c, 1, bias=False))
        nn.init.zeros_(a[1].weight)
        model.adapters.append(a)
        st.register_forward_hook(lambda mod, inp, out, a=a: out + a(out))
    # bottleneck summary hook: per-channel mean and variance of the last batch
    model._summary = None

    def grab(mod, inp, out):
        f = out.detach().float()
        model._summary = (f.mean((0, 2, 3, 4)), f.var((0, 2, 3, 4)))
    model.bottleneck.register_forward_hook(grab)
    return model


# ---------------------------------------------------------------- data
def build_clients(rows, split_mode, seed):
    cl = {}
    for r in rows:
        if r["hospital"] == "UNSEEN":
            continue
        cl.setdefault(r["hospital"], {"train": [], "val": [], "test": []})[r["split"]].append(r["case"])
    if split_mode == "iid":  # S3: same sizes, cases shuffled across hospitals
        rng = np.random.default_rng(seed)
        for part in ("train",):
            pool = [c for h in sorted(cl) for c in cl[h][part]]
            rng.shuffle(pool)
            i = 0
            for h in sorted(cl):
                n = len(cl[h][part]); cl[h][part] = pool[i:i + n]; i += n
    return cl


# ---------------------------------------------------------------- core
class Sim:
    def __init__(self, cfg, rows, out_dir, log):
        import torch
        self.cfg, self.out, self.log = cfg, Path(out_dir), log
        self.dev = torch.device("cuda" if torch.cuda.is_available() else "cpu")
        self.rows = rows
        self.clients = build_clients(rows, cfg["split"], cfg["seed"])
        self.H = sorted(self.clients)
        self.n = {h: len(self.clients[h]["train"]) for h in self.H}
        torch.manual_seed(cfg["seed"]); np.random.seed(cfg["seed"])
        self.model = self.new_model()
        self.names = [n for n, _ in self.model.named_parameters()]
        self.local = local_keys(cfg["method"], self.names)
        self.glob = self.get(self.model)
        self.personal = {}          # h -> dict of local params (or full model for ditto)
        self.scaf_c = None; self.scaf_ck = {}
        self.round = 0; self.history = []; self.best = (-1.0, None)
        self.t0 = time.time()

    def new_model(self):
        import torch
        m = make_unet()
        if self.cfg["method"] == "proposed":
            add_adapters(m, self.cfg["rank"])
        return m.to(self.dev)

    def get(self, m):
        return {n: p.detach().clone() for n, p in m.named_parameters()}

    def put(self, m, params):
        import torch
        with torch.no_grad():
            for n, p in m.named_parameters():
                if n in params:
                    p.copy_(params[n])

    # aggregation weights: proportional to cases, capped at 3x median
    def agg_weights(self, hs):
        cap = 3 * np.median([self.n[h] for h in self.H])
        w = np.array([min(self.n[h], cap) for h in hs], float)
        return w / w.sum()

    def sample(self, rnd):
        rng = np.random.default_rng((self.cfg["seed"], rnd))
        p = np.sqrt([self.n[h] for h in self.H]); p /= p.sum()
        k = min(self.cfg["clients_per_round"], len(self.H))
        return list(rng.choice(self.H, k, replace=False, p=p))

    def lr_at(self, rnd):
        return self.cfg["lr"] * 0.5 * (1 + math.cos(math.pi * rnd / self.cfg["rounds"]))

    # one client's local training
    def train_steps(self, model, cases, steps, lr, prox=None, mu=0.0, scaf=None, freeze=None, seed=0):
        import torch
        loss_fn = DiceBCE()
        params = [p for n, p in model.named_parameters() if not (freeze and freeze(n))]
        for n, p in model.named_parameters():
            p.requires_grad_(not (freeze and freeze(n)))
        opt = torch.optim.AdamW(params, lr=lr, weight_decay=self.cfg["wd"])
        scaler = torch.amp.GradScaler("cuda", enabled=self.dev.type == "cuda")
        ds = PatchDataset(cases, self.cfg["patch"], steps * self.cfg["batch"], seed=seed)
        dl = torch.utils.data.DataLoader(ds, batch_size=self.cfg["batch"], num_workers=int(os.environ.get("FEDGLIO_NW", os.cpu_count())))
        model.train(); losses = []; feats = []
        named = dict(model.named_parameters())
        for x, y in dl:
            x, y = x.to(self.dev, non_blocking=True), y.to(self.dev, non_blocking=True)
            x, y = flip_pair(x, y); x = gpu_augment(x)
            with torch.autocast("cuda", dtype=torch.float16, enabled=self.dev.type == "cuda"):
                out = model(x)
            loss = ds_loss(loss_fn, out.float(), regions(y))
            if prox is not None and mu > 0:
                loss = loss + mu / 2 * sum(((named[n] - prox[n]) ** 2).sum() for n in prox if named[n].requires_grad)
            opt.zero_grad(set_to_none=True)
            scaler.scale(loss).backward()
            if scaf is not None:
                scaler.unscale_(opt)
                c, ck = scaf
                for n, p in named.items():
                    if p.grad is not None and n in c:
                        p.grad.add_(c[n] - ck[n])
            scaler.step(opt); scaler.update()
            losses.append(float(loss))
            if getattr(model, "_summary", None) is not None:
                feats.append(torch.cat(model._summary))
        for p in model.parameters():
            p.requires_grad_(True)
        summ = torch.stack(feats).mean(0) if feats else None
        return float(np.mean(losses)), summ

    def grad_at(self, params, cases, nb, seed=0):
        """Average gradient of the local training loss at `params` over nb minibatches (no optimizer step)."""
        import torch
        self.put(self.model, params)
        loss_fn = DiceBCE()
        ds = PatchDataset(cases, self.cfg["patch"], nb * self.cfg["batch"], seed=seed)
        dl = torch.utils.data.DataLoader(ds, batch_size=self.cfg["batch"], num_workers=int(os.environ.get("FEDGLIO_NW", os.cpu_count())))
        named = dict(self.model.named_parameters())
        acc = {n: torch.zeros_like(p) for n, p in params.items()}
        self.model.train(); self.model.zero_grad(set_to_none=True)
        k = 0
        for x, y in dl:
            x, y = x.to(self.dev, non_blocking=True), y.to(self.dev, non_blocking=True)
            x, y = flip_pair(x, y); x = gpu_augment(x)
            with torch.autocast("cuda", dtype=torch.float16, enabled=self.dev.type == "cuda"):
                out = self.model(x)
            loss = ds_loss(loss_fn, out.float(), regions(y))
            loss.backward(); k += 1
            for n in acc:
                if n in named and named[n].grad is not None:
                    acc[n] += named[n].grad.detach().float()
            self.model.zero_grad(set_to_none=True)
        return {n: v / max(k, 1) for n, v in acc.items()}

    def client_model(self, h):
        """Model a hospital would use: global params + its local params."""
        self.put(self.model, self.glob)
        if self.cfg["method"] == "ditto" and h in self.personal:
            self.put(self.model, self.personal[h])
        elif h in self.personal:
            self.put(self.model, self.personal[h])
        return self.model

    # ------------------------------------------------------------ one round
    def fed_round(self, rnd):
        import torch
        cfg, method = self.cfg, self.cfg["method"]
        hs = self.sample(rnd); w = self.agg_weights(hs); lr = self.lr_at(rnd)
        updates, summaries, losses = [], [], []
        if method == "scaffold" and self.scaf_c is None:
            self.scaf_c = {n: torch.zeros_like(p) for n, p in self.glob.items()}
        for j, h in enumerate(hs):
            cases = self.clients[h]["train"]
            seed = dhash(cfg["seed"], rnd, h)
            self.put(self.model, self.glob)
            if h in self.personal and method in ("fedbn", "fedrep", "proposed"):
                self.put(self.model, self.personal[h])
            if method == "fedrep":
                head_free = lambda n: not is_head(n)
                body_free = lambda n: is_head(n)
                l1, _ = self.train_steps(self.model, cases, cfg["local_steps"] // 2, lr, freeze=head_free, seed=seed)
                l2, _ = self.train_steps(self.model, cases, cfg["local_steps"] - cfg["local_steps"] // 2, lr,
                                         freeze=body_free, seed=seed + 1)
                loss = (l1 + l2) / 2
            elif method == "scaffold":
                ck = self.scaf_ck.setdefault(h, {n: torch.zeros_like(p) for n, p in self.glob.items()})
                loss, _ = self.train_steps(self.model, cases, cfg["local_steps"], lr, scaf=(self.scaf_c, ck), seed=seed)
                y = self.get(self.model)
                # Option I (Karimireddy et al. 2020, eq. 4): c_i+ = g_i(x), the local gradient at the server model
                newck = self.grad_at(self.glob, cases, cfg["scaf_grad_batches"], seed=seed + 3)
                self.put(self.model, y)
                updates_c = {n: newck[n] - ck[n] for n in ck}
                self.scaf_ck[h] = newck
                summaries.append(updates_c)
            else:
                prox = self.glob if method in ("fedprox",) else None
                loss, summ = self.train_steps(self.model, cases, cfg["local_steps"], lr, prox=prox, mu=cfg["mu"], seed=seed)
                if method == "proposed":
                    s = torch.cat([summ[: len(summ) // 2], summ[len(summ) // 2:]])
                    s = s / max(1.0, float(s.norm()))                      # clip to norm 1
                    s = s + torch.randn_like(s) * cfg["sigma"]             # Gaussian noise
                    summaries.append(s)
            new = self.get(self.model)
            if self.local:
                self.personal[h] = {n: new[n] for n in self.local}
            updates.append(new); losses.append(loss)
            if method == "ditto":
                # personal model: lam-regularised towards the current global model
                pm = self.personal.get(h, {n: self.glob[n].clone() for n in self.names})
                self.put(self.model, pm)
                self.train_steps(self.model, cases, cfg["local_steps"], lr, prox=self.glob, mu=cfg["lam"], seed=seed + 7)
                self.personal[h] = self.get(self.model)
        # ---- aggregate shared parameters
        shared = [n for n in self.names if n not in self.local]
        if method == "proposed":
            S = torch.stack(summaries); mean = S.mean(0)
            mmd = ((S - mean) ** 2).sum(1).cpu().numpy()          # linear-kernel MMD to the mean summary
            wd = np.sqrt([self.n[h] for h in hs]) * np.exp(-mmd / cfg["tau"]); wd /= wd.sum()
            for n in shared:
                ww = wd if not is_encoder(n) else w
                self.glob[n] = sum(float(ww[i]) * updates[i][n] for i in range(len(hs)))
            rec = {"dec_weights": dict(zip(hs, np.round(wd, 4).tolist())), "mmd": dict(zip(hs, np.round(mmd, 4).tolist()))}
        else:
            for n in shared:
                self.glob[n] = sum(float(w[i]) * updates[i][n] for i in range(len(hs)))
            rec = {}
            if method == "scaffold":
                for n in self.scaf_c:
                    self.scaf_c[n] = self.scaf_c[n] + sum(s[n] for s in summaries) / len(self.H)
        rec.update({"round": rnd, "clients": hs, "loss": float(np.mean(losses)), "lr": lr,
                    "elapsed_h": round((time.time() - self.t0) / 3600, 3)})
        return rec

    # ------------------------------------------------------------ evaluation
    def evaluate(self, part, per_h=None, tta=False, unseen=False):
        res = []
        targets = [(h, c) for h in self.H for c in (self.clients[h][part][:per_h] if per_h else self.clients[h][part])]
        if unseen:
            targets += [("UNSEEN", r["case"]) for r in self.rows if r["hospital"] == "UNSEEN"]
        cur = None
        for h, c in targets:
            if h != cur:
                if h == "UNSEEN":
                    self.put(self.model, self.glob)
                    if self.cfg["method"] in ("fedbn", "fedrep", "proposed") and self.personal:
                        avg = {n: sum(p[n] for p in self.personal.values()) / len(self.personal) for n in self.local}
                        self.put(self.model, avg)
                else:
                    self.client_model(h)
                cur = h
            img = np.load(CACHE / f"{c}_img.npy"); lab = np.load(CACHE / f"{c}_lab.npy")
            pred = predict(self.model, img, self.cfg["patch"], tta=tta)
            if part == "test":
                res.append(metric_row(h, c, seg_metrics(pred, ref_regions(lab))))
            else:
                m = dice_hd95(pred, ref_regions(lab))
                res.append({"hospital": h, "case": c, **{f"dice_{k}": v[0] for k, v in m.items()},
                            **{f"hd95_{k}": v[1] for k, v in m.items()}})
        return res

    @staticmethod
    def summarize(res):
        by = {}
        for r in res:
            by.setdefault(r["hospital"], []).append(np.mean([r["dice_ET"], r["dice_TC"], r["dice_WT"]]))
        hm = {h: float(np.mean(v)) for h, v in by.items() if h != "UNSEEN"}
        return {"macro_dice": float(np.mean(list(hm.values()))) if hm else None, "per_hospital": hm,
                "unseen": float(np.mean(by["UNSEEN"])) if "UNSEEN" in by else None}

    # ------------------------------------------------------------ state
    def state(self):
        return {"cfg": self.cfg, "round": self.round, "glob": self.glob, "personal": self.personal,
                "scaf_c": self.scaf_c, "scaf_ck": self.scaf_ck, "history": self.history, "best": self.best,
                "partial": getattr(self, "partial", None), "rng": rng_state()}

    def save(self):
        import torch
        torch.save(self.state(), self.out / "state.pt")

    def load(self, path):
        import torch
        s = torch.load(path, map_location=self.dev, weights_only=False)
        for k in ("round", "glob", "personal", "scaf_c", "scaf_ck", "history", "best"):
            setattr(self, k, s[k])
        self.partial = s.get("partial")
        if s.get("rng"):
            set_rng_state(s["rng"])   # continue the augmentation random stream exactly where it stopped
        self.log(f"resumed at round {self.round}")


def rng_state():
    import torch
    return {"torch": torch.get_rng_state(), "numpy": np.random.get_state(),
            "cuda": torch.cuda.get_rng_state_all() if torch.cuda.is_available() else None}


def set_rng_state(rng):
    import torch
    # state.pt is loaded with map_location=device, which moves these byte
    # tensors to the GPU; torch only accepts RNG states as CPU ByteTensors.
    cpu = lambda t: t.detach().to("cpu", torch.uint8) if torch.is_tensor(t) else torch.as_tensor(t, dtype=torch.uint8)
    if rng.get("torch") is not None:
        torch.set_rng_state(cpu(rng["torch"]))
    if rng.get("cuda") is not None and torch.cuda.is_available():
        torch.cuda.set_rng_state_all([cpu(t) for t in rng["cuda"]])
    if rng.get("numpy") is not None:
        np.random.set_state(rng["numpy"])


def run(cfg, rows, out_dir, log, resume=None):
    import torch
    cfg = {**DEFAULT, **cfg}
    out = Path(out_dir); out.mkdir(parents=True, exist_ok=True)
    sim = Sim(cfg, rows, out, log)
    if resume and Path(resume).exists():
        sim.load(resume)
    budget = cfg["time_budget_h"] * 3600
    method = cfg["method"]
    if cfg.get("eval_only"):
        # re-run the test pass of a finished run from its saved state (same
        # best checkpoint, same patients, same TTA) with the full metric set
        if not (resume and Path(resume).exists()):
            raise RuntimeError("eval_only needs the run's state.pt")
        if method in ("centralized", "local"):
            need = ["ALL"] if method == "centralized" else sim.H
            missing = [h for h in need if h not in sim.personal]
            if missing:
                raise RuntimeError(f"eval_only: training not finished for {missing}")
            return run_nonfed(sim, cfg, out, log)
        return finish(sim, cfg, out, log)
    if method in ("centralized", "local"):
        return run_nonfed(sim, cfg, out, log)
    while sim.round < cfg["rounds"]:
        if time.time() - sim.t0 > budget:
            log("time budget reached; saving state for the next session"); sim.save()
            return {"status": "paused", "round": sim.round}
        rec = sim.fed_round(sim.round)
        sim.round += 1
        if sim.round % cfg["val_every"] == 0 or sim.round == cfg["rounds"]:
            v = Sim.summarize(sim.evaluate("val", per_h=cfg["val_per_h"]))
            rec["val"] = v
            if v["macro_dice"] > sim.best[0]:
                sim.best = (v["macro_dice"], {"round": sim.round, "glob": copy.deepcopy(sim.glob),
                                              "personal": copy.deepcopy(sim.personal)})
            log(f"round {sim.round} loss {rec['loss']:.3f} val macro Dice {v['macro_dice']:.4f} ({rec['elapsed_h']} h)")
        sim.history.append(rec)
        sim.save()
    return finish(sim, cfg, out, log)


def finish(sim, cfg, out, log):
    if sim.best[1] is not None:
        sim.glob, sim.personal = sim.best[1]["glob"], sim.best[1]["personal"]
    report = {"cfg": cfg, "deviations": DEVIATIONS, "best_val_round": sim.best[1]["round"] if sim.best[1] else None,
              "best_val_macro_dice": sim.best[0], "history": sim.history,
              "bytes_per_round_per_client": 4 * sum(v.numel() for n, v in sim.glob.items() if n not in sim.local)}
    if cfg["test"]:
        t = time.time()
        res = sim.evaluate("test", tta=cfg["tta"], unseen=True)
        report["test"] = Sim.summarize(res); report["test_seconds"] = round(time.time() - t)
        import csv
        with open(out / "test_per_patient.csv", "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(res[0])); w.writeheader(); w.writerows(res)
        log("test", json.dumps(report["test"]))
    (out / "report.json").write_text(json.dumps(report, indent=1, default=str))
    import torch
    torch.save({"glob": sim.glob, "personal": sim.personal, "cfg": cfg}, out / "final_weights.pt")
    return {"status": "done", **({"test": report.get("test")})}


def run_nonfed(sim, cfg, out, log):
    """S1 centralized (pooled, central_steps) and S2 local-only (each hospital
    alone with the expected step budget it would get in federated training)."""
    method = cfg["method"]
    if method == "centralized":
        cases = [c for h in sim.H for c in sim.clients[h]["train"]]
        plan = [("ALL", cases, cfg["central_steps"])]
    else:
        p = np.sqrt([sim.n[h] for h in sim.H]); p /= p.sum()
        k = cfg["clients_per_round"]
        # inclusion probability under sampling without replacement, estimated by simulation
        rng = np.random.default_rng(0); inc = np.zeros(len(sim.H))
        for _ in range(20000):
            inc[rng.choice(len(sim.H), k, replace=False, p=p)] += 1
        inc /= 20000
        plan = [(h, sim.clients[h]["train"], int(round(cfg["rounds"] * cfg["local_steps"] * inc[i])))
                for i, h in enumerate(sim.H)]
    done = {h for h in sim.personal}
    hist = sim.history
    for h, cases, steps in plan:
        if h in done:
            continue
        if time.time() - sim.t0 > cfg["time_budget_h"] * 3600:
            log("time budget reached; saving"); sim.save(); return {"status": "paused"}
        import torch
        torch.manual_seed(cfg["seed"])
        m = sim.new_model(); sim.model = m
        chunk = cfg.get("chunk", 500); best = (-1, None); t = time.time(); start = 0
        part = getattr(sim, "partial", None)
        if part and part["who"] == h:
            # resume a long run (e.g. step-matched centralized) at the chunk boundary where it stopped;
            # the optimizer is re-created every chunk anyway and each chunk's data seed depends on s0 only
            sim.put(m, part["weights"]); best = part["best"]; start = part["next"]
            set_rng_state(part.get("rng") or {})
            log(f"{method} {h}: resumed at step {start}/{steps}")
        for s0 in range(start, steps, chunk):
            if s0 > start:
                # checkpoint at every chunk boundary (also protects against a crash), with the random
                # state, so a resumed run continues exactly as an uninterrupted one would
                sim.partial = {"who": h, "next": s0, "weights": sim.get(m), "best": best, "rng": rng_state()}
                sim.save()
                if time.time() - sim.t0 > cfg["time_budget_h"] * 3600:
                    log(f"time budget reached at step {s0}/{steps}; saved"); return {"status": "paused"}
            n = min(chunk, steps - s0)
            lr = cfg["lr"] * 0.5 * (1 + math.cos(math.pi * s0 / steps))
            loss, _ = sim.train_steps(m, cases, n, lr, seed=dhash(cfg["seed"], h, s0))
            sim.glob = sim.get(m)
            hs = sim.H if h == "ALL" else [h]
            vres = []
            for hh in hs:
                for c in sim.clients[hh]["val"][: cfg["val_per_h"]]:
                    img = np.load(CACHE / f"{c}_img.npy"); lab = np.load(CACHE / f"{c}_lab.npy")
                    mm = dice_hd95(predict(m, img, cfg["patch"], tta=False), ref_regions(lab))
                    vres.append({"hospital": hh, "dice_ET": mm["ET"][0], "dice_TC": mm["TC"][0], "dice_WT": mm["WT"][0]})
            v = Sim.summarize(vres)["macro_dice"]
            hist.append({"who": h, "step": s0 + n, "loss": loss, "val": v})
            if v is None:
                # hospital has no validation patients (H15-H17): no checkpoint selection, keep the final weights
                best = (-1, sim.get(m))
                log(f"{method} {h}: step {s0+n}/{steps} loss {loss:.3f} val n/a, no validation patients ({time.time()-t:.0f}s)")
                continue
            if v > best[0]:
                best = (v, sim.get(m))
            log(f"{method} {h}: step {s0+n}/{steps} loss {loss:.3f} val {v:.4f} ({time.time()-t:.0f}s)")
        sim.personal[h] = best[1]
        sim.partial = None
        sim.save()
    # evaluation: each hospital with its own model (local) / the pooled model (centralized)
    if cfg["test"]:
        res = []
        for h in sim.H + ["UNSEEN"]:
            key = "ALL" if method == "centralized" else h
            if h == "UNSEEN" and method == "local":
                continue  # no single local model is the 'federation' model; reported per source in analysis
            sim.put(sim.model, sim.personal[key])
            cases = sim.clients[h]["test"] if h != "UNSEEN" else [r["case"] for r in sim.rows if r["hospital"] == "UNSEEN"]
            for c in cases:
                img = np.load(CACHE / f"{c}_img.npy"); lab = np.load(CACHE / f"{c}_lab.npy")
                pred = predict(sim.model, img, cfg["patch"], tta=cfg["tta"])
                res.append(metric_row(h, c, seg_metrics(pred, ref_regions(lab))))
        import csv
        with open(out / "test_per_patient.csv", "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(res[0])); w.writeheader(); w.writerows(res)
        summ = Sim.summarize(res)
        (out / "report.json").write_text(json.dumps({"cfg": cfg, "deviations": DEVIATIONS, "history": hist,
                                                     "test": summ}, indent=1, default=str))
        log("test", json.dumps(summ))
        return {"status": "done", "test": summ}
    return {"status": "done"}
