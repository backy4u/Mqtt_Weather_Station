# Article 1 run queue (128³ patches, full data, protocol as in the article)

Each Kaggle session: 2x T4, one list of runs per GPU, run in order; training
stops 10.2 h after the session starts so test evaluation fits in the 12 h
limit. A run that does not finish saves state.pt and resumes in a later
session (that session lists the previous kernel in --source).

| # | Kernel | Runs file | Contents | Status |
|---|---|---|---|---|
| 1 | fedglio-s1s2-seed0 | s1s2_seed0.json | S1 centralized, S2 local (seed 0) | running |
| 2 | fedglio-s3-seed0 | s3_seed0.json | S3 FedAvg real split, FedAvg IID split | running |
| 3 | fedglio-c1-seed0 | c1_seed0.json | finish S2 local, S3 FedAvg real; FedProx mu 0.001 / 0.01 search | queued |
| 4 | fedglio-c2-seed0 | c2_seed0.json | finish S3 IID; FedProx mu 0.1; Ditto lambda 0.1 / 1.0 search | queued |
| 5-7 | fedglio-search-a/b/c | search_*.json | proposed method: rank 4/8/16 x tau 0.5/1/2 (50 rounds, seed 0) | queued |
| 8+ | final runs | written after the search | 9 methods x 3 seeds at 150 rounds, chosen settings | after search |

Hyperparameters are chosen on validation macro Dice only (search runs have
test evaluation switched off), then fixed before any final run.
