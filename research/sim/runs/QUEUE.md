# Article 1 run queue (128³ patches, full data, protocol as in the article)

Each Kaggle session: 2x T4, one list of runs per GPU, run in order; training
stops 10.2 h after the session starts so test evaluation fits in the 12 h
limit. A run that does not finish saves state.pt and resumes in a later
session (that session lists the previous kernel in --source).

| # | Kernel | Runs file | Contents | Status |
|---|---|---|---|---|
| 1 | fedglio-s1s2-seed0 | s1s2_seed0.json | S1 centralized, S2 local (seed 0) | done 28 Nov: S1 finished with test results; S2 paused after H10 (H11-H17 left) |
| 2 | fedglio-s3-seed0 | s3_seed0.json | S3 FedAvg real split, FedAvg IID split | done 20:12 UTC 28 Nov: paused at round 98 (real) and 85 (IID), state saved |
| 3 | fedglio-c1-seed0 | c1_seed0.json | finish S3 FedAvg real and IID; then FedProx mu 0.001 / 0.01 search | running since 20:33 UTC 28 Nov |
| 4 | fedglio-c2-seed0 | c2_seed0.json | finish S2 local; FedProx mu 0.1; Ditto lambda 0.1 / 1.0 search | running since 21:55 UTC 28 Nov (--source backy4u/fedglio-s1s2-seed0) |
| 5-7 | fedglio-search-a/b/c | search_*.json | proposed method: rank 4/8/16 x tau 0.5/1/2 (50 rounds, seed 0) | queued |
| 8+ | final runs | written after the search | 9 methods x 3 seeds at 150 rounds, chosen settings | after search |

**Full metric set (added 29 Nov).** Test passes now record, per region, Dice,
HD95, surface Dice at 1 and 2 mm, sensitivity, precision and predicted and
reference volume. Runs tested before this change (S1; and S2, S3 if their test
passes ran with the older code inside c1/c2) are re-evaluated from their saved
state with `"eval_only": true`, which reloads the same best checkpoint and
re-runs the same test pass:
`python launch.py fedglio-eval-s1 runs/eval_s1.json --source backy4u/fedglio-s1s2-seed0`
(about 1 GPU-hour per run; Dice and HD95 must reproduce the earlier values).

Hyperparameters are chosen on validation macro Dice only (search runs have
test evaluation switched off), then fixed before any final run.
