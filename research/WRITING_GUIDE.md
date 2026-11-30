# How the three articles will be written and presented

Drawn from close reading (30 Nov 2026) of published papers in our area, all
full texts held from the literature review:

* Pati et al. 2022, *Nat. Commun.* — federated glioblastoma segmentation, 71 sites
* Sheller et al. 2020, *Sci. Rep.* — federated vs centralized vs single-institution brain tumour segmentation
* FeTS Challenge 2024 report (arXiv 2512.06206) — federated aggregation benchmark on BraTS
* Chhetri et al. 2026, Med-MMFL (arXiv 2602.04416) — multimodal FL benchmark
* Ren et al. 2025, *Front.* — federated glioma segmentation + molecular markers incl. MGMT
* Mastoi et al. 2025, *Front. Oncol.* — explainable FL brain tumour classification
* arXiv 2610.39483 — does federated training degrade Grad-CAM faithfulness

Reporting standards checked on Crossref (30 Nov 2026):
CLAIM 2024 update (Tejani et al., *Radiol. Artif. Intell.*, doi:10.1148/ryai.240300),
TRIPOD+AI (Collins et al., *BMJ* 2024, doi:10.1136/bmj-2023-078378),
Metrics Reloaded (Maier-Hein et al., *Nat. Methods* 2024, doi:10.1038/s41592-023-02151-z).

## What the strong papers do

1. **The abstract carries the numbers.** Pati 2022 states the size (71 sites,
   6,314 patients), the comparison and the effect ("33% delineation
   improvement ... over a publicly trained model"). Ren 2025 uses a structured
   abstract (Background, Methods, Results, Conclusions) with every headline
   metric and the test-set size. No abstract says "promising results" without a number.
2. **Contributions close the introduction**, as a short numbered list
   (Pati 2022: "(i) ... (ii) ... iii) ..."). We already do this.
3. **Results sections use findings as subheadings.** Pati 2022: "Increased
   data can improve performance", "Data size alone may not predict success",
   "FL is robust to data quality issues". Sheller 2020: "Ample and diverse data
   are needed", "Collaborative learning is superior". Each subsection opens with
   the question, gives the comparison, then the number.
4. **Every comparison carries effect, test, p-value and n.** Pati 2022:
   "performance improvements of 15% (p_ET < 1×10⁻⁵) ... Wilcoxon signed-rank
   test"; non-significant results are reported as such ("p > 0.067").
5. **Figure captions stand alone.** Pati 2022 Fig. 2 states the data
   (n = 154 independent cases), each region, and what every box, whisker, line
   and marker means. A reader must not need the text to read the figure.
6. **Per-site results, not just a pooled mean.** Sheller 2020 shows a
   train-site × test-site matrix; FeTS 2024 uses box plots of Dice and HD95 per
   method across cases; Pati 2022 separates local validation from out-of-sample sites.
7. **A centralized reference sits beside the federated results** (Med-MMFL
   Table 3: "Centralized baseline performance ... for reference comparison").
8. **Hyperparameters in their own table** (Med-MMFL Table 6) and the data in a
   cohort table (FeTS Table 1: cases per split; Ren 2025: patient characteristics).
9. **Rankings across methods** are given with the ranking rule (FeTS Table 4)
   and convergence behaviour is a reported result (FeTS Fig. 4, "Convergence Score").
10. **Explainability is measured, not only shown.** arXiv 2610.39483 reports a
    faithfulness metric (AOPC) per configuration and explanation stability
    across rounds, with qualitative Grad-CAM panels as support only. Mastoi 2025
    shows saliency maps without a metric; we follow the former.
11. **Data and code availability are separate end sections** (Pati 2022).
12. **Limitations are stated plainly** (Mastoi 2025 §4.4; Pati 2022 discussion).

## Common shape of all three articles

Title · Structured abstract (≤250 words, every number from the result files) ·
Keywords · 1 Introduction (gap → question → numbered contributions) ·
2 Related work (with the comparison table and "This work" row) ·
3 Materials and methods (data and cohort table, federation, model, algorithms
and pseudocode, training details, hyperparameter table, evaluation and statistics) ·
4 Results (finding-style subheadings) · 5 Discussion (what it means, against
prior work, limitations) · 6 Conclusion · Data availability · Code availability ·
Ethics statement (public de-identified data) · Author contributions · Funding ·
Competing interests · References (journal style, first three authors then et al.).
The CLAIM 2024 checklist goes in the supplement of all three; Article 2 also
fills TRIPOD+AI (it is a prediction model).

## Article 1 (segmentation): planned results and displays

Findings (headings to be worded from the actual results once all runs finish):
* federated vs centralized (step-matched) vs local-only, per hospital;
* which hospitals gain and which lose (small hospitals H15–H17 separately);
* real vs IID split;
* personalization methods vs global methods;
* the unseen site (BraTS-Africa);
* communication and convergence.

Tables: cohort (17 hospitals, train/val/test), hyperparameters, main results
(macro Dice ET/TC/WT, HD95, NSD, worst hospital, 95% CI), pairwise tests
(Wilcoxon, Holm-corrected), secondary metrics.
Figures: Figure 1 state of the art (done); system design; per-hospital Dice
box plots for all methods; method × hospital heat map; validation curves over
rounds; example segmentations (one large, one small hospital, BraTS-Africa).

## Article 2 (MGMT prediction)

Structured like Ren 2025 with TRIPOD+AI items: cohort table (UCSF, UPenn;
patients excluded for BraTS overlap stated, see data/README.md), AUC with
95% CI, sensitivity/specificity at a fixed threshold, calibration plot,
federated vs centralized vs local, missing-modality results, explanation
faithfulness metrics with qualitative maps as support.

## Article 3 (trust in federated explanations)

Structured like arXiv 2610.39483: faithfulness (deletion/AOPC-type) and
stability metrics per configuration, explanation change across rounds and
clients, effect of privacy noise, with the statistical test for each comparison.

## Rules we keep

* Every number traces to a file in research/results (or the Article 2/3
  result folders); nothing is typed from memory.
* Non-significant and negative results are reported in the same detail.
* Deviations from the planned protocol are listed (fl.py DEVIATIONS) in Methods.
* Final layout follows the chosen journal's template once the venue is decided.
