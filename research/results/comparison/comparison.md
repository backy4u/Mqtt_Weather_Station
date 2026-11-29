# Article 1 comparison

Test patients per method: 396 (identical across methods). Macro Dice = mean over hospitals of the hospital's mean Dice (mean of ET, TC, WT); each hospital counts once. 95% CI: hospital-stratified bootstrap over patients (2000 resamples). HD95 in mm: mean over hospitals of the hospital median. Seeds are averaged per patient before comparison. Local-only has no unseen-site score: each hospital has its own model and there is no single model to apply to BraTS-Africa.

## Main table

| Method | Seeds | Macro Dice [95% CI] | ET | TC | WT | Worst hospital (≥ 10 test) | Worst, any size | HD95 ET/TC/WT | Unseen Africa | Hospitals > local |
|---|---|---|---|---|---|---|---|---|---|---|
| Centralized (pooled) | 1 | 0.901 [0.884, 0.915] | 0.858 | 0.911 | 0.933 | H11 0.861 | H04 0.722 | 2.5/2.3/2.8 | 0.809 | – |
| FedAvg | 1 | 0.910 [0.896, 0.922] | 0.874 | 0.917 | 0.938 | H09 0.869 | H04 0.734 | 2.3/2.5/2.7 | 0.839 | – |
| FedAvg, IID split (reference) | 1 | 0.906 [0.891, 0.919] | 0.862 | 0.918 | 0.939 | H11 0.867 | H04 0.704 | 2.4/2.1/2.8 | 0.823 | – |

## Pairwise differences (method minus reference, macro Dice)

| Method | Reference | Δ macro Dice [95% CI] | Hospitals better | p (patients, Holm) | p (hospitals) |
|---|---|---|---|---|---|
| Centralized (pooled) | FedAvg | -0.009 [-0.017, -0.002] | 0/17 | 1.46e-05 | 1.53e-05 |
| FedAvg, IID split (reference) | FedAvg | -0.003 [-0.010, +0.002] | 6/17 | 0.000561 | 0.487 |
| FedAvg | Centralized (pooled) | +0.009 [+0.001, +0.017] | 17/17 | 7.28e-06 | 1.53e-05 |
| FedAvg, IID split (reference) | Centralized (pooled) | +0.005 [+0.001, +0.009] | 16/17 | 5.89e-21 | 0.00258 |

## Dice per hospital

| Hospital | n | Centralized (pooled) | FedAvg | FedAvg, IID split (reference) |
|---|---|---|---|---|
| H01 | 78 | 0.920 | 0.924 | 0.924 |
| H02 | 57 | 0.915 | 0.919 | 0.922 |
| H03 | 6 | 0.878 | 0.880 | 0.878 |
| H04 | 6 | 0.722 | 0.734 | 0.704 |
| H05 | 6 | 0.948 | 0.950 | 0.950 |
| H06 | 6 | 0.915 | 0.917 | 0.917 |
| H07 | 6 | 0.957 | 0.959 | 0.962 |
| H08 | 6 | 0.907 | 0.909 | 0.911 |
| H09 | 21 | 0.862 | 0.869 | 0.878 |
| H10 | 27 | 0.899 | 0.909 | 0.909 |
| H11 | 17 | 0.861 | 0.870 | 0.867 |
| H12 | 6 | 0.933 | 0.939 | 0.938 |
| H13 | 3 | 0.804 | 0.870 | 0.838 |
| H14 | 2 | 0.956 | 0.961 | 0.956 |
| H15 | 1 | 0.972 | 0.976 | 0.974 |
| H16 | 1 | 0.915 | 0.921 | 0.918 |
| H17 | 1 | 0.949 | 0.955 | 0.959 |

## Secondary metrics, fairness and cost

Surface Dice (NSD) at 1 and 2 mm, sensitivity and precision: macro over hospitals, mean of ET/TC/WT; sensitivity and precision skip patients where they are undefined (empty reference or prediction). Volume error: median absolute difference in mL over federation patients. Spread: SD and best-minus-worst of hospital Dice. Cost: first round reaching 95% of the final validation macro Dice, and MB sent per client per round. – = not available for that run (older test files hold Dice and HD95 only until re-evaluated).

| Method | NSD 1 mm | NSD 2 mm | Sensitivity | Precision | Vol. error ET/TC/WT (mL) | Hospital SD | Best − worst | Rounds to 95% of final val. | MB/round/client |
|---|---|---|---|---|---|---|---|---|---|
| Centralized (pooled) | – | – | – | – | –/–/– | 0.063 | 0.250 | – | – |
| FedAvg | – | – | – | – | –/–/– | 0.056 | 0.242 | 30 | 63.6 |
| FedAvg, IID split (reference) | – | – | – | – | –/–/– | 0.064 | 0.270 | 30 | 63.6 |

**Friedman test over the 17 hospitals** (3 methods): χ² = 23.65, p = 7.33e-06. Mean rank (1 = best): FedAvg 1.35, FedAvg, IID split (reference) 1.71, Centralized (pooled) 2.94. Nemenyi post-hoc tests and the critical-difference diagram are produced once all methods are in.
