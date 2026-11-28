"""Assign every BraTS 2021 training case to its real contributing institution
(FeTS 2022 natural partition) and mark cases that are also in UCSF-PDGM.

Evidence that FeTS2022_NNNNN == BraTS2021_NNNNN: all 262 UCSF-PDGM patients
listed as BraTS 2021 training cases fall in FeTS institution 18, which is what
a one-to-one numbering predicts (checked 2026-11-28).

Output: research/data/metadata/hospital_map.csv with columns
  BraTS21_ID, FeTS_institution, in_UCSF_PDGM, UCSF_PDGM_ID
"""
import csv
from pathlib import Path

meta = Path(__file__).resolve().parents[1] / "metadata"
part = {int(r["Subject_ID"].split("_")[1]): r["Partition_ID"]
        for r in csv.DictReader(open(meta / "fets_partitioning_1.csv"))}
ucsf = {}
for r in csv.DictReader(open(meta / "UCSF-PDGM-metadata_v5.csv", encoding="utf-8-sig")):
    b = r["BraTS21 ID"].strip()
    if b.startswith("BraTS2021_"):
        ucsf[int(b.split("_")[1])] = r["ID"]

with open(meta / "hospital_map.csv", "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["BraTS21_ID", "FeTS_institution", "in_UCSF_PDGM", "UCSF_PDGM_ID"])
    for n in sorted(part):
        w.writerow([f"BraTS2021_{n:05d}", part[n], int(n in ucsf), ucsf.get(n, "")])

from collections import Counter
c = Counter(part.values())
print("cases:", len(part), "institutions:", len(c))
print("UCSF-PDGM overlap by institution:", Counter(part[n] for n in ucsf if n in part))
