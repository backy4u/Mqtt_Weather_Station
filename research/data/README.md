# Data for the federated glioma study

Complete datasets only: every patient and every sequence or label a source provides.
Images are not stored in git (too large). The metadata tables are re-created exactly
by `scripts/fetch_metadata.sh` (written to `metadata/`); the other scripts fetch the
full images from their original sources.

## Status (2026-11-28)

| Dataset | Patients | What is complete | Source used | Status |
| --- | --- | --- | --- | --- |
| BraTS 2021 training | 1,251 | T1, T1-Gd, T2, FLAIR + expert masks | Kaggle `dschettler8845/brats-2021-task1` (13.4 GB, full archive) | Available on Kaggle |
| FeTS 2022 institution split | 1,251 cases, 23 institutions | Real hospital of every BraTS 2021 case | FeTS GitHub | In `metadata/` |
| UCSF-PDGM v5 | 495 patients (501 scans) | All sequences (incl. DWI, DTI, SWI, ASL, HARDI) + masks, 142 GB | TCIA Aspera package 1065 | Aspera works from a Kaggle notebook (tested) - see `fetch_tcia_aspera.sh` |
| UPenn-GBM MRI | 630 (671 scans) | Structural + DSC + DTI, 138 GB DICOM | NCI Imaging Data Commons over HTTPS | Script tested: `fetch_upenn_idc.py` |
| UPenn-GBM original masks | 611 scans automatic, 232 corrected | UPenn automatic + neuroradiologist-corrected masks | TCIA Aspera package 604 (69 GB NIfTI) | Aspera on Kaggle; IDC has only AI (AIMI) masks |
| BraTS-Africa | 146 | 4 sequences + masks | Kaggle `evgeniynn/brats-africa` (730 files = 146 x 5); TCIA package 948 | Available on Kaggle |
| TCGA-GBM / TCGA-LGG clinical | 617 / 516 | Demographics, diagnoses, exposures | NCI GDC API | In `metadata/` |
| OpenNeuro ds007045 (glioblastoma, 8 hospitals) | 363 | T1, T1-Gd, T2, FLAIR raw + MNI-registered + neuroradiologist-reviewed masks (363 patients in v2.0.1; the paper describes 337); sex, age, MGMT, scanner model, field strength per patient; 48 GB in full (19 GB raw + 29 GB preprocessed derivatives and masks); CC0 | OpenNeuro public S3 (HTTPS) | Metadata in `metadata/ds007045_*`; images downloadable directly |
| Erasmus Glioma Database | 774 | 4 sequences, grade, IDH, 1p/19q, masks | Health-RI XNAT (offline) | Data request email needed |
| LUMIERE | 91 | Longitudinal GBM MRI, automatic masks (DeepBraTumIA, HD-GLIO-AUTO), RANO ratings | Figshare | Kaggle copy has 69 patients only - use Figshare |

Kaggle copies that are **not** complete and must not be used:
`venkatacharan23/ucsf-upright-sir24` (all 495 patients but only 6 sequences and no masks),
`saifkhancse/ucsf-pdgm-part-1` (interrupted Aspera download, `.partial` files),
`vihansanthosh/ucsf-pdgm-full-62` (subset), `rukiyeaydn/ucsf-pdgm-filtered` (stripped).

## Key facts found while preparing the data

* FeTS institution 18 (382 cases) is UCSF: all 262 UCSF-PDGM patients that are in
  BraTS 2021 training fall there. Using UCSF-PDGM as an unseen hospital therefore
  requires removing institution 18 from training (`metadata/hospital_map.csv`).
* Case counts per FeTS institution are very uneven: 511, 382, 47, 35, 35, 34, 33, 30,
  22, then 15 down to 4.
* UPenn-GBM has no BraTS IDs. BraTS 2021 includes UPenn cases, so duplicates between
  UPenn-GBM and BraTS must be found by image matching before UPenn is used as a
  separate hospital (both are CaPTk-preprocessed to SRI24 space).

## Scripts

* `scripts/fetch_metadata.sh` - all small tables in `metadata/`
* `scripts/build_hospital_map.py` - BraTS case -> institution, UCSF overlap
* `scripts/fetch_upenn_idc.py` - full UPenn-GBM from IDC, DICOM -> NIfTI, resumable
* `scripts/fetch_tcia_aspera.sh` - UCSF-PDGM, UPenn NIfTI, BraTS-Africa from TCIA

## Licences

BraTS 2021 training, UCSF-PDGM, UPenn-GBM and BraTS-Africa: CC BY 4.0 (cite the
dataset papers). TCGA clinical data: NCI GDC open access. EGD: data use agreement.

## Prepared Article 2/3 data (Kaggle CPU sessions, 29 Nov 2026)

`prepared/` holds the manifest (every file in the TCIA package), one row per
prepared scan (files used, shape, spacing, raw labels, voxel counts, mask
used) and the list of scans that could not be prepared (empty for both).

| Collection | Package | Scans found / expected | Prepared | Masks |
|---|---|---|---|---|
| UCSF-PDGM v5 | 1065, 12,030 files, 142.3 GiB | 501 / 501 (495 patients, 6 follow-ups) | 501 | 501 provided |
| UPenn-GBM | 604, 10,647 files, 69.2 GiB | 671 / 671 (630 patients) | 671 | 147 expert-corrected, 464 automatic, 60 follow-ups without mask (images kept) |

Raw label sets: UCSF [0,1,2,4] 397, [0,2] 71, [0,2,4] 29, [0,1,2] 4; UPenn
(scans with a mask) [0,1,2,4] 604, [0,1,2] 4, [0,2] 2, [0,2,4] 1. Note: the
UPenn NIfTI package holds 147 expert-corrected mask files
(`images_segm/`), all of them listed as available in
`UPENN-GBM_data_availability.csv`. That file lists 232 scans with a corrected
segmentation; the other 85 are not in the package (checked file by file on
29 Nov). Those 85 scans use the automatic mask, and `mask_kind` in the cases
CSVs says which mask each scan used.

**UCSF-PDGM overlap with BraTS 2021 (from the metadata).** 298 of the 501
UCSF scans carry a `BraTS21 ID` (262 in the BraTS 2021 segmentation training
cohort, 36 in validation; 247 and 36 in the MGMT cohorts), including 5 of the
6 follow-up scans. The mapping is in `prepared/duplicates_ucsf_brats2021.csv`.
Article 1 trains on BraTS 2021 training data, so any Article 2/3 model that
starts from the Article 1 encoder must keep these patients out of its test
sets or report the overlap.

## Duplicate check (fedglio-dupcheck, Kaggle CPU, 29 Nov 2026)

Method in `sim/dup_check.py`: every scan in the same cached form, fingerprint
= FLAIR and T1-Gd brain crops resampled to 32^3, similarity = Pearson
correlation, maximum over the 8 axis flips. Raw outputs in
`prepared/duplicate_check/`.

**Positive control (UCSF-PDGM, BraTS 2021 ID known from the metadata).** Of the
262 UCSF scans in the BraTS 2021 training cohort, 260 have their true BraTS
case as the best match (2 failures, true scores 0.09 and 0.04). Best score of
any wrong BraTS case for these scans: at most 0.565. UCSF scans with no BraTS
ID (203): best score at most 0.513.

Rules, both taken from the control and applied unchanged:
* duplicate: best score > 0.565 (the highest wrong-match score in the
  control). Control: finds 223/262 known pairs (85%), 0 of 203 scans without
  a BraTS ID.
* possible duplicate (added after seeing the control, to catch more of the
  re-processed pairs): best score > 0.4 and tumour volume within 2% of the
  match. Both rules together: 251/262 known pairs (96%), 1 of 203 scans
  without a BraTS ID.

| Query | Scans | Duplicate | Possible | Not detected |
|---|---|---|---|---|
| UPenn-GBM vs BraTS 2021 | 671 (630 patients) | 403 scans, 399 patients | 6 scans, 6 patients | 262 scans, 225 patients |
| ds007045 vs BraTS 2021 | 363 | 0 (highest score 0.33) | 0 | 363 |
| ds007045 vs BraTS-Africa | 363 | 0 (highest score 0.41) | 0 | 363 |

274 UPenn scans match a BraTS case with correlation >= 0.999 (identical
images). The 4 UPenn follow-up scans flagged match the same BraTS case as that
patient's pre-operative scan. Per-scan results:
`prepared/duplicates_upenn_brats2021.csv`.

What this means:
* Article 1: no overlap was found between ds007045 (H10-H17) and BraTS 2021
  or BraTS-Africa, so no patient appears in two federation hospitals or in
  both the federation and the unseen test site. The method misses some
  duplicates (15% of the control pairs below the first rule; 1.5% of control
  pairs score below 0.33), so this is strong evidence, not proof.
* Articles 2 and 3: 399 (+6 possible) UPenn patients and 298 UCSF scans are
  also in BraTS 2021. A model that starts from the Article 1 encoder (trained
  on BraTS 2021) must keep them out of its test sets, or report results with
  and without them.
