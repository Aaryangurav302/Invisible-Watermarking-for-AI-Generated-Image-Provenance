# Prints every number the paper's results tables use, from the benchmark CSVs.
#   python paper_numbers.py ["D:\RBP\Benchmark output"]
import csv
import sys
from collections import defaultdict
from pathlib import Path

RES = Path(sys.argv[1] if len(sys.argv) > 1 else r"D:\RBP\Benchmark output")
rows = list(csv.DictReader(open(RES / "per_image_results.csv", newline="", encoding="utf-8")))
methods = list(dict.fromkeys(r["method"] for r in rows))
ba, tpr, ph = defaultdict(list), defaultdict(list), defaultdict(list)
for r in rows:
    k = (r["method"], r["attack"])
    ba[k].append(float(r["bit_accuracy_pct"]))
    tpr[k].append(r["detected"] == "True")
m = lambda v: sum(v) / len(v)

TABLE4 = [("No attack", ["none"]),
          ("JPEG Q = 90", ["jpeg_q90"]), ("JPEG Q = 70", ["jpeg_q70"]), ("JPEG Q = 50", ["jpeg_q50"]),
          ("JPEG Q = 30", ["jpeg_q30"]),
          ("Resize 0.5", ["resize_0.5"]), ("Resize 0.75", ["resize_0.75"]), ("Resize 1.5", ["resize_1.5"]),
          ("Crop 90% + resize", ["crop_resize_90"]), ("Crop 75% + resize", ["crop_resize_75"]),
          ("Crop 50% + resize", ["crop_resize_50"]), ("Crop 50% in place", ["crop_pad_50"]),
          ("Rotation ±2°", ["rotate_+2", "rotate_-2"]), ("Rotation ±5°", ["rotate_+5", "rotate_-5"]),
          ("Rotation ±15°", ["rotate_+15", "rotate_-15"]),
          ("Noise σ = 5", ["noise_s5"]), ("Noise σ = 10", ["noise_s10"]), ("Noise σ = 15", ["noise_s15"]),
          ("Blur k = 3", ["blur_k3"]), ("Blur k = 5", ["blur_k5"]), ("Blur k = 7", ["blur_k7"]),
          ("Brightness/contrast", ["brightness_0.7", "brightness_1.3", "contrast_0.7", "contrast_1.3"]),
          ("Screenshot", ["screenshot"])]
GROUPS = [("Clean", ["none"]),
          ("JPEG", ["jpeg_q90", "jpeg_q70", "jpeg_q50", "jpeg_q30"]),
          ("Resize", ["resize_0.5", "resize_0.75", "resize_1.5"]),
          ("Crop + resize", ["crop_resize_90", "crop_resize_75", "crop_resize_50"]),
          ("Crop in place", ["crop_pad_90", "crop_pad_75", "crop_pad_50"]),
          ("Rotation", ["rotate_+2", "rotate_-2", "rotate_+5", "rotate_-5", "rotate_+15", "rotate_-15"]),
          ("Noise", ["noise_s5", "noise_s10", "noise_s15"]),
          ("Blur", ["blur_k3", "blur_k5", "blur_k7"]),
          ("Bright./contr.", ["brightness_0.7", "brightness_1.3", "contrast_0.7", "contrast_1.3"]),
          ("Screenshot", ["screenshot"])]

print("METHODS", methods)
print("\n# Table: bit accuracy (%)")
for lab, atts in TABLE4:
    print(f"{lab:22}", " ".join(f"{m([v for a in atts for v in ba[(n, a)]]):6.1f}" for n in methods))
print("\n# Table: TPR by group (%)")
for lab, atts in GROUPS:
    print(f"{lab:22}", " ".join(f"{100*m([v for a in atts for v in tpr[(n, a)]]):6.0f}" for n in methods))
print("\n# Group mean BA (%)")
for lab, atts in GROUPS:
    print(f"{lab:22}", " ".join(f"{m([v for a in atts for v in ba[(n, a)]]):6.1f}" for n in methods))
allatt = sorted({r["attack"] for r in rows} - {"none"})
print(f"{'MEAN all attacks':22}", " ".join(f"{m([v for a in allatt for v in ba[(n, a)]]):6.1f}" for n in methods))

print("\n# Invisibility")
inv = defaultdict(lambda: defaultdict(list))
for r in csv.DictReader(open(RES / "invisibility.csv", newline="", encoding="utf-8")):
    inv[r["method"]]["psnr"].append(float(r["psnr_db"])); inv[r["method"]]["ssim"].append(float(r["ssim"]))
for n in methods:
    p, s = inv[n]["psnr"], inv[n]["ssim"]
    print(f"{n:28} PSNR {m(p):.2f} (min {min(p):.2f}, max {max(p):.2f})  SSIM {m(s):.4f} (min {min(s):.4f})")
print("\n# Cost / FPR")
for r in csv.DictReader(open(RES / "cost_capacity.csv", newline="", encoding="utf-8")):
    print(r)
for r in csv.DictReader(open(RES / "false_positive_rate.csv", newline="", encoding="utf-8")):
    print(r)
print("\n# pHash")
for r in csv.DictReader(open(RES / "phash_vs_sha256.csv", newline="", encoding="utf-8")):
    print(r["attack"], r["mild"], r["mean_phash_dist"], r["phash_recall_at_tau"], r["sha256_recall"])
txt = (RES / "results_summary.md").read_text(encoding="utf-8")
print("\n" + txt[txt.index("## Provenance"):txt.index("## Provenance") + 300])
print(txt[txt.index("## Hypotheses"):txt.index("## Provenance")])
