# Reference and data audit (2026-11-28)

Scope: the three article documents and the literature-review document.

## References
- 197 unique identifiers (140 DOIs, 57 arXiv IDs) extracted and looked up in
  Crossref and the arXiv API (`resolve_references.py`, results in
  `reference_registry_lookup.json`). Every identifier resolves to a real
  record, and every record's title/first author matches the paper it is cited
  for. No fabricated reference was found.
- DataCite DOIs (TCIA 10.7937/*, OpenNeuro 10.18112/*) checked on the TCIA
  collection pages and the OpenNeuro API.
- Not in Crossref, confirmed elsewhere: Khand et al. 2025 (IJCSNS, DOI
  10.22937/IJCSNS.2025.25.7.4; KoreaScience record metadata) and Irshad et al.
  2025 (IEEE NER 2025 programme, paper FR2.R3.9).
- Year differences against Crossref were online-first vs issue dates; all now
  follow the issue/publication date. Fixed: Christodoulou et al. -> 2026.

## Numbers quoted from papers
Checked against abstracts and, where needed, open-access full texts. All
numbers checked were found in the cited paper (e.g. FeTS 2024 0.733/0.761/0.751,
HD95 ~33 mm; Swin UNETR test 0.853/0.927/0.876; Saeed 0.62, 585, 0.5682-0.6178;
Pati 71 sites, n = 6,314, 33%/23%; Protani 0.60/0.59/0.54, 4 clients;
Borazjani 16.27%; Frontiers papers' cohort sizes and metrics).
Limits: one- and two-digit numbers and qualitative judgements (e.g. "no XAI")
were not machine-checked.

## Dataset facts (from the source files)
- ds007045 participants.tsv: 363 patients; MGMT methylated/unmethylated
  Bologna 86/85, Karlsruhe 45/65, Novosibirsk 17/22, small hospitals 18/25;
  21 scanner models after merging case variants and the Magnetom prefix;
  field strength 3 T 247, 1.5 T 115, 1 T 1; Bologna 11 models, Karlsruhe 8.
- UCSF-PDGM metadata v5: 302/114 of 501 scans; 297/113 per patient (6 follow-up
  scans removed).
- UPENN-GBM clinical info v2.1: 121/170 of 671 scans; 111/151 per patient
  (pre-operative scans only).
- Article 1 cohort counts (1,251 / 363 / 146 and per-hospital counts) were
  checked on the data in S0 (`research/results/s0/s0_report.json`).

## Author lists (2026-11-28)
Every reference in Articles 1-3 now names the first three authors, then
"et al." when there are more than three. Author lists come from Crossref
(DOIs), the arXiv API (arXiv IDs), and, for dataset records and the two
self-citations, the providers' own pages (TCIA, OpenNeuro, KoreaScience, the
IEEE NER 2025 programme). `fetch_reference_authors.py` produced
`reference_authors.json`. A script check of the final documents found 224
author lists matching their records and none out of format.
One entry had no authors at all (Article 3, MM-PFL-ADP); it was replaced by
the full record: M A.S., Chowdhary C.L. (2026), Scientific Reports 16:21743,
doi:10.1038/s41598-026-49896-z (title as in the record).

## Evaluation metrics (29 Nov 2026)
Article 1 test passes record, per region: Dice, HD95, normalized surface Dice
at 1 and 2 mm (Nikolov et al. 2021, doi:10.2196/26151; recommended by Metrics
Reloaded, Maier-Hein et al. 2024, doi:10.1038/s41592-023-02151-z), sensitivity,
precision, and predicted and reference volume (mL). `seg_metrics` in
research/sim/fedglio.py was checked on synthetic spheres: Dice and HD95 equal
the earlier function exactly; a 2-voxel shift gives NSD 1.0 at 2 mm; a known
over-segmentation gives the exact expected precision; empty cases follow the
stated conventions. Runs tested before this change are re-tested from their
saved state (eval_only) so every method gets the same metric set.
