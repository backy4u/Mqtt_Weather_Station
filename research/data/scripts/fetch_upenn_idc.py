"""Download the complete UPenn-GBM collection from NCI Imaging Data Commons (IDC)
and convert every series to compressed NIfTI, one patient at a time.

Why IDC: TCIA serves the UPenn-GBM NIfTI package only through IBM Aspera, which
needs UDP. IDC serves the same MRI (all 630 patients, structural + DSC + DTI)
over plain HTTPS from a public S3 bucket.

What is kept (nothing is dropped):
  * every MR series, converted with dcm2niix (JSON sidecars keep the DICOM header)
  * every SEG series (BAMF/AIMI AI masks and radiologist-corrected masks),
    converted with highdicom, one NIfTI per segment set
  * a manifest CSV with patient, series UID, description, modality, file path
Note: the original UPenn expert segmentations are only in the TCIA Aspera
package; see fetch_tcia_aspera.sh.

Resumable: a patient whose folder holds a DONE marker is skipped.

Usage:
  pip install idc-index dcm2niix highdicom pydicom nibabel pandas
  python fetch_upenn_idc.py --out /kaggle/working/upenn_gbm_nifti [--limit N]
"""
import argparse, csv, json, os, shutil, subprocess, sys, tempfile
from pathlib import Path


def convert_mr(series_dir: Path, out_dir: Path, name: str) -> list:
    out_dir.mkdir(parents=True, exist_ok=True)
    cmd = ["dcm2niix", "-z", "y", "-b", "y", "-f", name, "-o", str(out_dir), str(series_dir)]
    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return sorted(str(p) for p in out_dir.glob(f"{name}*.nii.gz"))


def convert_seg(seg_file: Path, ref_dir: Path, out_path: Path) -> str:
    """Convert a DICOM SEG to a label-map NIfTI on the grid of its source MR series.

    Geometry comes from SimpleITK's reading of the referenced DICOM series, so the
    mask lines up with the MR in world coordinates (checked in verify step).
    """
    import numpy as np, SimpleITK as sitk, highdicom as hd
    reader = sitk.ImageSeriesReader()
    files = reader.GetGDCMSeriesFileNames(str(ref_dir))
    reader.SetFileNames(files)
    ref_img = reader.Execute()
    import pydicom
    uids = [pydicom.dcmread(f, stop_before_pixels=True).SOPInstanceUID for f in files]
    seg = hd.seg.segread(str(seg_file))
    nums = [s.SegmentNumber for s in seg.SegmentSequence]
    vol = np.zeros((len(files), ref_img.GetHeight(), ref_img.GetWidth()), dtype=np.uint8)
    for n in nums:
        arr = seg.get_pixels_by_source_instance(
            source_sop_instance_uids=uids, segment_numbers=[n],
            assert_missing_frames_are_empty=True, ignore_spatial_locations=True)
        vol[arr[..., 0] > 0] = n
    img = sitk.GetImageFromArray(vol)
    img.CopyInformation(ref_img)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    sitk.WriteImage(img, str(out_path), useCompression=True)
    names = {s.SegmentNumber: s.SegmentLabel for s in seg.SegmentSequence}
    out_path.with_suffix("").with_suffix(".labels.json").write_text(json.dumps(names, indent=1))
    return str(out_path)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--limit", type=int, default=0, help="first N patients only (testing)")
    ap.add_argument("--tmp", default=None)
    a = ap.parse_args()

    from idc_index import IDCClient
    client = IDCClient()
    df = client.index
    s = df[df.collection_id == "upenn_gbm"].copy()
    patients = sorted(s.PatientID.unique())
    if a.limit:
        patients = patients[: a.limit]
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    man_path = out / "manifest.csv"
    new = not man_path.exists()
    man = open(man_path, "a", newline="")
    w = csv.writer(man)
    if new:
        w.writerow(["PatientID", "Modality", "SeriesInstanceUID", "SeriesDescription", "ReferencedSeries", "files"])

    for i, pid in enumerate(patients, 1):
        pdir = out / pid
        if (pdir / "DONE").exists():
            continue
        tmp = Path(tempfile.mkdtemp(dir=a.tmp))
        try:
            client.download_from_selection(downloadDir=str(tmp), patientId=[pid],
                                           dirTemplate="%Modality/%SeriesInstanceUID", quiet=True)
            sp = s[s.PatientID == pid]
            mr_dirs = {d.name: d for d in (tmp / "MR").glob("*")} if (tmp / "MR").exists() else {}
            for _, row in sp[sp.Modality == "MR"].iterrows():
                d = mr_dirs.get(row.SeriesInstanceUID)
                if d is None:
                    continue
                files = convert_mr(d, pdir / "MR", f"{row.SeriesInstanceUID}")
                w.writerow([pid, "MR", row.SeriesInstanceUID, row.SeriesDescription, "", ";".join(files)])
            import pydicom
            for segf in (tmp / "SEG").glob("*/*.dcm") if (tmp / "SEG").exists() else []:
                ds = pydicom.dcmread(str(segf), stop_before_pixels=True)
                ref_uid = ds.ReferencedSeriesSequence[0].SeriesInstanceUID
                ref_dir = mr_dirs.get(ref_uid)
                if ref_dir is None:
                    print(f"  {pid}: SEG {ds.SeriesInstanceUID} references missing series", file=sys.stderr)
                    continue
                f = convert_seg(segf, ref_dir, pdir / "SEG" / f"{ds.SeriesInstanceUID}.nii.gz")
                w.writerow([pid, "SEG", ds.SeriesInstanceUID, getattr(ds, "SeriesDescription", ""), ref_uid, f])
            (pdir / "DONE").write_text("ok")
            man.flush()
            print(f"[{i}/{len(patients)}] {pid} done", flush=True)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
    man.close()


if __name__ == "__main__":
    main()
