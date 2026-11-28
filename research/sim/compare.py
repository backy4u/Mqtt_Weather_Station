"""Compare all finished runs (Article 1 results tables and figures).

Reads research/results/<run>/test_per_patient.csv. A run name is
<label>_seed<k>; seeds of the same label are pooled. All runs share the same
test patients (the IID split only reshuffles training cases), so methods are
compared patient by patient on identical cases.

Writes to research/results/comparison/:
  main_table.csv      one row per method: macro Dice (+ bootstrap 95% CI),
                      ET/TC/WT, worst hospital, HD95, unseen BraTS-Africa,
                      hospitals that gain over local-only, seed SD
  per_hospital.csv    Dice per hospital x method, and gain vs local-only
  pairwise.csv        every method vs each reference (local-only, FedAvg,
                      centralized): mean difference with hospital-stratified
                      bootstrap CI, Wilcoxon over patients and over hospitals,
                      Holm correction within each reference
  comparison.md       the three tables as markdown
  per_hospital.png, gain_vs_local.png

Usage: python compare.py [results_dir]
"""
import csv, json, re, sys
from collections import defaultdict
from pathlib import Path

import numpy as np
from scipy.stats import wilcoxon

ROOT = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parents[1] / "results"
OUT = ROOT / "comparison"
REFS = ["s2_local", "s3_fedavg_real", "s1_centralized"]
NICE = {"s1_centralized": "Centralized (pooled)", "s2_local": "Local-only", "s3_fedavg_real": "FedAvg",
        "s3_fedavg_iid": "FedAvg, IID split (reference)", "s4_fedprox": "FedProx", "s4_scaffold": "SCAFFOLD",
        "s4_fedbn": "FedBN", "s4_ditto": "Ditto", "s4_fedrep": "FedRep", "s5_proposed": "Proposed"}
B = 2000


def label_of(run):
    m = re.match(r"(.+)_seed(\d+)$", run)
    return (m.group(1), int(m.group(2))) if m else (run, 0)


def load():
    """-> {label: {seed: {case: row}}}"""
    runs = defaultdict(dict)
    for f in sorted(ROOT.glob("*/test_per_patient.csv")):
        if f.parent.name == "comparison":
            continue
        lab, seed = label_of(f.parent.name)
        with open(f) as fh:
            rows = {}
            for r in csv.DictReader(fh):
                for k in list(r):
                    if k.startswith(("dice_", "hd95_")):
                        r[k] = float(r[k])
                r["dice"] = np.mean([r["dice_ET"], r["dice_TC"], r["dice_WT"]])
                rows[r["case"]] = r
        runs[lab][seed] = rows
    return runs


def seed_mean(seeds):
    """average each patient's scores over seeds -> {case: row}"""
    cases = set.intersection(*(set(s) for s in seeds.values()))
    out = {}
    for c in cases:
        rs = [s[c] for s in seeds.values()]
        out[c] = {"hospital": rs[0]["hospital"], "case": c,
                  **{k: float(np.mean([r[k] for r in rs])) for k in rs[0] if k.startswith(("dice", "hd95"))}}
    return out


def by_hosp(rows, key="dice", unseen=False):
    d = defaultdict(list)
    for r in rows.values():
        if (r["hospital"] == "UNSEEN") == unseen:
            d[r["hospital"]].append(r[key])
    return d


def macro(rows, key="dice"):
    return float(np.mean([np.mean(v) for v in by_hosp(rows, key).values()]))


def boot_macro(rows, rng, key="dice"):
    """hospital-stratified bootstrap of the macro mean"""
    d = {h: np.array(v) for h, v in by_hosp(rows, key).items()}
    sims = [np.mean([rng.choice(v, len(v)).mean() for v in d.values()]) for _ in range(B)]
    return np.percentile(sims, [2.5, 97.5]).tolist()


def holm(ps):
    order = np.argsort(ps); adj = np.empty(len(ps)); run = 0
    for i, j in enumerate(order):
        run = max(run, min(1.0, (len(ps) - i) * ps[j])); adj[j] = run
    return adj.tolist()


def fmt(x, d=3):
    return "–" if x is None or (isinstance(x, float) and np.isnan(x)) else f"{x:.{d}f}"


def main():
    runs = load()
    if not runs:
        sys.exit(f"no test_per_patient.csv under {ROOT}")
    OUT.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(0)
    pooled = {lab: seed_mean(s) for lab, s in runs.items()}
    order = [l for l in NICE if l in pooled] + sorted(l for l in pooled if l not in NICE)
    hosp = sorted({r["hospital"] for p in pooled.values() for r in p.values() if r["hospital"] != "UNSEEN"})
    local = pooled.get("s2_local")

    # ---------------- main table
    main_rows = []
    for lab in order:
        p = pooled[lab]
        hm = {h: float(np.mean(v)) for h, v in by_hosp(p).items()}
        seed_macros = [macro(s) for s in runs[lab].values()]
        un = by_hosp(p, unseen=True).get("UNSEEN")
        hd = {k: float(np.mean([np.median(v) for v in by_hosp(p, f"hd95_{k}").values()])) for k in ("ET", "TC", "WT")}
        gains = None
        if local is not None and lab != "s2_local":
            lh = {h: float(np.mean(v)) for h, v in by_hosp(local).items()}
            gains = sum(hm[h] > lh[h] for h in hm if h in lh)
        ci = boot_macro(p, rng)
        worst = min(hm, key=hm.get)
        main_rows.append({
            "method": NICE.get(lab, lab), "label": lab, "seeds": len(runs[lab]), "test_patients": len(p),
            "macro_dice": macro(p), "ci_low": ci[0], "ci_high": ci[1],
            "seed_sd": float(np.std(seed_macros, ddof=1)) if len(seed_macros) > 1 else None,
            "dice_ET": macro(p, "dice_ET"), "dice_TC": macro(p, "dice_TC"), "dice_WT": macro(p, "dice_WT"),
            "patient_mean_dice": float(np.mean([r["dice"] for r in p.values() if r["hospital"] != "UNSEEN"])),
            "worst_hospital": worst, "worst_hospital_dice": hm[worst],
            "hd95_ET": hd["ET"], "hd95_TC": hd["TC"], "hd95_WT": hd["WT"],
            "unseen_africa_dice": float(np.mean(un)) if un else None,
            "hospitals_gaining_vs_local": f"{gains}/{len(hm)}" if gains is not None else None})
    with open(OUT / "main_table.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(main_rows[0])); w.writeheader(); w.writerows(main_rows)

    # ---------------- per hospital
    ph = []
    for h in hosp:
        row = {"hospital": h, "test_patients": len(by_hosp(next(iter(pooled.values())))[h])}
        for lab in order:
            v = by_hosp(pooled[lab]).get(h)
            row[lab] = float(np.mean(v)) if v else None
            if local is not None and lab != "s2_local" and v:
                row[f"{lab}_gain_vs_local"] = row[lab] - float(np.mean(by_hosp(local)[h]))
        ph.append(row)
    cols = ["hospital", "test_patients"] + order + [f"{l}_gain_vs_local" for l in order if l != "s2_local" and local]
    with open(OUT / "per_hospital.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols, extrasaction="ignore"); w.writeheader(); w.writerows(ph)

    # ---------------- pairwise vs references
    pw = []
    for ref in [r for r in REFS if r in pooled]:
        block = []
        for lab in order:
            if lab == ref:
                continue
            a, b = pooled[lab], pooled[ref]
            cases = sorted(c for c in set(a) & set(b) if a[c]["hospital"] != "UNSEEN")
            diff = np.array([a[c]["dice"] - b[c]["dice"] for c in cases])
            hd = defaultdict(list)
            for c, x in zip(cases, diff):
                hd[a[c]["hospital"]].append(x)
            hd = {h: np.array(v) for h, v in hd.items()}
            macro_d = float(np.mean([v.mean() for v in hd.values()]))
            sims = [np.mean([rng.choice(v, len(v)).mean() for v in hd.values()]) for _ in range(B)]
            hmeans = np.array([v.mean() for v in hd.values()])
            p_pat = wilcoxon(diff).pvalue if np.any(diff != 0) else 1.0
            p_h = wilcoxon(hmeans).pvalue if len(hmeans) >= 6 and np.any(hmeans != 0) else float("nan")
            block.append({"method": NICE.get(lab, lab), "reference": NICE.get(ref, ref), "patients": len(cases),
                          "hospitals": len(hd), "macro_dice_diff": macro_d,
                          "ci_low": float(np.percentile(sims, 2.5)), "ci_high": float(np.percentile(sims, 97.5)),
                          "hospitals_better": int((hmeans > 0).sum()),
                          "p_wilcoxon_patients": float(p_pat), "p_wilcoxon_hospitals": float(p_h)})
        if block:
            adj = holm([r["p_wilcoxon_patients"] for r in block])
            for r, q in zip(block, adj):
                r["p_holm_patients"] = q
        pw += block
    if pw:
        with open(OUT / "pairwise.csv", "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(pw[0])); w.writeheader(); w.writerows(pw)

    # ---------------- markdown
    md = ["# Article 1 comparison", "",
          f"Test patients per method: {main_rows[0]['test_patients']} (identical across methods). "
          "Macro Dice = mean over hospitals of the hospital's mean Dice (mean of ET, TC, WT); each hospital "
          "counts once. 95% CI: hospital-stratified bootstrap over patients "
          f"({B} resamples). HD95 in mm: mean over hospitals of the hospital median. Seeds are averaged per "
          "patient before comparison. Local-only has no unseen-site score: each hospital has its own model "
          "and there is no single model to apply to BraTS-Africa.", "",
          "## Main table", "",
          "| Method | Seeds | Macro Dice [95% CI] | ET | TC | WT | Worst hospital | HD95 ET/TC/WT | Unseen Africa | Hospitals > local |",
          "|---|---|---|---|---|---|---|---|---|---|"]
    for r in main_rows:
        sd = f" ±{r['seed_sd']:.3f}" if r["seed_sd"] else ""
        md.append(f"| {r['method']} | {r['seeds']} | {fmt(r['macro_dice'])}{sd} [{fmt(r['ci_low'])}, {fmt(r['ci_high'])}] "
                  f"| {fmt(r['dice_ET'])} | {fmt(r['dice_TC'])} | {fmt(r['dice_WT'])} "
                  f"| {r['worst_hospital']} {fmt(r['worst_hospital_dice'])} "
                  f"| {fmt(r['hd95_ET'],1)}/{fmt(r['hd95_TC'],1)}/{fmt(r['hd95_WT'],1)} "
                  f"| {fmt(r['unseen_africa_dice'])} | {r['hospitals_gaining_vs_local'] or '–'} |")
    if pw:
        md += ["", "## Pairwise differences (method minus reference, macro Dice)", "",
               "| Method | Reference | Δ macro Dice [95% CI] | Hospitals better | p (patients, Holm) | p (hospitals) |",
               "|---|---|---|---|---|---|"]
        for r in pw:
            md.append(f"| {r['method']} | {r['reference']} | {r['macro_dice_diff']:+.3f} [{r['ci_low']:+.3f}, {r['ci_high']:+.3f}] "
                      f"| {r['hospitals_better']}/{r['hospitals']} | {r['p_holm_patients']:.3g} | {r['p_wilcoxon_hospitals']:.3g} |")
    md += ["", "## Dice per hospital", "", "| Hospital | n | " + " | ".join(NICE.get(l, l) for l in order) + " |",
           "|---|---|" + "---|" * len(order)]
    for r in ph:
        md.append(f"| {r['hospital']} | {r['test_patients']} | " + " | ".join(fmt(r[l]) for l in order) + " |")
    (OUT / "comparison.md").write_text("\n".join(md) + "\n")

    # ---------------- figures
    import matplotlib; matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots(figsize=(11, 4.5))
    x = np.arange(len(hosp)); wd = 0.8 / len(order)
    for i, lab in enumerate(order):
        ax.bar(x + i * wd - 0.4 + wd / 2, [r[lab] or 0 for r in ph], wd, label=NICE.get(lab, lab))
    ax.set_xticks(x); ax.set_xticklabels(hosp); ax.set_ylabel("Mean Dice (ET, TC, WT)"); ax.set_ylim(0, 1)
    ax.legend(fontsize=7, ncol=3); ax.set_title("Test Dice per hospital")
    fig.tight_layout(); fig.savefig(OUT / "per_hospital.png", dpi=200); plt.close(fig)
    if local is not None:
        others = [l for l in order if l != "s2_local"]
        fig, ax = plt.subplots(figsize=(11, 4.5))
        for i, lab in enumerate(others):
            ax.bar(x + i * (0.8 / len(others)) - 0.4 + 0.4 / len(others),
                   [r.get(f"{lab}_gain_vs_local", 0) for r in ph], 0.8 / len(others), label=NICE.get(lab, lab))
        ax.axhline(0, color="k", lw=0.8); ax.set_xticks(x); ax.set_xticklabels(hosp)
        ax.set_ylabel("Dice gain over local-only"); ax.legend(fontsize=7, ncol=3)
        ax.set_title("Gain over training alone, per hospital")
        fig.tight_layout(); fig.savefig(OUT / "gain_vs_local.png", dpi=200); plt.close(fig)
    print((OUT / "comparison.md").read_text())


if __name__ == "__main__":
    main()
