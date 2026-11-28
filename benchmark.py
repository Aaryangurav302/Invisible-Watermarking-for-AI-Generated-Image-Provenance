"""
Common benchmark: attack suite + metrics + expected-outcome check
=================================================================

Runs steps 3-5 of the paper's pipeline (Fig. 6) on the images that the five
method scripts have ALREADY generated:

    LSB output/                         <- lsb_watermark.py
    DCT output/                         <- dct_watermark.py
    DWT output/                         <- dwt_watermark.py
    Hybrid DWT-DCT-SVD output/          <- dwt_dct_svd_watermark.py
    Learning-Based Watermark output/    <- hidden_watermark.py (two checkpoints)
        combined-noise/
        jpeg-compression/

Two modes
---------
  default      : fair setting of Section IV. Every method re-embeds the SAME
                 30-bit image ID (L = 30, the HiDDeN payload) using the embed
                 functions imported from its script, and each method's strength
                 (DCT alpha, DWT alpha, hybrid Delta, HiDDeN residual scale) is
                 tuned by bisection so that the mean PSNR is >= --psnr-target
                 (38 dB). LSB has no strength to tune. The new watermarked PNGs
                 are saved in "<output>/watermarked/".
  --use-saved  : attack the PNGs the method scripts already saved, with each
                 script's own text payload and strength (the first pilot run).

In both modes every image goes through the same attack suite (Table II) and
is decoded with that method's own extractor, imported from its script.

Measured per method
-------------------
  * Invisibility : PSNR (Eq. 5) and SSIM (Eq. 6) between original and watermarked
  * Robustness   : bit accuracy BA (Eq. 7) after every attack
  * Detection    : TPR at the threshold T whose theoretical FPR (Eq. 4) <= --target-fpr
  * FPR          : empirical, on UNWATERMARKED images (see "negatives" below)
  * Cost         : payload bits, embed time, detect time (this machine)
  * Provenance   : pHash lookup (Eq. 8) vs exact SHA-256 lookup, per attack

Then it rebuilds Table III from the measurements and gives a verdict for each
hypothesis H1-H5 of Section V.

Negatives for the FPR
---------------------
The paper uses real COCO photos. Put them in a folder and pass --negatives.
Without it, the unwatermarked originals in "input images/" are used as a
stand-in, and the report says so.

Usage
-----
    python benchmark.py
    python benchmark.py --negatives "coco negatives" --target-fpr 1e-6
    python benchmark.py --quick            # fewer attacks, for a smoke test

Requires: numpy, pillow, opencv-python, scikit-image, PyWavelets, imagehash,
          torch, matplotlib
"""

import argparse
import csv
import hashlib
import math
import time
from collections import defaultdict
from pathlib import Path

import cv2
import imagehash
import numpy as np
import torch
from PIL import Image, ImageEnhance
from skimage.metrics import structural_similarity

import dct_watermark as dct_mod
import dwt_dct_svd_watermark as hyb_mod
import dwt_watermark as dwt_mod
import hidden_watermark as hid_mod
import lsb_watermark as lsb_mod

HERE = Path(__file__).resolve().parent
IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".bmp", ".tif", ".tiff", ".webp"}
KEY = "RBP-secret-key"
MESSAGE = "AI-GENERATED|SD3.5|{name}"


# ======================================================================
# Image I/O helpers
# ======================================================================
def load_rgb(path: Path) -> np.ndarray:
    return np.asarray(Image.open(path).convert("RGB"), dtype=np.uint8)


def read_csv(path: Path):
    with path.open(newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def write_csv(path: Path, rows):
    if not rows:
        return
    keys = list(rows[0].keys())
    for r in rows[1:]:
        keys += [k for k in r if k not in keys]
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=keys)
        w.writeheader()
        w.writerows(rows)


def psnr(a: np.ndarray, b: np.ndarray) -> float:
    mse = np.mean((a.astype(np.float64) - b.astype(np.float64)) ** 2)
    return float("inf") if mse == 0 else 10.0 * math.log10(255.0 ** 2 / mse)


def ssim(a: np.ndarray, b: np.ndarray) -> float:
    return float(structural_similarity(a, b, channel_axis=2, data_range=255))


# ======================================================================
# Attack suite (Table II). Every attack returns an image of the SAME size,
# so the fixed-grid decoders can read it ("then restore").
# ======================================================================
def _resize(img, w, h, interp=cv2.INTER_LINEAR):
    return cv2.resize(img, (w, h), interpolation=interp)


def jpeg(img, q):
    from io import BytesIO
    buf = BytesIO()
    Image.fromarray(img).save(buf, format="JPEG", quality=q)
    buf.seek(0)
    return load_rgb(buf)


def resize_restore(img, s):
    h, w = img.shape[:2]
    small = _resize(img, max(1, round(w * s)), max(1, round(h * s)),
                    cv2.INTER_AREA if s < 1 else cv2.INTER_CUBIC)
    return _resize(small, w, h, cv2.INTER_CUBIC)


def _center_box(shape, keep_area):
    h, w = shape[:2]
    side = math.sqrt(keep_area)
    ch, cw = round(h * side), round(w * side)
    y0, x0 = (h - ch) // 2, (w - cw) // 2
    return y0, x0, ch, cw


def crop_resize(img, keep_area):
    """Keep the central `keep_area` fraction, then scale back up (what a re-post does)."""
    y0, x0, ch, cw = _center_box(img.shape, keep_area)
    h, w = img.shape[:2]
    return _resize(img[y0:y0 + ch, x0:x0 + cw], w, h, cv2.INTER_CUBIC)


def crop_pad(img, keep_area):
    """Keep the central region IN PLACE and blank the rest (area loss, no re-scaling)."""
    y0, x0, ch, cw = _center_box(img.shape, keep_area)
    out = np.zeros_like(img)
    out[y0:y0 + ch, x0:x0 + cw] = img[y0:y0 + ch, x0:x0 + cw]
    return out


def rotate(img, deg):
    h, w = img.shape[:2]
    m = cv2.getRotationMatrix2D((w / 2, h / 2), deg, 1.0)
    return cv2.warpAffine(img, m, (w, h), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)


def gauss_noise(img, sigma, seed):
    rng = np.random.default_rng(seed)
    return np.clip(img.astype(np.float64) + rng.normal(0, sigma, img.shape), 0, 255).round().astype(np.uint8)


def blur(img, k):
    return cv2.GaussianBlur(img, (k, k), 0)


def brightness(img, f):
    return np.asarray(ImageEnhance.Brightness(Image.fromarray(img)).enhance(f))


def contrast(img, f):
    return np.asarray(ImageEnhance.Contrast(Image.fromarray(img)).enhance(f))


def screenshot(img, scale=0.8, gamma=1.1, border=0.02, q=85):
    """Rescale + gamma + border crop + JPEG, imitating a screen capture."""
    h, w = img.shape[:2]
    x = resize_restore(img, scale)
    x = (255.0 * (x / 255.0) ** gamma).round().clip(0, 255).astype(np.uint8)
    by, bx = round(h * border), round(w * border)
    x = _resize(x[by:h - by, bx:w - bx], w, h, cv2.INTER_CUBIC)
    return jpeg(x, q)


def build_attacks(quick: bool):
    """(name, group, fn(img, seed)). `group` is the Table III column it feeds."""
    A = [("none", "none", lambda x, s: x)]
    for q in ([90, 50] if quick else [90, 70, 50, 30]):
        A.append((f"jpeg_q{q}", "JPEG", lambda x, s, q=q: jpeg(x, q)))
    for sc in ([0.5] if quick else [0.5, 0.75, 1.5]):
        A.append((f"resize_{sc}", "Resize", lambda x, s, sc=sc: resize_restore(x, sc)))
    for k in ([0.75] if quick else [0.9, 0.75, 0.5]):
        A.append((f"crop_resize_{int(k*100)}", "Crop", lambda x, s, k=k: crop_resize(x, k)))
        A.append((f"crop_pad_{int(k*100)}", "Crop (in place)", lambda x, s, k=k: crop_pad(x, k)))
    for d in ([5] if quick else [2, -2, 5, -5, 15, -15]):
        A.append((f"rotate_{d:+d}", "Rotation", lambda x, s, d=d: rotate(x, d)))
    for sg in ([10] if quick else [5, 10, 15]):
        A.append((f"noise_s{sg}", "Noise", lambda x, s, sg=sg: gauss_noise(x, sg, s)))
    for k in ([5] if quick else [3, 5, 7]):
        A.append((f"blur_k{k}", "Blur", lambda x, s, k=k: blur(x, k)))
    for f in ([1.3] if quick else [0.7, 1.3]):
        A.append((f"brightness_{f}", "Brightness/contrast", lambda x, s, f=f: brightness(x, f)))
        A.append((f"contrast_{f}", "Brightness/contrast", lambda x, s, f=f: contrast(x, f)))
    A.append(("screenshot", "Screenshot", lambda x, s: screenshot(x)))
    return A


# Edits the paper calls "mild" for H5 (pHash should still link them).
MILD = {"none", "jpeg_q90", "jpeg_q70", "resize_0.75", "resize_1.5", "noise_s5", "blur_k3",
        "brightness_1.3", "contrast_1.3", "crop_resize_90", "rotate_+2", "rotate_-2", "screenshot"}


# ======================================================================
# Method adapters: expected bits, decoder, embedder (timing only).
# Parameters are read from each method's own report CSV.
# ======================================================================
class Method:
    """
    Common adapter. Two payload modes:
      id30   : every method carries the SAME 30-bit image ID that HiDDeN uses,
               first 30 bits of SHA-256(key | record) (paper: L = 30 for all five)
      record : each script's own framed text payload (as in the saved PNGs)
    `strength` is the one knob tuned for equal PSNR (alpha, Delta or HiDDeN residual scale).
    """
    name: str
    folder: Path
    suffix: str
    blind = True
    strength = None          # None = nothing to tune (LSB)
    strength_name = ""
    bounds = (None, None)    # search range for the PSNR tuning
    payload = "id30"

    def own_bits(self, stem): ...
    def embed_bits(self, original, bits): ...
    def decode(self, img, original, n_bits): ...

    def expected_bits(self, stem):
        if self.payload == "id30":
            return hid_mod.message_bits(MESSAGE.format(name=stem), KEY, hid_mod.MESSAGE_BITS)
        return self.own_bits(stem)

    def embed(self, original, stem):
        return self.embed_bits(original, self.expected_bits(stem))

    def report(self):
        return {r["image"]: r for r in read_csv(next(self.folder.glob("*_report.csv")))}

    def first_report_row(self):
        return next(iter(self.report().values()))


class LSB(Method):
    name, suffix = "LSB", "_lsb"

    def __init__(self):
        self.folder = HERE / "LSB output"
        self._perm = {}

    def own_bits(self, stem):
        return lsb_mod.build_payload_bits(MESSAGE.format(name=stem))

    def embed_bits(self, original, bits):
        return lsb_mod.embed_lsb(original, bits, KEY)

    def decode(self, img, original, n_bits):
        flat = img.reshape(-1)
        if flat.size not in self._perm:
            self._perm[flat.size] = lsb_mod.key_permutation(KEY, flat.size)
        return flat[self._perm[flat.size][:n_bits]] & 1   # raw LSBs, no CRC gate


class DCT(Method):
    name, suffix = "DCT", "_dct"
    strength_name, bounds = "alpha", (1e-4, 5.0)

    def __init__(self, informed=False):
        self.folder = HERE / "DCT output"
        self.strength = float(self.first_report_row()["alpha"])
        self.blind = not informed

    def own_bits(self, stem):
        return dct_mod.build_payload_bits(MESSAGE.format(name=stem))

    def embed_bits(self, original, bits):
        return dct_mod.embed_dct(original, bits, KEY, self.strength)

    def decode(self, img, original, n_bits):
        if self.blind:
            return dct_mod.extract_dct_blind(img, KEY, n_bits)[0]
        return dct_mod.extract_dct(img, original, KEY, n_bits)[0]


class DWT(Method):
    name, suffix = "DWT", "_dwt"
    strength_name, bounds = "alpha", (0.01, 200.0)

    def __init__(self, informed=False):
        self.folder = HERE / "DWT output"
        r = self.first_report_row()
        self.strength, self.wavelet = float(r["alpha"]), r["wavelet"]
        self.blind = not informed

    def own_bits(self, stem):
        return dwt_mod.build_payload_bits(MESSAGE.format(name=stem))

    def embed_bits(self, original, bits):
        return dwt_mod.embed_dwt(original, bits, KEY, self.strength, self.wavelet)

    def decode(self, img, original, n_bits):
        if self.blind:
            return dwt_mod.extract_dwt_blind(img, KEY, n_bits, self.wavelet)[0]
        return dwt_mod.extract_dwt(img, original, KEY, n_bits, self.wavelet)[0]


class Hybrid(Method):
    name, suffix = "DWT-DCT-SVD", "_dwtdctsvd"
    strength_name, bounds = "Delta", (0.5, 2000.0)

    def __init__(self):
        self.folder = HERE / "Hybrid DWT-DCT-SVD output"
        r = self.first_report_row()
        self.strength, self.band, self.block = float(r["delta"]), r["band"], int(r["block"])
        self.slot = int(r["payload_bits"]) // 8 - 8

    def own_bits(self, stem):
        return hyb_mod.build_payload_bits(MESSAGE.format(name=stem), self.slot)

    def embed_bits(self, original, bits):
        return hyb_mod.embed_hybrid(original, bits, KEY, self.strength, self.band, self.block)

    def decode(self, img, original, n_bits):
        return hyb_mod.extract_hybrid(img, KEY, self.strength, n_bits, self.band, self.block)[0]


class HiDDeN(Method):
    suffix = "_hidden"
    strength_name, bounds = "strength", (0.01, 1.0)   # >1 would amplify beyond the trained output

    def __init__(self, variant: str, checkpoint: Path, device):
        self.name = f"HiDDeN ({variant})"
        self.folder = HERE / "Learning-Based Watermark output" / variant
        self.device = device
        self.encoder, self.decoder, self.L = hid_mod.load_hidden(checkpoint, device)
        self.strength = float(self.first_report_row()["strength"])

    def own_bits(self, stem):
        return hid_mod.message_bits(MESSAGE.format(name=stem), KEY, self.L)

    def embed_bits(self, original, bits):
        return hid_mod.embed(original, bits, self.encoder, self.device, self.strength)

    def decode(self, img, original, n_bits):
        return hid_mod.extract(img, self.decoder, self.device)[0]


def build_methods(device, payload, informed=False):
    methods = [LSB(), DCT(informed), DWT(informed), Hybrid()]
    ckpts = {p.name.split("--")[0]: p for p in (HERE / "asset" / "hidden").glob("*.pyt")}
    for variant, ck in sorted(ckpts.items()):
        if (HERE / "Learning-Based Watermark output" / variant).is_dir():
            methods.append(HiDDeN(variant, ck, device))
    for m in methods:
        m.payload = payload
    return methods


# ======================================================================
# Fair tuning: pick each method's strength so the mean PSNR hits the target
# ======================================================================
def tune_strength(m, originals, stems, target, iters=14):
    """
    Bisection (on a log scale) for the LARGEST strength whose mean PSNR over
    `stems` is still >= target. PSNR falls monotonically as strength grows.
    Returns (strength, mean_psnr, note).
    """
    if m.strength is None:
        p = float(np.mean([psnr(originals[s], m.embed(originals[s], s)) for s in stems]))
        return None, p, "no strength parameter (fixed +/-1 grey level)"

    def mean_psnr(x):
        m.strength = x
        return float(np.mean([psnr(originals[s], m.embed(originals[s], s)) for s in stems]))

    lo, hi = m.bounds
    p_hi = mean_psnr(hi)
    if p_hi >= target:
        return hi, p_hi, f"target not reachable: max {m.strength_name}={hi} still gives {p_hi:.2f} dB"
    p_lo = mean_psnr(lo)
    if p_lo < target:
        return lo, p_lo, f"target not reachable: min {m.strength_name}={lo} gives only {p_lo:.2f} dB"
    for _ in range(iters):
        mid = math.sqrt(lo * hi)
        if mean_psnr(mid) >= target:
            lo = mid
        else:
            hi = mid
    return lo, mean_psnr(lo), ""


# ======================================================================
# Detection threshold (Eq. 4)
# ======================================================================
def binomial_fpr(L: int, T: int) -> float:
    return sum(math.comb(L, j) for j in range(T, L + 1)) / 2 ** L


def threshold_for(L: int, target: float) -> int:
    for T in range(L // 2, L + 1):
        if binomial_fpr(L, T) <= target:
            return T
    return L + 1


# ======================================================================
# pHash / SHA-256 provenance lookup (Eq. 8)
# ======================================================================
def phash_bits(img):
    return imagehash.phash(Image.fromarray(img)).hash.flatten()


def sha(img):
    return hashlib.sha256(np.ascontiguousarray(img).tobytes()).hexdigest()


# ======================================================================
# Main benchmark
# ======================================================================
def run(args):
    out_dir = Path(args.output)
    out_dir.mkdir(parents=True, exist_ok=True)
    device = torch.device(args.device)
    torch.set_grad_enabled(False)

    originals = {p.stem: load_rgb(p) for p in sorted(Path(args.input).iterdir())
                 if p.suffix.lower() in IMAGE_EXTS}
    if args.limit:
        originals = dict(list(originals.items())[:args.limit])
    stems = list(originals)

    neg_dir = Path(args.negatives) if args.negatives else None
    if neg_dir and neg_dir.is_dir():
        negatives = {p.stem: load_rgb(p) for p in sorted(neg_dir.iterdir()) if p.suffix.lower() in IMAGE_EXTS}
        neg_source = f"{len(negatives)} images from '{neg_dir.name}'"
    else:
        negatives = dict(originals)
        neg_source = (f"STAND-IN: the {len(negatives)} unwatermarked originals in 'input images' "
                      "(no COCO negatives supplied)")
    # Fixed-grid decoders need the watermark size; bring negatives to it.
    ref_shape = next(iter(originals.values())).shape
    negatives = {k: (v if v.shape == ref_shape else _resize(v, ref_shape[1], ref_shape[0], cv2.INTER_AREA))
                 for k, v in negatives.items()}

    attacks = build_attacks(args.quick)
    payload = "record" if args.use_saved else args.payload
    methods = build_methods(device, payload, args.informed)
    print(f"{len(stems)} images, {len(methods)} methods, {len(attacks)} attacks, device={device}, "
          f"payload={payload}, {'saved PNGs' if args.use_saved else f'regenerated at {args.psnr_target} dB'}\n",
          flush=True)
    tuning = {}

    per_image, invis, cost, fpr_rows, phash_rows = [], [], [], [], []
    phash_unrelated = []

    # pHash distances between unrelated originals -> false-match behaviour of the lookup
    ph_orig = {s: phash_bits(originals[s]) for s in stems}
    for i, a in enumerate(stems):
        for b in stems[i + 1:]:
            phash_unrelated.append(float(np.mean(ph_orig[a] != ph_orig[b])))

    for m in methods:
        t_start = time.perf_counter()
        if args.use_saved:
            wm = {s: load_rgb(m.folder / f"{s}{m.suffix}.png") for s in stems}
            tuning[m.name] = (m.strength, "saved PNGs")
        else:
            st, p, note = tune_strength(m, originals, stems, args.psnr_target)
            m.strength = st
            tuning[m.name] = (st, note)
            print(f"  {m.name:<28} {m.strength_name or '-'} = {st if st is None else round(st, 5)} "
                  f"-> mean PSNR {p:.2f} dB {note}", flush=True)
            wm = {s: m.embed(originals[s], s) for s in stems}
            wdir = out_dir / "watermarked" / m.name.replace(" ", "_").replace("(", "").replace(")", "")
            wdir.mkdir(parents=True, exist_ok=True)
            for s_ in stems:
                Image.fromarray(wm[s_]).save(wdir / f"{s_}{m.suffix}.png")
        exp = {s: m.expected_bits(s) for s in stems}
        Ls = {s: int(exp[s].size) for s in stems}       # text payloads differ in length per image
        Ts = {s: threshold_for(Ls[s], args.target_fpr) for s in stems}
        L, T = Ls[stems[0]], Ts[stems[0]]

        # ---- invisibility
        for s in stems:
            invis.append({"method": m.name, "image": s,
                          "psnr_db": round(psnr(originals[s], wm[s]), 2),
                          "ssim": round(ssim(originals[s], wm[s]), 4)})

        # ---- cost: embed time (re-run on the original) and detect time (clean decode)
        emb_t, det_t = [], []
        for s in stems[:args.timing_images]:
            t0 = time.perf_counter(); m.embed(originals[s], s); emb_t.append(time.perf_counter() - t0)
            t0 = time.perf_counter(); m.decode(wm[s], originals[s], Ls[s]); det_t.append(time.perf_counter() - t0)
        Lv = sorted(set(Ls.values()))
        cost.append({"method": m.name,
                     "strength": (f"{m.strength_name} = {m.strength:.4g}" if m.strength is not None else "n/a"),
                     "tuning_note": tuning[m.name][1],
                     "payload_bits_L": str(Lv[0]) if len(Lv) == 1 else f"{Lv[0]}-{Lv[-1]}",
                     "blind": m.blind,
                     "threshold_T": T if len(Lv) == 1 else f"{T} (for L={L})",
                     "theoretical_fpr_at_T": f"{binomial_fpr(L, T):.2e}",
                     "embed_ms": round(1000 * np.median(emb_t), 1),
                     "detect_ms": round(1000 * np.median(det_t), 1)})

        # ---- records for provenance lookup: pHash + SHA-256 of each watermarked image
        rec_ph = {s: phash_bits(wm[s]) for s in stems}
        rec_sha = {sha(wm[s]): s for s in stems}
        rec_ids, rec_mat = list(rec_ph), np.stack([rec_ph[s] for s in rec_ph])

        # ---- robustness
        for ai, (aname, group, fn) in enumerate(attacks):
            for si, s in enumerate(stems):
                attacked = fn(wm[s], 1000 * ai + si)
                bits = m.decode(attacked, originals[s], Ls[s])
                matches = int(np.sum(bits == exp[s]))
                L_s, T_s = Ls[s], Ts[s]
                h = phash_bits(attacked)
                d = np.mean(rec_mat != h, axis=1)
                best = int(np.argmin(d))
                per_image.append({
                    "method": m.name, "attack": aname, "group": group, "image": s,
                    "bit_accuracy_pct": round(100.0 * matches / L_s, 2),
                    "exact_payload": matches == L_s,
                    "detected": matches >= T_s,
                    "psnr_attacked_vs_wm_db": round(psnr(wm[s], attacked), 2),
                    "phash_dist_to_own_record": round(float(d[rec_ids.index(s)]), 4),
                    "phash_nearest_is_own": rec_ids[best] == s,
                    "phash_nearest_dist": round(float(d[best]), 4),
                    "sha256_match": rec_sha.get(sha(attacked)) == s,
                })

        # ---- empirical FPR on unwatermarked negatives
        hits = []
        for k, neg in negatives.items():
            # A non-blind decoder needs "the original"; for a real negative the
            # honest choice is the negative itself, which gives a zero correlation.
            # (blind decoders ignore the second argument)
            for s in stems[:args.fpr_ids]:       # test every negative against several image IDs
                bits = m.decode(neg, neg, Ls[s])
                hits.append(int(np.sum(bits == exp[s])) >= Ts[s])
        fpr_rows.append({"method": m.name, "negatives": len(negatives), "trials": len(hits),
                         "false_positives": int(sum(hits)),
                         "empirical_fpr": round(sum(hits) / len(hits), 4),
                         "note": "" if m.blind else "non-blind decoder: FPR not meaningful without an original"})
        print(f"  {m.name:<28} L={L:<4} T={T:<4} done in {time.perf_counter() - t_start:6.1f} s", flush=True)

    write_csv(out_dir / "per_image_results.csv", per_image)
    write_csv(out_dir / "invisibility.csv", invis)
    write_csv(out_dir / "cost_capacity.csv", cost)
    write_csv(out_dir / "false_positive_rate.csv", fpr_rows)

    summarize(out_dir, methods, attacks, per_image, invis, cost, fpr_rows, phash_unrelated,
              neg_source, args, len(stems))


# ======================================================================
# Summaries, Table III, hypotheses
# ======================================================================
def rate_robust(ba):
    return "Good" if ba >= 90 else "Medium" if ba >= 75 else "Weak" if ba >= 60 else "Fails"


def rate_invis(p):
    return "Very high" if p >= 45 else "High" if p >= 38 else "Medium to high" if p >= 33 else "Medium"


EXPECTED_T3 = {
    "LSB":         ["Very high", "Fails", "Fails", "Fails", "Very low"],
    "DCT":         ["High", "Good", "Medium", "Weak", "Low"],
    "DWT":         ["High", "Medium", "Good", "Weak", "Low"],
    "DWT-DCT-SVD": ["High", "Good", "Good", "Weak", "Low"],
    "Learned":     ["Medium to high", "Good", "Good", "Medium", "High"],
}


def summarize(out_dir, methods, attacks, rows, invis, cost, fpr_rows, ph_unrel, neg_source, args, n_img):
    names = [m.name for m in methods]
    ba = defaultdict(list); det = defaultdict(list); ex = defaultdict(list)
    ph_own = defaultdict(list); sha_ok = defaultdict(list); ph_d = defaultdict(list)
    for r in rows:
        k = (r["method"], r["attack"])
        ba[k].append(r["bit_accuracy_pct"]); det[k].append(r["detected"]); ex[k].append(r["exact_payload"])
        ph_d[k].append(r["phash_dist_to_own_record"])
        sha_ok[k].append(r["sha256_match"])
    mean = lambda v: float(np.mean(v)) if v else float("nan")

    # ---- method x attack summary
    summ = []
    for a, g, _ in attacks:
        row = {"attack": a, "group": g}
        for n in names:
            row[f"{n} BA%"] = round(mean(ba[(n, a)]), 1)
            row[f"{n} TPR"] = round(mean(det[(n, a)]), 2)
        summ.append(row)
    write_csv(out_dir / "summary_by_attack.csv", summ)

    group_ba = lambda n, g: mean([v for (mn, a), vals in ba.items() if mn == n
                                  for v in vals if next(x[1] for x in attacks if x[0] == a) == g])
    att_ba = lambda n, a: mean(ba[(n, a)])
    psnr_m = {n: mean([r["psnr_db"] for r in invis if r["method"] == n]) for n in names}
    ssim_m = {n: mean([r["ssim"] for r in invis if r["method"] == n]) for n in names}
    cost_m = {c["method"]: c for c in cost}
    fpr_m = {f["method"]: f for f in fpr_rows}

    # ---- pHash threshold tau: midway between the 95th pct of mild-edit distances and the
    #      5th pct of unrelated-image distances (the paper says tau comes from our own data)
    mild_d = [d for (n, a), v in ph_d.items() if a in MILD for d in v]
    tau = args.tau if args.tau is not None else round(float(
        (np.percentile(mild_d, 95) + np.percentile(ph_unrel, 5)) / 2), 4)
    false_match = mean([d <= tau for d in ph_unrel])

    ph_rows = []
    for a, g, _ in attacks:
        ds = [d for n in names for d in ph_d[(n, a)]]
        ph_rows.append({"attack": a, "mild": a in MILD,
                        "mean_phash_dist": round(mean(ds), 4),
                        "phash_recall_at_tau": round(mean([d <= tau for d in ds]), 3),
                        "sha256_recall": round(mean([x for n in names for x in sha_ok[(n, a)]]), 3)})
    write_csv(out_dir / "phash_vs_sha256.csv", ph_rows)

    # ---- Table III measured
    learned = [n for n in names if n.startswith("HiDDeN")]
    cost_ms = {n: cost_m[n]["embed_ms"] + cost_m[n]["detect_ms"] for n in names}
    cmin = min(cost_ms.values())
    rate_cost = lambda n: ("Very low" if cost_ms[n] <= 3 * cmin else "Low" if cost_ms[n] <= 100
                           else "Medium" if cost_ms[n] <= 300 else "High")
    t3 = []
    for n in names:
        meas = [rate_invis(psnr_m[n]), rate_robust(group_ba(n, "JPEG")), rate_robust(group_ba(n, "Resize")),
                rate_robust(group_ba(n, "Crop")), rate_cost(n)]
        expv = EXPECTED_T3["Learned" if n in learned else n]
        t3.append((n, meas, expv))

    # ---- hypotheses
    H = []
    lsb_hits = [att_ba("LSB", a) for a in ("jpeg_q90", "resize_0.75", "screenshot") if ("LSB", a) in ba]
    H.append(("H1", "LSB fails almost every attack (BA ~50% after one JPEG save, resize or screenshot)",
              all(abs(v - 50) <= 10 for v in lsb_hits),
              f"LSB BA after JPEG q90 / resize 0.75 / screenshot = {', '.join(f'{v:.1f}%' for v in lsb_hits)}; "
              f"attacks with BA>=90%: {sum(att_ba('LSB', a) >= 90 for a, _, _ in attacks) - 1} of {len(attacks) - 1}"))

    h2 = []
    for n in ("DCT", "DWT"):
        mod_jpeg = mean([att_ba(n, a) for a in ("jpeg_q70", "jpeg_q50") if (n, a) in ba])
        noise = mean([att_ba(n, a) for a in ("noise_s5", "noise_s10") if (n, a) in ba])
        geo = mean([att_ba(n, a) for a, g, _ in attacks if g in ("Crop", "Rotation")])
        ok = psnr_m[n] >= 38 and mod_jpeg >= 90 and noise >= 90 and geo < 75
        h2.append((ok, f"{n}: PSNR {psnr_m[n]:.1f} dB, JPEG q70/50 {mod_jpeg:.1f}%, noise s5/10 {noise:.1f}%, "
                       f"crop+rotation {geo:.1f}%"))
    H.append(("H2", "DCT and DWT survive moderate JPEG and noise at PSNR > ~38 dB but are weak against crop and rotation",
              all(o for o, _ in h2), "; ".join(t for _, t in h2)))

    overall = {n: mean([att_ba(n, a) for a, _, _ in attacks if a != "none"]) for n in names}
    best = max(overall, key=overall.get)
    slowest = max(cost_ms, key=cost_ms.get)
    H.append(("H3", "The learned method is the most robust overall but the slowest (GPU memory not measured on CPU)",
              best in learned and slowest in learned,
              "mean BA over all attacks: " + ", ".join(f"{n} {v:.1f}%" for n, v in overall.items())
              + f"; slowest = {slowest} ({cost_ms[slowest]:.0f} ms embed+detect)"))

    heavy = {n: att_ba(n, "crop_resize_50") for n in names if (n, "crop_resize_50") in ba}
    H.append(("H4", "Heavy cropping stays hard for every method (regeneration / removal NOT implemented)",
              bool(heavy) and all(v < 75 for v in heavy.values()),
              "BA after 50% resized crop: " + ", ".join(f"{n} {v:.1f}%" for n, v in heavy.items())))

    mild_ph = mean([r["phash_recall_at_tau"] for r in ph_rows if r["mild"] and r["attack"] != "none"])
    edited_sha = mean([r["sha256_recall"] for r in ph_rows if r["attack"] != "none"])
    H.append(("H5", "pHash links mildly edited copies to their records; SHA-256 always fails",
              mild_ph >= 0.9 and edited_sha == 0,
              f"tau = {tau}; pHash recall on mild edits = {mild_ph:.3f}; SHA-256 recall on any edit = "
              f"{edited_sha:.3f}; false-match rate between unrelated images at tau = {false_match:.3f}"))

    # ---- markdown report
    L = []
    L.append("# Benchmark results (pilot run)\n")
    L.append(f"Measured on {n_img} Stable Diffusion 3.5 images (512x512) from 'input images'. "
             "This is a pilot run, not the full few-hundred-image study.\n")
    if args.use_saved:
        L.append("- Mode: saved PNGs from each method folder, each script's own text payload and strength")
    else:
        L.append(f"- Mode: regenerated with the common {hid_mod.MESSAGE_BITS}-bit image ID for every method; "
                 f"strengths tuned for a mean PSNR >= {args.psnr_target} dB (LSB has no strength to tune)")
    for c in cost:
        if c["tuning_note"] and c["tuning_note"] != "saved PNGs":
            L.append(f"  - {c['method']}: {c['tuning_note']}")
    L.append(f"- Detection threshold: theoretical FPR <= {args.target_fpr:g} (Eq. 4), T chosen per method from its L")
    L.append(f"- FPR negatives: {neg_source}")
    L.append(f"- Device: {args.device} (embed/detect times are for this machine)\n")

    L.append("## Invisibility, capacity and cost\n")
    L.append("| Method | Strength | PSNR (dB) | SSIM | L (bits) | Blind | T | Embed (ms) | Detect (ms) | Empirical FPR |")
    L.append("|---|---|---|---|---|---|---|---|---|---|")
    for n in names:
        c, f = cost_m[n], fpr_m[n]
        fpr_txt = f"{f['empirical_fpr']:.3f} ({f['false_positives']}/{f['trials']})" if c["blind"] else "n/a (non-blind)"
        L.append(f"| {n} | {c['strength']} | {psnr_m[n]:.2f} | {ssim_m[n]:.4f} | {c['payload_bits_L']} | {'yes' if c['blind'] else 'NO'} | "
                 f"{c['threshold_T']} | {c['embed_ms']} | {c['detect_ms']} | {fpr_txt} |")

    L.append("\n## Bit accuracy (%) per attack\n")
    L.append("| Attack | " + " | ".join(names) + " |")
    L.append("|---|" + "---|" * len(names))
    for a, _, _ in attacks:
        L.append(f"| {a} | " + " | ".join(f"{att_ba(n, a):.1f}" for n in names) + " |")

    L.append("\n## Detection rate (TPR at the threshold T) per attack\n")
    L.append("| Attack | " + " | ".join(names) + " |")
    L.append("|---|" + "---|" * len(names))
    for a, _, _ in attacks:
        L.append(f"| {a} | " + " | ".join(f"{mean(det[(n, a)]):.2f}" for n in names) + " |")

    L.append("\n## Table III: measured vs expected\n")
    L.append("Ratings from mean BA per attack group: Good >= 90%, Medium 75-90%, Weak 60-75%, Fails < 60%. "
             "Invisibility from mean PSNR: Very high >= 45 dB, High 38-45, Medium to high 33-38, Medium < 33. "
             "Crop column = resized crop (90/75/50% area).\n")
    L.append("| Method | Invisibility | JPEG | Resize | Crop | Cost | Cells matching expectation |")
    L.append("|---|---|---|---|---|---|---|")
    for n, meas, expv in t3:
        cells = [f"{mv}" + ("" if mv == ev else f" (exp. {ev})") for mv, ev in zip(meas, expv)]
        L.append(f"| {n} | " + " | ".join(cells) + f" | {sum(a == b for a, b in zip(meas, expv))}/5 |")

    L.append("\n## Hypotheses\n")
    for hid, text, ok, ev in H:
        L.append(f"- **{hid}: {'SUPPORTED' if ok else 'NOT SUPPORTED'}**. {text}. Evidence: {ev}.")

    L.append("\n## Provenance lookup: pHash vs SHA-256\n")
    L.append(f"tau = {tau} (normalised Hamming distance over 64 bits). False-match rate between unrelated "
             f"originals at tau: {false_match:.3f} over {len(ph_unrel)} pairs.\n")
    L.append("| Attack | Mild | Mean pHash distance | pHash recall | SHA-256 recall |")
    L.append("|---|---|---|---|---|")
    for r in ph_rows:
        L.append(f"| {r['attack']} | {'yes' if r['mild'] else ''} | {r['mean_phash_dist']} | "
                 f"{r['phash_recall_at_tau']} | {r['sha256_recall']} |")

    (out_dir / "results_summary.md").write_text("\n".join(L), encoding="utf-8")
    plot(out_dir, names, attacks, att_ba)
    print("\n" + "\n".join(L))
    print(f"\nWrote results to: {out_dir}")


def plot(out_dir, names, attacks, att_ba):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    labels = [a for a, _, _ in attacks]
    data = np.array([[att_ba(n, a) for a in labels] for n in names])
    fig, ax = plt.subplots(figsize=(max(10, 0.42 * len(labels)), 0.6 * len(names) + 2))
    im = ax.imshow(data, cmap="RdYlGn", vmin=40, vmax=100, aspect="auto")
    ax.set_xticks(range(len(labels)), labels, rotation=70, ha="right", fontsize=8)
    ax.set_yticks(range(len(names)), names, fontsize=9)
    for i in range(len(names)):
        for j in range(len(labels)):
            ax.text(j, i, f"{data[i, j]:.0f}", ha="center", va="center", fontsize=6.5)
    fig.colorbar(im, ax=ax, label="Bit accuracy (%)")
    ax.set_title("Bit accuracy after each attack (50% = random guessing)")
    fig.tight_layout()
    fig.savefig(out_dir / "bit_accuracy_heatmap.png", dpi=160)
    plt.close(fig)


def main():
    ap = argparse.ArgumentParser(description="Common attack/metric benchmark over the saved watermarked images.")
    ap.add_argument("--input", default=str(HERE / "input images"))
    ap.add_argument("--output", default=str(HERE / "Benchmark output"))
    ap.add_argument("--negatives", default=None, help="folder of real (e.g. COCO) photos for the empirical FPR")
    ap.add_argument("--target-fpr", type=float, default=1e-6, help="theoretical FPR that sets T (Eq. 4)")
    ap.add_argument("--tau", type=float, default=None, help="pHash threshold; default: chosen from the data")
    ap.add_argument("--fpr-ids", type=int, default=5, help="image IDs each negative is tested against")
    ap.add_argument("--timing-images", type=int, default=5, help="images used for the timing medians")
    ap.add_argument("--limit", type=int, default=0, help="use only the first N images (0 = all)")
    ap.add_argument("--payload", choices=["id30", "record"], default="id30",
                    help="id30: same 30-bit image ID for all methods (paper, L = 30); record: each script's text payload")
    ap.add_argument("--psnr-target", type=float, default=38.0, help="mean PSNR every tunable method is set to")
    ap.add_argument("--use-saved", action="store_true",
                    help="skip re-embedding: attack the PNGs already saved by the method scripts (first run)")
    ap.add_argument("--informed", action="store_true",
                    help="decode DCT and DWT with the original image (non-blind) instead of blindly")
    ap.add_argument("--quick", action="store_true", help="one setting per attack type (smoke test)")
    ap.add_argument("--device", default="cuda" if torch.cuda.is_available() else "cpu")
    run(ap.parse_args())


if __name__ == "__main__":
    main()
