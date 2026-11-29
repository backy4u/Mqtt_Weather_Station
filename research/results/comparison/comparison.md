# Article 1 comparison

Test patients per method: 396 (identical across methods). Macro Dice = mean over hospitals of the hospital's mean Dice (mean of ET, TC, WT); each hospital counts once. 95% CI: hospital-stratified bootstrap over patients (2000 resamples). HD95 in mm: mean over hospitals of the hospital median. Seeds are averaged per patient before comparison. Local-only has no unseen-site score: each hospital has its own model and there is no single model to apply to BraTS-Africa.

## Main table

| Method | Seeds | Macro Dice [95% CI] | ET | TC | WT | Worst hospital (≥ 10 test) | Worst, any size | HD95 ET/TC/WT | Unseen Africa | Hospitals > local |
|---|---|---|---|---|---|---|---|---|---|---|
| Centralized (pooled) | 1 | 0.901 [0.884, 0.916] | 0.858 | 0.911 | 0.933 | H11 0.861 | H04 0.722 | 2.5/2.3/2.8 | 0.809 | – |

## Dice per hospital

| Hospital | n | Centralized (pooled) |
|---|---|---|
| H01 | 78 | 0.920 |
| H02 | 57 | 0.915 |
| H03 | 6 | 0.878 |
| H04 | 6 | 0.722 |
| H05 | 6 | 0.948 |
| H06 | 6 | 0.915 |
| H07 | 6 | 0.957 |
| H08 | 6 | 0.907 |
| H09 | 21 | 0.862 |
| H10 | 27 | 0.899 |
| H11 | 17 | 0.861 |
| H12 | 6 | 0.933 |
| H13 | 3 | 0.804 |
| H14 | 2 | 0.956 |
| H15 | 1 | 0.972 |
| H16 | 1 | 0.915 |
| H17 | 1 | 0.949 |

## Secondary metrics, fairness and cost

Surface Dice (NSD) at 1 and 2 mm, sensitivity and precision: macro over hospitals, mean of ET/TC/WT; sensitivity and precision skip patients where they are undefined (empty reference or prediction). Volume error: median absolute difference in mL over federation patients. Spread: SD and best-minus-worst of hospital Dice. Cost: first round reaching 95% of the final validation macro Dice, and MB sent per client per round. – = not available for that run (older test files hold Dice and HD95 only until re-evaluated).

| Method | NSD 1 mm | NSD 2 mm | Sensitivity | Precision | Vol. error ET/TC/WT (mL) | Hospital SD | Best − worst | Rounds to 95% of final val. | MB/round/client |
|---|---|---|---|---|---|---|---|---|---|
| Centralized (pooled) | – | – | – | – | –/–/– | 0.063 | 0.250 | – | – |
