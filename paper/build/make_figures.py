# Builds the results figure for the paper from the benchmark CSV.
#   python make_figures.py ["D:\RBP\Benchmark output"]
# Writes figs/fig_ba_curves.png (single IEEE column, 300 dpi).
import csv
import sys
from collections import defaultdict
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

RES = Path(sys.argv[1] if len(sys.argv) > 1 else r"D:\RBP\Benchmark output")
OUT = Path(__file__).resolve().parent / "figs"
OUT.mkdir(exist_ok=True)

ba = defaultdict(list)
with open(RES / "per_image_results.csv", newline="", encoding="utf-8") as f:
    for r in csv.DictReader(f):
        ba[(r["method"], r["attack"])].append(float(r["bit_accuracy_pct"]))
mean = lambda m, a: sum(ba[(m, a)]) / len(ba[(m, a)])

# Fixed categorical order (validated palette, slots 1-6); marker + dash as secondary encoding.
METHODS = [("LSB", "LSB", "#2a78d6", "o", "-"),
           ("DCT", "DCT", "#eb6834", "s", "-"),
           ("DWT", "DWT", "#1baf7a", "^", "-"),
           ("DWT-DCT-SVD", "DWT-DCT-SVD", "#eda100", "D", "--"),
           ("HiDDeN (combined-noise)", "HiDDeN-CN", "#e87ba4", "v", "--"),
           ("HiDDeN (jpeg-compression)", "HiDDeN-JC", "#008300", "P", "--")]

PANELS = [("(a) JPEG quality", ["none", "jpeg_q90", "jpeg_q70", "jpeg_q50", "jpeg_q30"],
           ["none", "90", "70", "50", "30"]),
          ("(b) Gaussian noise σ", ["none", "noise_s5", "noise_s10", "noise_s15"], ["0", "5", "10", "15"]),
          ("(c) Resized crop, area kept", ["none", "crop_resize_90", "crop_resize_75", "crop_resize_50"],
           ["100%", "90%", "75%", "50%"]),
          ("(d) Rotation", ["none", "rotate_+2", "rotate_+5", "rotate_+15"], ["0°", "2°", "5°", "15°"])]

plt.rcParams.update({"font.family": "serif", "font.serif": ["Times New Roman", "DejaVu Serif"],
                     "font.size": 7, "axes.linewidth": 0.5, "axes.edgecolor": "#555",
                     "xtick.major.width": 0.5, "ytick.major.width": 0.5,
                     "xtick.color": "#333", "ytick.color": "#333"})
fig, axes = plt.subplots(2, 2, figsize=(3.45, 3.0), sharey=True)
for ax, (title, attacks, labels) in zip(axes.flat, PANELS):
    x = range(len(attacks))
    ax.axhline(50, color="#999", lw=0.6, ls=":", zorder=0)
    for name, short, col, mk, ls in METHODS:
        if (name, attacks[0]) not in ba:
            continue
        ax.plot(x, [mean(name, a) for a in attacks], color=col, marker=mk, ls=ls, lw=1.2,
                ms=3.5, mec="white", mew=0.4, label=short)
    ax.set_title(title, fontsize=7, pad=3)
    ax.set_xticks(list(x), labels)
    ax.set_ylim(40, 102)
    ax.set_yticks([50, 60, 70, 80, 90, 100])
    ax.grid(axis="y", color="#e6e6e6", lw=0.4)
    ax.spines[["top", "right"]].set_visible(False)
    ax.tick_params(length=2, pad=1.5)
for ax in axes[:, 0]:
    ax.set_ylabel("Bit accuracy (%)")
h, l = axes[0, 0].get_legend_handles_labels()
fig.legend(h, l, loc="lower center", ncol=3, frameon=False, fontsize=6.5, handlelength=2.2,
           columnspacing=1.0, bbox_to_anchor=(0.5, -0.01))
fig.tight_layout(rect=(0, 0.1, 1, 1), h_pad=0.8, w_pad=0.6)
fig.savefig(OUT / "fig_ba_curves.png", dpi=300)
print("wrote", OUT / "fig_ba_curves.png")
