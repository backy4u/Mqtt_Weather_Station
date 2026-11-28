#!/usr/bin/env bash
# Download complete TCIA NIfTI packages that are only offered through IBM Aspera.
#
# Aspera's FASP protocol uses UDP (port 33001). It does NOT work behind an
# HTTPS-only proxy (such as the Claude cloud session), so run this on a machine
# with normal internet: a university server, a workstation, or a Kaggle notebook
# with Internet enabled. Tested on Kaggle 2026-11-28: the BraTS-Africa package
# (730 files, 1.7 GB) downloaded completely in 262 s.
#
# Requirements: ruby >= 3.1 (apt-get install -y ruby-full), then:
#   gem install aspera-cli
#   ascli config transferd install        # fetches the ascp transfer binary
#
# Usage: bash fetch_tcia_aspera.sh <package> <destination>
#   package: ucsf_pdgm_v5 | upenn_gbm_nifti | upenn_gbm_v2 | brats_africa
#
# Sizes from the TCIA collection pages (checked 2026-11-28): UCSF-PDGM 142 GB
# (495 patients / 501 scans; all sequences incl. DWI/SWI/ASL/HARDI + masks),
# UPenn-GBM NIfTI 69 GB (incl. 611 automatic and 232 corrected segmentations),
# BraTS-Africa NIfTI 1.6 GB (146 patients).
set -euo pipefail

declare -A PKG=(
  [ucsf_pdgm_v5]='https://faspex.cancerimagingarchive.net/aspera/faspex?context=eyJyZXNvdXJjZSI6InBhY2thZ2VzIiwidHlwZSI6ImV4dGVybmFsX2Rvd25sb2FkX3BhY2thZ2UiLCJpZCI6IjEwNjUiLCJwYXNzY29kZSI6IjYxZmRlZDkzYzYzM2JhODIxNWYwZjBjMDU2YWRiNjk3Y2IwOTM4MDIiLCJwYWNrYWdlX2lkIjoiMTA2NSIsImVtYWlsIjoiaGVscEBjYW5jZXJpbWFnaW5nYXJjaGl2ZS5uZXQifQ=='
  [upenn_gbm_nifti]='https://faspex.cancerimagingarchive.net/aspera/faspex/public/package?context=eyJyZXNvdXJjZSI6InBhY2thZ2VzIiwidHlwZSI6ImV4dGVybmFsX2Rvd25sb2FkX3BhY2thZ2UiLCJpZCI6IjYwNCIsInBhc3Njb2RlIjoiYzJiMjI2Mzg5ZjljYWE0NWNkYjc4MzM4NWE4Yzc2MjBjNGU1NDY1MiIsInBhY2thZ2VfaWQiOiI2MDQiLCJlbWFpbCI6ImhlbHBAY2FuY2VyaW1hZ2luZ2FyY2hpdmUubmV0In0='
  [upenn_gbm_v2]='https://faspex.cancerimagingarchive.net/aspera/faspex/public/package?context=eyJyZXNvdXJjZSI6InBhY2thZ2VzIiwidHlwZSI6ImV4dGVybmFsX2Rvd25sb2FkX3BhY2thZ2UiLCJpZCI6IjkzOCIsInBhc3Njb2RlIjoiZGU4NmU1NDViMzExZTczMmU4YjVmYTQyNzlkZGYyNjUzOGY1MWY1NSIsInBhY2thZ2VfaWQiOiI5MzgiLCJlbWFpbCI6ImhlbHBAY2FuY2VyaW1hZ2luZ2FyY2hpdmUubmV0In0='
  [brats_africa]='https://faspex.cancerimagingarchive.net/aspera/faspex/public/package?context=eyJyZXNvdXJjZSI6InBhY2thZ2VzIiwidHlwZSI6ImV4dGVybmFsX2Rvd25sb2FkX3BhY2thZ2UiLCJpZCI6Ijk0OCIsInBhc3Njb2RlIjoiOTg2MzVlMGRmNzc3NWQ0NWJmZTQ2NjlhYzQwNjNmYjcxMjU0MzI1NyIsInBhY2thZ2VfaWQiOiI5NDgiLCJlbWFpbCI6ImhlbHBAY2FuY2VyaW1hZ2luZ2FyY2hpdmUubmV0In0='
)

name="${1:?package name}"; dest="${2:?destination folder}"
url="${PKG[$name]:?unknown package $name}"
mkdir -p "$dest"
# Add --http-proxy=URL if the machine needs a proxy for the HTTPS API calls.
ascli faspex5 packages receive --url="$url" --to-folder="$dest"
echo "Done: $name -> $dest"; du -sh "$dest"
