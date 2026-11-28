#!/usr/bin/env bash
# Re-download the small public metadata tables kept in research/data/metadata.
set -euo pipefail
cd "$(dirname "$0")/../metadata"
B=https://www.cancerimagingarchive.net/wp-content/uploads
for f in UCSF-PDGM-metadata_v5.csv UCSF-PDGM-metadata_glossary.csv UPENN-GBM_clinical_info_v2.1.csv \
         UPENN-GBM_acquisition.csv UPENN-GBM_data_availability.csv BraTS-Africa_TCIA_datainfo_v2.xlsx; do
  curl -fsSL "$B/$f" -o "$f"
done
R=https://raw.githubusercontent.com/FeTS-AI/Challenge/main/Task_1/openfl-workspace/fets_challenge_workspace
for f in partitioning_1.csv partitioning_2.csv small_split.csv validation.csv; do curl -fsSL "$R/$f" -o "fets_$f"; done
for proj in TCGA-GBM TCGA-LGG; do
  curl -fsSL -G https://api.gdc.cancer.gov/cases \
    --data-urlencode "filters={\"op\":\"in\",\"content\":{\"field\":\"project.project_id\",\"value\":[\"$proj\"]}}" \
    --data-urlencode "expand=demographic,diagnoses,exposures" --data-urlencode "format=TSV" --data-urlencode "size=2000" \
    -o "gdc_clinical_$proj.tsv"
done
for f in participants.tsv participants.json README.txt dataset_description.json; do
  curl -fsSL "https://s3.amazonaws.com/openneuro.org/ds007045/$f" -o "ds007045_$f"
done
python3 ../scripts/build_hospital_map.py
