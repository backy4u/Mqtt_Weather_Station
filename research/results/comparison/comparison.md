# Article 1 comparison

Test patients per method: 396 (identical across methods). Macro Dice = mean over hospitals of the hospital's mean Dice (mean of ET, TC, WT); each hospital counts once. 95% CI: hospital-stratified bootstrap over patients (2000 resamples). HD95 in mm: mean over hospitals of the hospital median. Seeds are averaged per patient before comparison. Local-only has no unseen-site score: each hospital has its own model and there is no single model to apply to BraTS-Africa.

## Main table

| Method | Seeds | Macro Dice [95% CI] | ET | TC | WT | Worst hospital (≥ 10 test) | Worst, any size | HD95 ET/TC/WT | Unseen Africa | Hospitals > local |
|---|---|---|---|---|---|---|---|---|---|---|
| Centralized (pooled) | 1 | 0.901 [0.884, 0.915] | 0.858 | 0.911 | 0.933 | H11 0.861 | H04 0.722 | 2.5/2.3/2.8 | 0.809 | 13/17 |
| Local-only | 1 | 0.860 [0.840, 0.877] | 0.817 | 0.838 | 0.923 | H09 0.848 | H17 0.643 | 3.8/7.1/5.2 | – | – |
| FedAvg | 1 | 0.910 [0.897, 0.921] | 0.874 | 0.917 | 0.938 | H09 0.869 | H04 0.734 | 2.3/2.5/2.7 | 0.839 | 15/17 |
| FedAvg, IID split (reference) | 1 | 0.906 [0.891, 0.919] | 0.862 | 0.918 | 0.939 | H11 0.867 | H04 0.704 | 2.4/2.1/2.8 | 0.823 | 15/17 |

## Pairwise differences (method minus reference, macro Dice)

| Method | Reference | Δ macro Dice [95% CI] | Hospitals better | p (patients, Holm) | p (hospitals) |
|---|---|---|---|---|---|
| Centralized (pooled) | Local-only | +0.041 [+0.033, +0.051] | 13/17 | 0.404 | 0.00168 |
| FedAvg | Local-only | +0.050 [+0.038, +0.063] | 15/17 | 0.404 | 0.00029 |
| FedAvg, IID split (reference) | Local-only | +0.047 [+0.037, +0.057] | 15/17 | 0.035 | 0.000381 |
| Centralized (pooled) | FedAvg | -0.009 [-0.018, -0.002] | 0/17 | 2.18e-05 | 1.53e-05 |
| Local-only | FedAvg | -0.050 [-0.063, -0.038] | 2/17 | 0.202 | 0.00029 |
| FedAvg, IID split (reference) | FedAvg | -0.003 [-0.010, +0.002] | 6/17 | 0.00112 | 0.487 |
| Local-only | Centralized (pooled) | -0.041 [-0.051, -0.032] | 4/17 | 0.232 | 0.00168 |
| FedAvg | Centralized (pooled) | +0.009 [+0.001, +0.017] | 17/17 | 1.46e-05 | 1.53e-05 |
| FedAvg, IID split (reference) | Centralized (pooled) | +0.005 [+0.002, +0.009] | 16/17 | 8.83e-21 | 0.00258 |

## Dice per hospital

| Hospital | n | Centralized (pooled) | Local-only | FedAvg | FedAvg, IID split (reference) |
|---|---|---|---|---|---|
| H01 | 78 | 0.920 | 0.922 | 0.924 | 0.924 |
| H02 | 57 | 0.915 | 0.918 | 0.919 | 0.922 |
| H03 | 6 | 0.878 | 0.892 | 0.880 | 0.878 |
| H04 | 6 | 0.722 | 0.684 | 0.734 | 0.704 |
| H05 | 6 | 0.948 | 0.911 | 0.950 | 0.950 |
| H06 | 6 | 0.915 | 0.856 | 0.917 | 0.917 |
| H07 | 6 | 0.957 | 0.925 | 0.959 | 0.962 |
| H08 | 6 | 0.907 | 0.883 | 0.909 | 0.911 |
| H09 | 21 | 0.862 | 0.848 | 0.869 | 0.878 |
| H10 | 27 | 0.899 | 0.916 | 0.909 | 0.909 |
| H11 | 17 | 0.861 | 0.856 | 0.870 | 0.867 |
| H12 | 6 | 0.933 | 0.917 | 0.939 | 0.938 |
| H13 | 3 | 0.804 | 0.779 | 0.870 | 0.838 |
| H14 | 2 | 0.956 | 0.912 | 0.961 | 0.956 |
| H15 | 1 | 0.972 | 0.924 | 0.976 | 0.974 |
| H16 | 1 | 0.915 | 0.829 | 0.921 | 0.918 |
| H17 | 1 | 0.949 | 0.643 | 0.955 | 0.959 |

## Secondary metrics, fairness and cost

Surface Dice (NSD) at 1 and 2 mm, sensitivity and precision: macro over hospitals, mean of ET/TC/WT; sensitivity and precision skip patients where they are undefined (empty reference or prediction). Volume error: median absolute difference in mL over federation patients. Spread: SD and best-minus-worst of hospital Dice. Cost: first round reaching 95% of the final validation macro Dice, and MB sent per client per round. – = not available for that run (older test files hold Dice and HD95 only until re-evaluated).

| Method | NSD 1 mm | NSD 2 mm | Sensitivity | Precision | Vol. error ET/TC/WT (mL) | Hospital SD | Best − worst | Rounds to 95% of final val. | MB/round/client |
|---|---|---|---|---|---|---|---|---|---|
| Centralized (pooled) | 0.852 | 0.913 | 0.901 | 0.919 | 1.09/0.93/3.77 | 0.063 | 0.250 | – | – |
| Local-only | 0.788 | 0.863 | 0.876 | 0.875 | 1.04/1.04/3.81 | 0.085 | 0.282 | – | – |
| FedAvg | 0.862 | 0.920 | 0.904 | 0.930 | 1.07/0.89/4.16 | 0.056 | 0.242 | 30 | 63.6 |
| FedAvg, IID split (reference) | 0.861 | 0.917 | 0.906 | 0.926 | 0.88/0.89/3.60 | 0.064 | 0.270 | 30 | 63.6 |

**Friedman test over the 17 hospitals** (4 methods): χ² = 30.95, p = 8.7e-07. Mean rank (1 = best): FedAvg 1.47, FedAvg, IID split (reference) 1.82, Centralized (pooled) 3.18, Local-only 3.53. Nemenyi post-hoc tests and the critical-difference diagram are produced once all methods are in.
