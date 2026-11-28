# System design diagram prompts (Articles 1-3)

Every label below is taken from the article documents (System design, Data,
Models/hyperparameters sections). Do not let the drawing tool add components,
datasets or numbers that are not listed here.

Common style for all three: journal figure, white background, flat vector
boxes and arrows, sans-serif labels, navy (#1F3A5F) for shared/server parts,
teal (#2A9D8F) for hospital/local parts, orange (#E76F51) only for the
novel contribution, grey for evaluation. 16:9 landscape, readable at 2-column
width. A dashed boundary marks "stays inside the hospital"; only arrows that
cross it carry data off site, and each such arrow is labelled with what it
carries.

---

## Article 1 - Personalized domain-adaptive federated segmentation

Draw a left-to-right architecture diagram titled "Personalized federated
glioma segmentation across 17 real hospitals" with four zones.

Zone 1 "Data sources (split by the real acquiring hospital)":
- BraTS 2021 (1,251 cases) split by FeTS 2022 institution into H1 (inst. 1,
  511), H2 (inst. 18, UCSF, 382), H3-H8 (inst. 4, 13, 21, 6, 20, 16; 47, 35,
  35, 34, 33, 30) and H9 (15 small institutions pooled, 144).
- OpenNeuro ds007045 (363 patients): H10 Bologna 171, H11 Karlsruhe 110,
  H12 Novosibirsk 39, H13-H17 Turin, Tarragona, Foggia, Messina, Bari (14,
  11, 8, 7, 3).
- Held out: BraTS-Africa, 146 patients, "unseen hospital, never trained on".

Zone 2 "Inside each hospital (dashed boundary)": a stack of hospital cards,
one expanded:
- Preprocessing: crop to brain, z-score per sequence; input 4 channels T1,
  T1-Gd, T2, FLAIR; random 128^3 patches.
- Model: residual 3D U-Net (5 levels, 32-64-128-256-320 channels).
  Encoder drawn in navy = shared. Inside each encoder stage, a small orange
  block "LoRA adapter (rank r)" and an orange "local instance norm"; both
  labelled "stays local".
  Decoder drawn in navy = "aggregated by similarity".
  Output: 3 sigmoid maps ET, TC, WT.
- An orange block "Bottleneck summary: per-channel mean and variance, clipped
  to norm 1, + Gaussian noise (sigma = 0.1)".
- Local training: 50 steps per round, AdamW lr 2e-4, Dice + BCE.

Zone 3 "Server":
- "Sample 8 of 17 hospitals per round, probability proportional to
  sqrt(cases)".
- "Encoder: weighted average (case counts, capped at 3x median)".
- Orange: "Decoder: similarity-weighted average,
  w_k proportional to sqrt(n_k) * exp(-MMD(mu_k, mean mu) / tau)".
- Loop arrow "150 rounds".
Arrows hospital -> server labelled "encoder + decoder weights, noised
summary"; server -> hospital labelled "updated encoder and decoder".
No arrow carries images or masks.

Zone 4 "Evaluation" (grey):
- Per-hospital test (15%) with sliding-window inference + flip TTA.
- Metrics: Dice and HD95 for ET/TC/WT; macro Dice (each hospital counts
  once); worst-hospital Dice; gain vs local-only; unseen BraTS-Africa Dice;
  few-shot onboarding (5/10/20/40 cases, adapters + norm only vs full).
- Baselines box: local-only, centralized, FedAvg, FedProx, SCAFFOLD, FedBN,
  Ditto, FedRep.

---

## Article 2 - Federated explainable multimodal MGMT prediction

Draw a left-to-right pipeline titled "Federated MRI + clinical fusion with
measured explanations" with five zones.

Zone 1 "Cohorts as clients (MGMT methylated / unmethylated)":
- OpenNeuro ds007045: Bologna 86/85, Karlsruhe 45/65, Novosibirsk 17/22,
  pooled small hospitals 18/25 - "MRI + age, sex".
- UCSF-PDGM: 297/113 patients (302/114 scans) - "MRI + age, sex".
- UPenn-GBM: 111/151 patients (121/170 scans) - "MRI + age, sex".
- BraTS 2021 Task 2 hospitals - "MRI only (no clinical data)".
- Note: "leave-one-cohort-out external test: train on 3, test on the 4th".

Zone 2 "Inside each hospital (dashed boundary)":
- Image input: 4 sequences, 128^3 tumour-centred crop (centre from Article 1
  segmentation model at test time).
- Image branch: "Article 1 federated 3D U-Net encoder" -> global average
  pool -> 320-d -> dropout 0.3 -> project to 64-d.
- Clinical branch: age (standardized), sex, 2 missing flags -> MLP 4-32-32 ->
  64-d. A dotted alternative path "learned missing token" for MRI-only
  hospitals; note "modality dropout p = 0.3".
- Orange fusion block: "Gate g = sigmoid(W[h_img; h_clin]);
  h = g * h_img + (1 - g) * h_clin" -> head 64 -> 1 logit -> "MGMT
  methylated?".

Zone 3 "Server": FedAvg-style aggregation, 100 rounds, all clients each
round, 50 local steps, weighted by labelled cases. "Age mean/SD via secure
aggregation". Arrows carry "model weights" and "explanation scores only".

Zone 4 "Explanations (computed locally)" - three orange boxes:
1. Spatial: 3D Grad-CAM++ (last encoder stage) and Integrated Gradients
   (32 steps).
2. Sequence importance: IG per input channel + occlusion of each sequence.
3. Clinical attribution: KernelSHAP on the fusion head.

Zone 5 "Explanation scoring (grey, inside hospital; scores sent to server)":
deletion/insertion AUC vs random ordering; pointing game (tumour mask
dilated 5 mm); energy in mask; cascading randomization sanity check (SSIM);
cross-hospital stability (Spearman, Jensen-Shannon distance of sequence
importance). Prediction metrics: AUROC, threshold by Youden index.
Comparators box: MRI-only, late fusion, concatenation fusion,
clinical-only logistic regression; strategies local-only, centralized,
FedAvg, FedProx, FedBN, Article 1 personalized method.

---

## Article 3 - When can federated explanations be trusted?

Draw a diagram titled "Stress-testing federated explanations" built around a
central horizontal pipeline:
"Federated training -> Article 2 MRI + clinical model -> Explanation ->
Uncertainty layer -> Show explanation / Refer to clinician".

Above the pipeline, three stress boxes (orange outline), each with an arrow
into "Federated training", labelled "run separately":
1. Heterogeneity: Dirichlet alpha = 100, 1, 0.5, 0.1 (8 clients, size
   fixed) + the natural hospital split as reference.
2. Differential privacy: client-level DP-FedAvg, clip norm C, Gaussian noise;
   epsilon = 1, 4, 8, infinity at delta = 1e-5 (Renyi accountant); secure
   aggregation simulated.
3. Poisoning: 1 client (Bologna); intensity attack - brain voxels outside
   the tumour rescaled by 1 +/- 0.1 on all its scans, labels unchanged.
   Defences: FedAvg vs trimmed mean (10%) vs coordinate-wise median.

Below the pipeline, two measurement branches (grey):
A. "Scanner probe": features = frozen 320-d encoder bottleneck, and an
   explanation summary (4 sequence importances, attribution share outside
   the brain, Grad-CAM++ spatial entropy) -> L2 logistic regression ->
   targets: 8 scanner models, vendor, field strength (3 T vs 1.5 T),
   hospital. Two versions: across all patients, and within Bologna and
   within Karlsruhe only ("separates scanner from hospital"). Chance level
   1/8 and permutation test.
B. "Explanation quality": the Article 2 scores (deletion/insertion,
   pointing game, energy in mask, randomization check, cross-hospital
   stability) on the held-out cohort.

Uncertainty layer box (orange fill): MC dropout (20 passes), 5-model deep
ensemble, temperature scaling, split conformal (alpha = 0.1), Mahalanobis
OOD score, and "Grad-CAM++ map variance across MC passes". Decision diamond:
"entropy or map variance > 90th percentile on validation?" -> yes: "Refer"
(10% referral target); no: "Show prediction + explanation".

Output box on the right: "Breaking points: the alpha, epsilon and attack at
which explanation faithfulness or stability fails".
