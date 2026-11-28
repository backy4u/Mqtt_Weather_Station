# Article 1 comparison

Test patients per method: 396 (identical across methods). Macro Dice = mean over hospitals of the hospital's mean Dice (mean of ET, TC, WT); each hospital counts once. 95% CI: hospital-stratified bootstrap over patients (2000 resamples). HD95 in mm: mean over hospitals of the hospital median. Seeds are averaged per patient before comparison. Local-only has no unseen-site score: each hospital has its own model and there is no single model to apply to BraTS-Africa.

## Main table

| Method | Seeds | Macro Dice [95% CI] | ET | TC | WT | Worst hospital | HD95 ET/TC/WT | Unseen Africa | Hospitals > local |
|---|---|---|---|---|---|---|---|---|---|
| Centralized (pooled) | 1 | 0.901 [0.883, 0.915] | 0.858 | 0.911 | 0.933 | H04 0.722 | 2.5/2.3/2.8 | 0.809 | – |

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
