# Article 1 run queue (128³ patches, full data, protocol as in the article)

Paused 30 Nov to 7 Dec at the user's request. Resumed 7 Dec 2026 11:46 UTC: c3 and c4 launched together.

Each Kaggle session: 2x T4, one list of runs per GPU, run in order; training
stops 10.2 h after the session starts so test evaluation fits in the 12 h
limit. A run that does not finish saves state.pt and resumes in a later
session (that session lists the previous kernel in --source).

| # | Kernel | Runs file | Contents | Status |
|---|---|---|---|---|
| 1 | fedglio-s1s2-seed0 | s1s2_seed0.json | S1 centralized, S2 local (seed 0) | done 28 Nov: S1 finished with test results; S2 paused after H10 (H11-H17 left) |
| 2 | fedglio-s3-seed0 | s3_seed0.json | S3 FedAvg real split, FedAvg IID split | done 20:12 UTC 28 Nov: paused at round 98 (real) and 85 (IID), state saved |
| 3 | fedglio-c1-seed0 | c1_seed0.json | finish S3 FedAvg real and IID; then FedProx mu 0.001 / 0.01 search | done 29 Nov: S3 real and IID complete (150 rounds, tested); FedProx 0.001 paused at round 29, 0.01 at round 10 |
| 4 | fedglio-c2-seed0 | c2_seed0.json | finish S2 local; FedProx mu 0.1; Ditto lambda 0.1 / 1.0 search | done 09:00 UTC 29 Nov: S2 trained H11-H14 then stopped with an error at H15 (H15-H17 have no validation patients; fixed 29 Nov, final weights kept for those three, listed in DEVIATIONS); Ditto 0.1 paused at round 44 (val 0.8609 at round 40); FedProx 0.1 and Ditto 1.0 not started (GPU 0 stopped by the error, GPU 1 out of time) |
| 5-7 | fedglio-search-a/b/c | search_*.json | proposed method: rank 4/8/16 x tau 0.5/1/2 (50 rounds, seed 0). r4 tau 0.5 moved to c5 and r8 tau 1.0 moved from search_b to search_a on 8 Dec (each of the 9 runs is in exactly one file) | search-a launched 8 Dec 08:51 UTC; search-b, search-c queued |
| 7b | fedglio-f00 | f00.json | s5_proposed_seed0 (GPU0) + s4_fedprox_seed0 (GPU1), 2.75 h budget each, uses the ~4 GPU h left this week (user approved 13 Dec) | launched 13 Dec 16:53 UTC; ran about 18:00-21:41 UTC; COMPLETE, no errors. Paused with state.pt: s5_proposed_seed0 at round 26 (val Dice 0.8375 at round 20), s4_fedprox_seed0 at round 25 (0.8325 at round 20). f01 resumes both with --source backy4u/fedglio-f00 |
| 8 | fedglio-f01 | f01.json | s5_proposed_seed0 (GPU0) + s4_fedprox_seed0 (GPU1), resume from fedglio-f00 (rounds 26/25), 10 h | launched 21 Dec 20:47 UTC (the 19 Dec scheduled launch did not run: this session's worker was offline 18-21 Dec) |
| 9 | fedglio-f02 | f02.json | s4_ditto_seed0 (GPU0) + s4_scaffold_seed0 (GPU1), fresh, 10 h | launched 21 Dec 20:47 UTC |
| 10 | fedglio-f03 | f03.json | GPU0: s5_proposed_seed0 (4.5 h) then s4_ditto_seed0 (3.0 h); GPU1: s4_fedprox_seed0 (4.5 h) then s4_scaffold_seed0 (3.0 h); resumes from f01+f02 | COMPLETE 22 Dec ~20:00 UTC, no errors. FedProx seed 0 DONE (test macro Dice 0.903). Proposed paused at 142, Ditto at 62. SCAFFOLD (Option II) INVALID: never learned (val Dice 0.07-0.15, loss ~1.5 for 112 rounds); its logs are in research/results/_invalid/; fixed to Option I and renamed s4_scaffold_opt1_* so the bad state is never resumed. Launched 22 Dec 11:2x UTC. f01/f02 finished COMPLETE ~07:00 but their outputs could not be downloaded yet (Kaggle 429 rate limit on the output endpoint 08:46-11:20); budgets capped to fit the ~9.5 h quota left this week. A finished run resumed from state.pt only repeats its test pass |
| 11 | fedglio-f04 | f04.json | GPU0: s5_proposed_seed0 (round 142 -> 150 + test, 2 h cap) then s4_scaffold_opt1_seed0 (fresh); GPU1: s4_ditto_seed0 (round 62 ->) | WRITTEN 22 Dec, not launched (weekly quota used up). Launch after the 26 Dec 00:00 UTC reset with `--source backy4u/fedglio-f03` |
| 12 | fedglio-f05 | f05.json | s4_fedbn_seed0 (GPU0) + s4_fedrep_seed0 (GPU1), fresh | WRITTEN 22 Dec; launch together with f04 after the reset (no source) |
| 8+ | final runs | final_queue.json | 24 runs, see 'Final runs' below | written 12 Dec; first session after the 19 Dec quota reset |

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


| 5 | fedglio-c3-seed0 | c3_seed0.json | GPU0: finish S2 local (H15-H17 + test), FedProx 0.001, eval-only S3 real, eval-only S1. GPU1: Ditto 0.1, FedProx 0.01, eval-only S3 IID, Ditto 1.0 | done 8 Dec 07:56 UTC: S2 local complete (H15-H17 trained, tested: macro Dice 0.860); eval-only S1, S3 real, S3 IID reproduced Dice and HD95 exactly for all 396 patients (max difference 0) and added the full metric set; FedProx 0.001 and 0.01 and Ditto 0.1 searches complete at round 50; Ditto 1.0 paused at round 15 |
| 6 | fedglio-c4-seed0 | c4_seed0.json | GPU0: S1m centralized with the federated step budget (60,000 steps, about 13 h, needs two sessions); GPU1: FedProx 0.1 search | done 8 Dec 07:49 UTC: S1m paused at step 26,500/60,000 (val 0.9045); FedProx 0.1 search complete at round 50 |
| 7 | fedglio-c5-seed0 | c5_seed0.json | GPU0: continue S1m (step 26,500 → 60,000; needs one more session after this). GPU1: continue Ditto 1.0 (round 15 → 50), then search r4 tau 0.5 | done 9 Dec 04:44 UTC: Ditto 1.0 complete at round 50 (val 0.8589); r4 tau 0.5 paused at round 17; S1m crashed on resume (TypeError: RNG state must be a torch.ByteTensor: state.pt is loaded with map_location=cuda, which moved the saved RNG state to the GPU; fixed 9 Dec in fl.py set_rng_state). S1m state in fedglio-c4-seed0 is unchanged (step 26,500); GPU0 was idle for the rest of the session |
| 8 | fedglio-search-a | search_a.json | GPU0: r4 tau 1.0, r8 tau 1.0. GPU1: r4 tau 2.0, r8 tau 0.5 | done 8 Dec 19:12 UTC: r4 tau 1.0 (val 0.8694) and r4 tau 2.0 (val 0.8711) complete at round 50; r8 tau 1.0 paused at round 38, r8 tau 0.5 at round 40 |
| 9 | fedglio-c6-seed0 | c6_seed0.json | GPU0: continue r8 tau 1.0, then r8 tau 2.0. GPU1: continue r8 tau 0.5, then r16 tau 0.5, r16 tau 1.0 (replaces search_b) | launched 12 Dec 00:10 UTC; done 12 Dec 10:29 UTC: r8 tau 0.5 (0.8691), r8 tau 1.0 (0.8679), r8 tau 2.0 (0.8680), r16 tau 0.5 (0.8771) complete at round 50; r16 tau 1.0 paused at round 25 |
| 10 | fedglio-c7-seed0 | c7_seed0.json | GPU0: continue S1m (step 26,500 → 60,000). GPU1: continue r4 tau 0.5 (round 17 → 50), then r16 tau 2.0 (replaces search_c) | launched 12 Dec 00:10 UTC; done 12 Dec 10:34 UTC: S1m resumed on GPU with the RNG fix and reached step 51,000/60,000 (val 0.9059); r4 tau 0.5 (0.8737) and r16 tau 2.0 (0.8759) complete at round 50 |
| 11 | fedglio-c8-seed0 | c8_seed0.json | GPU0: finish S1m (step 51,000 → 60,000, then test). GPU1: finish r16 tau 1.0 (round 25 → 50), the last search run | done 12 Dec 19:58 UTC: S1m complete (60,000 steps, tested: macro Dice 0.918, all 396 patients + BraTS-Africa); r16 tau 1.0 complete at round 50 (0.87707). All search runs are done |

## Completion rules (agreed 29 Nov: complete every run; waiting for the GPU quota is fine)

1. A run is complete only when its log ends with `RESULT {"status": "done"...}`
   and, for test runs, `test_per_patient.csv` has all 396 federation patients
   (+146 BraTS-Africa for single-model methods). Search runs (test off) are
   complete at round 50.
2. Any run that ended `paused` (session time limit) is continued in the next
   session with `--source` set to the most recent kernel holding its state.pt.
   No run is dropped or shortened.
3. If a session ends with an error, read its log. A code error is fixed and
   the run relaunched from its last state.pt. A Kaggle quota or availability
   error is not a failure: relaunch the same session at the next check.
4. At most 2 sessions run at once. When the weekly GPU quota is used up,
   wait for the reset and continue; the order of the queue does not change.
5. Dice/HD95 from eval-only re-tests must match the original test pass;
   a mismatch is investigated before any result is reported.


## Article 2/3 preparation on CPU sessions (no GPU quota)

`research/sim/prep_tcia.py`: complete TCIA package by Aspera -> manifest of
every file -> every scan cropped, z-scored, float16 (T1, T1-Gd, T2, FLAIR) +
mask with raw labels; missing items listed with the reason. Output stays
under Kaggle's 20 GB per session, so UPenn-GBM is split in two parts.

| Kernel | Contents | Status |
|---|---|---|
| fedglio-prep-ucsf | UCSF-PDGM v5 (package 1065, 142 GB), all 501 scans | version 3 (streaming) done 29 Nov 15:18 UTC: manifest 12,030 files, 142.3 GiB; 501 scans found (expected 501), 501 prepared, 0 missing; 495 patients (6 follow-up scans); every scan has the provided tumour mask; raw labels [0,1,2,4] 397, [0,2] 71, [0,2,4] 29, [0,1,2] 4; cache 14.4 GiB. CSVs in research/data/prepared |
| fedglio-prep-upenn-1 | UPenn-GBM NIfTI (package 604, 69 GB), scans 1-335 | version 2 done 29 Nov: 671 scans in package (expected 671); 335 prepared, 0 not prepared: 117 expert mask, 187 automatic mask, 31 follow-ups (_21) images only (no mask in the package); cache 9.1 GiB. CSVs in research/data/prepared |
| fedglio-prep-upenn-2 | UPenn-GBM NIfTI, scans 336-671 | version 2 done 29 Nov: 336 prepared, 0 missing. Both parts: 671/671 scans of 630 patients; 611 pre-op scans (147 expert mask, 464 automatic), 60 follow-ups images only (no mask in package); manifest identical in both sessions |
| fedglio-dupcheck | sim/dup_check.py: UPenn vs BraTS 2021, ds007045 vs BraTS 2021 and vs BraTS-Africa, by image fingerprint (FLAIR + T1-Gd crops at 32^3, Pearson correlation, max over 8 flips). Positive control: the 262 UCSF scans whose metadata gives a BraTS 2021 training ID; the threshold comes from the control and is applied unchanged. UCSF vs BraTS from the metadata: 298 of 501 scans have a BraTS21 ID (prepared/duplicates_ucsf_brats2021.csv) | done 29 Nov 21:32 UTC: control 260/262 top-1; UPenn 399 patients duplicate + 6 possible; ds007045 none vs BraTS 2021 or BraTS-Africa. Details in research/data/README.md |

On completion: check scan counts against the TCIA pages (UCSF 501, UPenn 671),
read missing_*.csv, keep manifest/cases/missing CSVs in research/data/prepared/
(the cache stays on Kaggle as a kernel output and is used as an input source).

## Centralized reference: step-matched (decided 29 Nov)

Federated papers compare against a centralized model trained on the pooled
data with the same training budget and validation-based checkpoint
selection, so that the comparison is not confounded by under-training. FedAvg
gets 150 rounds x 8 clients x 50 local steps = 60,000 optimizer steps, so the
centralized reference (S1m) gets 60,000 steps at the same batch size, learning
rate schedule (cosine over the run), validation every 500 steps and best
checkpoint. The 7,500-step S1 run stays in the record and is reported as the
shorter-budget run; S1m is the centralized reference in the main comparison
and in the 3-seed final runs. Long centralized runs now save at every
500-step chunk and resume there in the next session.
Resume check (CPU, 29 Nov): a 6-step centralized run paused twice mid-run
and resumed reproduced the uninterrupted run exactly (same validation
history, max weight difference 0.0, same test Dice), after the random-number
state was added to the checkpoint.
Resume check (CPU, 7 Dec, code at commit 3a26ff1): a 3-round FedAvg run
(2 hospitals per round, 2 local steps) and a local-only run were each split
over 3 sessions by the time budget and resumed from state.pt. Both matched the
uninterrupted run exactly: loss history equal, max weight difference 0.0.
c3 and c4 were pushed before 3a26ff1, so they resume per round but their
federated runs are not RNG-exact across a pause; later kernels use 3a26ff1.
Launch c4 with
`python launch.py fedglio-c4-seed0 runs/c4_seed0.json --source <c3 kernel if it left FedProx 0.1 or anything paused>`
once c3 has finished.


## Search result and chosen settings (12 Dec 2026, validation macro Dice at round 50, seed 0)

Rule fixed before the search: highest validation macro Dice, no other criterion.
FedProx: mu 0.001 0.8674, mu 0.01 0.8630, mu 0.1 0.8469 -> mu 0.001.
Ditto: lambda 0.1 0.8614, lambda 1.0 0.8589 -> lambda 0.1.
Proposed (rank x tau): r4 0.8737/0.8694/0.8711, r8 0.8691/0.8679/0.8680,
r16 0.87715/0.87707/0.8759 (tau 0.5/1/2) -> rank 16, tau 0.5. r16 tau 0.5 and
tau 1.0 differ by 0.00008, which is within run-to-run noise; the rule is applied
as fixed and the near-tie is reported in the paper. All 9 settings lie within
0.0094 of each other. Note: Article 1 text and Figure 3 describe rank 8 (the
default); they are updated to rank 16 (adapters 25,600 parameters).

## Final runs (150 rounds; seeds 0, 1, 2)

The seed-0 runs of FedAvg (real split), local-only and step-matched centralized
already ran with the final protocol (same code path and settings; later code
changes only added metrics and fixed resume) and are used as seed 0. The other
24 runs are in final_queue.json, in this order: the six remaining methods at
seed 0 (proposed, FedProx, Ditto, SCAFFOLD, FedBN, FedRep), then all nine
methods at seed 1, then at seed 2. Each session takes two runs, one per GPU,
continuations of paused runs first, then the next runs from final_queue.json.
A 150-round federated run needs about two sessions (Ditto about three).
Exception (13 Dec, user approved): short session f00 with a 2.75 h budget per run, which stops and saves before the quota ends. Otherwise do not start final runs before the 19 Dec 00:00 UTC quota reset: about 4 GPU
hours were left this week, and a session stopped by the quota may lose its
output.

## SCAFFOLD fix (22 Dec)

The first seed-0 SCAFFOLD run used Option II control variates, c_i+ = c_i - c + (x - y)/(K lr), with the shared AdamW optimizer. Option II assumes plain SGD steps: with AdamW each step moves a parameter by about lr whatever its gradient, so the variate is of order 1 per parameter, far larger than real gradients, and the correction swamped training (validation Dice 0.07-0.15 for 112 rounds; FedAvg is 0.79 at round 10). fl.py now uses Option I (Karimireddy et al. 2020, eq. 4): c_i+ = local gradient at the server model, averaged over 10 minibatches (scaf_grad_batches). Runs are renamed s4_scaffold_opt1_seed{0,1,2}. CHECK at the first session: the round-10 validation Dice of s4_scaffold_opt1_seed0 must be close to the other methods' (about 0.79); if it is below 0.5, stop, report to the user, and do not continue SCAFFOLD.

DONE (23 Dec 02:50 UTC): Article 1 doc rev 123 — results table filled with 1-seed centralized, FedAvg, FedProx and local-only numbers from comparison/main_table; SCAFFOLD Option I written into the settings table and Algorithm block.
