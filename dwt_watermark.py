"""
Transform Domain: two-level DWT additive spread-spectrum watermarking
=====================================================================

Implements the additive rule (Fig. 3):

        c'_i = c_i + alpha * w_i

  c_i    : a selected detail coefficient of the luminance (Y) at level 2
           (from the LH2, HL2 and HH2 bands)
  w_i    : a key-dependent pseudo-random +/-1 sequence, modulated by the payload
  alpha  : embedding strength (bigger = more robust, but more visible)
  c'_i   : the watermarked coefficient

Why the DWT, and why the level-2 detail bands
---------------------------------------------
One level of the 2-D DWT filters the rows and the columns with a low-pass
(L) and a high-pass (H) filter and keeps every second sample, giving four
half-size bands:

    LL : low-pass in both directions -> a smaller, blurred copy (approximation)
    LH : horizontal edges      HL : vertical edges      HH : diagonal detail

The second level decomposes LL1 only, so the image becomes

    +-----+-----+-----------+
    | LL2 | HL2 |           |
    +-----+-----+    HL1    |
    | LH2 | HH2 |           |
    +-----+-----+-----------+
    |           |           |
    |    LH1    |    HH1    |
    |           |           |
    +-----------+-----------+

We embed in LH2, HL2 and HH2:
  * LL2 holds most of the energy, so changing it is visible;
  * level-1 detail bands (LH1, HL1, HH1) are the finest detail, the first
    thing lost to resizing, blurring, JPEG and additive noise;
  * level-2 detail bands are coarser detail, which survives resizing and
    noise much better, while still being less visible than LL2.

How the payload becomes w_i (spread spectrum)
---------------------------------------------
Each payload bit b_k is turned into a sign s_k = +1 (bit 1) or -1 (bit 0)
and spread over many coefficients ("chips"). A key-seeded permutation
decides which coefficients belong to which bit, scattered over all three
bands and the whole image, and a key-seeded +/-1 noise sequence p_i
scrambles the sign:

        w_i = p_i * s_{bit(i)}

Without the key, w looks like random noise. With the key, the extractor
correlates the coefficient changes with p_i for each bit and sums over all
of that bit's chips. Attack noise averages out while the mark adds up.

Extraction (informed / non-blind, same as the DCT method)
---------------------------------------------------------
From the rule:  c'_i - c_i = alpha * w_i = alpha * p_i * s_k.
Multiplying by p_i (p_i^2 = 1) gives alpha * s_k, so:

        stat_k = sum over bit k's chips of (c'_i - c_i) * p_i
        bit_k  = 1 if stat_k > 0 else 0

This needs the original image (it is in "input images/").

Blind extraction (extract_dwt_blind, used by benchmark.py)
----------------------------------------------------------
Without the original, correlate c'_i itself with p_i:
        stat_k = sum c_i p_i + alpha * s_k * N_k
The host term is zero-mean noise that grows only as sqrt(N_k), so with a
short payload (L = 30, ~1600 chips per bit) the sign still gives s_k.

Efficiency notes
----------------
* The DWT is linear, so IDWT(c') - Y = IDWT(c' - c). We only inverse-
  transform the change (with LL2 and level-1 bands set to zero), never a
  full colour round trip, so untouched pixels get no rounding error.
* Coefficients of the three bands are handled as one flat vector, and the
  per-bit correlation is a single np.bincount, so there are no Python loops
  over pixels or coefficients.
* The spreading plan depends only on the key and the image size, so it is
  cached and reused for every image of the same size.

Pipeline
--------
1. Read every image in "input images/".
2. Build the payload: [32-bit length][message bytes][32-bit CRC]
   (same framing, key and message as the LSB and DCT scripts, for a fair
   comparison).
3. Convert RGB -> luminance Y (BT.601, as in JPEG); 2-level DWT of Y.
4. Take LH2, HL2, HH2 and apply c'_i = c_i + alpha * w_i.
5. Inverse DWT of the change, add it to RGB, save lossless PNG in the
   output folder.
6. Reload, extract, report PSNR, bit accuracy and CRC check, write a CSV.

Usage
-----
    pip install PyWavelets numpy pillow
    python dwt_watermark.py
    python dwt_watermark.py --alpha 3 --key "my-secret" --wavelet db2
    python dwt_watermark.py --input "input images" --output "DWT output"
"""

import argparse
import csv
import hashlib
import zlib
from functools import lru_cache
from pathlib import Path

import numpy as np
import pywt
from PIL import Image

# File types we accept as input.
IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".bmp", ".tif", ".tiff", ".webp"}

LEVELS = 2   # two-level decomposition; we embed in level 2 only
# 'periodization' makes each level exactly half the size (no border
# padding), keeps the transform orthonormal and makes the band sizes
# predictable. It needs the image sides to be multiples of 2**LEVELS.
DWT_MODE = "periodization"


# ----------------------------------------------------------------------
# Payload helpers: bytes <-> bits  (same framing as lsb/dct scripts)
# ----------------------------------------------------------------------
def build_payload_bits(message: str) -> np.ndarray:
    """
    Turn a text message into the payload bits.
    Layout: [len (32 bits)] [message bytes (8*len bits)] [CRC-32 (32 bits)]
    """
    msg = message.encode("utf-8")
    header = len(msg).to_bytes(4, "big")
    crc = zlib.crc32(msg).to_bytes(4, "big")
    framed = np.frombuffer(header + msg + crc, dtype=np.uint8)
    return np.unpackbits(framed)  # uint8 array of 0/1


def parse_payload_bits(bits: np.ndarray):
    """
    Read the header, cut out the message, check the CRC.
    Returns (message or None, crc_ok).
    """
    data = np.packbits(bits.astype(np.uint8)).tobytes()
    msg_len = int.from_bytes(data[:4], "big")
    if msg_len == 0 or 8 + msg_len > len(data):
        return None, False  # header damaged
    msg = data[4:4 + msg_len]
    crc_ok = zlib.crc32(msg) == int.from_bytes(data[4 + msg_len:8 + msg_len], "big")
    return (msg.decode("utf-8", errors="replace") if crc_ok else None), crc_ok


# ----------------------------------------------------------------------
# Colour: only luminance is marked
# ----------------------------------------------------------------------
def rgb_to_y(rgb: np.ndarray) -> np.ndarray:
    """
    Luminance Y from RGB with the BT.601 weights JPEG uses (float64, 0..255).
    The eye is most sensitive to Y and JPEG keeps Y at full resolution
    (it subsamples the colour channels), so Y is the safest place for the mark.
    """
    rgb = rgb.astype(np.float64)
    return 0.299 * rgb[..., 0] + 0.587 * rgb[..., 1] + 0.114 * rgb[..., 2]


def add_luma_delta(rgb: np.ndarray, delta_y: np.ndarray) -> np.ndarray:
    """
    Put a luminance change back into RGB.

    In YCbCr -> RGB, Y enters R, G and B with weight 1, so changing Y by d
    (with Cb, Cr fixed) is the same as adding d to all three channels.
    """
    out = rgb.astype(np.float64) + delta_y[..., None]
    return np.clip(np.rint(out), 0, 255).astype(np.uint8)


# ----------------------------------------------------------------------
# Two-level DWT and the level-2 detail bands
# ----------------------------------------------------------------------
def crop_to_levels(shape):
    """
    Largest multiple of 2**LEVELS (= 4) in each dimension, so every level
    halves cleanly. Leftover edge pixels (0-3 rows/cols) stay unmarked.
    512x512 Stable Diffusion images need no cropping.
    """
    m = 2 ** LEVELS
    return (shape[0] // m) * m, (shape[1] // m) * m


def dwt2_level2(y: np.ndarray, wavelet: str):
    """
    Two-level 2-D DWT of Y.

    pywt.wavedec2 returns [LL2, (LH2, HL2, HH2), (LH1, HL1, HH1)]:
    the first level splits Y, the second splits LL1 only, which is exactly
    the decomposition described above.

    Returns (coeffs, detail2) where detail2 is a flat vector of all LH2,
    HL2 and HH2 coefficients concatenated (the c_i of the rule).
    """
    coeffs = pywt.wavedec2(y, wavelet=wavelet, mode=DWT_MODE, level=LEVELS)
    lh2, hl2, hh2 = coeffs[1]
    detail2 = np.concatenate([lh2.ravel(), hl2.ravel(), hh2.ravel()])
    return coeffs, detail2


def idwt2_of_level2_change(delta: np.ndarray, coeffs, wavelet: str) -> np.ndarray:
    """
    Inverse DWT of a change applied to the level-2 detail bands only.

    Because the DWT is linear, IDWT(c') - Y = IDWT(c' - c). So we build a
    coefficient set that is zero everywhere except in LH2, HL2, HH2 (where
    it holds the change) and inverse-transform that. The result is the
    change in Y, delta_y, with no rounding error elsewhere.
    """
    ll2 = coeffs[0]
    band_shape = coeffs[1][0].shape
    n = band_shape[0] * band_shape[1]
    d_lh2, d_hl2, d_hh2 = (delta[i * n:(i + 1) * n].reshape(band_shape) for i in range(3))
    zeros1 = tuple(np.zeros_like(b) for b in coeffs[2])
    return pywt.waverec2([np.zeros_like(ll2), (d_lh2, d_hl2, d_hh2), zeros1],
                         wavelet=wavelet, mode=DWT_MODE)


# ----------------------------------------------------------------------
# Key-dependent spreading sequence
# ----------------------------------------------------------------------
def key_to_rng(key: str) -> np.random.Generator:
    """SHA-256 of the key seeds the PRNG, so embedder and extractor agree."""
    seed = int.from_bytes(hashlib.sha256(key.encode("utf-8")).digest(), "big")
    return np.random.default_rng(seed)


@lru_cache(maxsize=16)
def spreading_plan(key: str, n_coefs: int, n_bits: int):
    """
    Decide, from the key alone, how bits map onto coefficients.

    Returns
      bit_of : int array (n_coefs,) - which payload bit coefficient i carries
      pn     : +/-1 array (n_coefs,) - the pseudo-random noise p_i

    Every level-2 detail coefficient is used. Bit k gets about
    n_coefs / n_bits chips, scattered by a random permutation over the
    three bands and the whole image, so a local edit (a crop, a sticker)
    hurts every bit a little instead of wiping out some bits entirely.

    Cached: all 20 images are 512x512, so the plan is built once per
    payload length and reused.
    """
    if n_bits > n_coefs:
        raise ValueError(f"Payload ({n_bits} bits) exceeds capacity ({n_coefs} coefficients).")
    rng = key_to_rng(key)
    perm = rng.permutation(n_coefs)
    bit_of = np.empty(n_coefs, dtype=np.int64)
    bit_of[perm] = np.arange(n_coefs) % n_bits      # round-robin chips over shuffled positions
    pn = rng.choice(np.array([-1.0, 1.0]), size=n_coefs)
    bit_of.setflags(write=False)                    # cached arrays are shared: make them read-only
    pn.setflags(write=False)
    return bit_of, pn


# ----------------------------------------------------------------------
# Core: additive embedding and correlation extraction
# ----------------------------------------------------------------------
def embed_dwt(rgb: np.ndarray, bits: np.ndarray, key: str, alpha: float,
              wavelet: str = "haar") -> np.ndarray:
    """
    Embed `bits` into an RGB uint8 image with c'_i = c_i + alpha * w_i
    on the LH2, HL2, HH2 coefficients of Y.
    Returns the watermarked RGB uint8 image (same shape).
    """
    h, w = crop_to_levels(rgb.shape)
    y = rgb_to_y(rgb[:h, :w])

    # Step 1: two-level DWT; c = all level-2 detail coefficients.
    coeffs, c = dwt2_level2(y, wavelet)

    # Step 2: build w_i = p_i * s_bit(i), with s = +1 for bit 1, -1 for bit 0.
    bit_of, pn = spreading_plan(key, c.size, bits.size)
    s = 2.0 * bits.astype(np.float64) - 1.0
    wseq = pn * s[bit_of]

    # Step 3: additive rule. c' - c = alpha * w, so the change is all we need.
    # Unlike the multiplicative DCT rule, every coefficient moves by the
    # same amount alpha, in flat and textured areas alike.
    delta = alpha * wseq

    # Step 4: inverse DWT of the change only, then add it to RGB.
    delta_y = idwt2_of_level2_change(delta, coeffs, wavelet)

    out = rgb.copy()
    out[:h, :w] = add_luma_delta(rgb[:h, :w], delta_y)
    return out


def extract_dwt(marked: np.ndarray, original: np.ndarray, key: str, n_bits: int,
                wavelet: str = "haar"):
    """
    Recover the payload bits by correlation (needs the original image).

    marked   : RGB uint8 image to test (possibly attacked; same size as original)
    original : the unmarked RGB uint8 image
    n_bits   : payload length in bits

    Returns (bits, stat): the decoded 0/1 bits and the per-bit correlation
    values (sign = bit, magnitude = confidence).
    """
    h, w = crop_to_levels(original.shape)
    _, c = dwt2_level2(rgb_to_y(original[:h, :w]), wavelet)
    _, c2 = dwt2_level2(rgb_to_y(marked[:h, :w]), wavelet)

    bit_of, pn = spreading_plan(key, c.size, n_bits)

    # (c' - c) * p_i = alpha * s_k + noise.
    chip = (c2 - c) * pn
    # Sum every chip into its bit's bucket in one pass.
    stat = np.bincount(bit_of, weights=chip, minlength=n_bits)
    return (stat > 0).astype(np.uint8), stat


def extract_dwt_blind(marked: np.ndarray, key: str, n_bits: int, wavelet: str = "haar"):
    """
    Blind extraction: only the suspect image and the key, NO original.

    Correlate the level-2 detail coefficients directly with p_i:

        stat_k = sum c'_i p_i = sum c_i p_i  +  alpha * s_k * N_k
                                (host noise,     (watermark, grows with
                                 zero mean,       the chip count N_k)
                                 ~ sqrt(N_k) * std(c))

    so sign(stat_k) = s_k once each bit has enough chips. With L = 30 bits
    on a 512x512 image every bit gets ~1600 chips; with long text payloads
    the host image term dominates at small alpha.

    Returns (bits, stat).
    """
    h, w = crop_to_levels(marked.shape)
    _, c2 = dwt2_level2(rgb_to_y(marked[:h, :w]), wavelet)
    bit_of, pn = spreading_plan(key, c2.size, n_bits)
    stat = np.bincount(bit_of, weights=c2 * pn, minlength=n_bits)
    return (stat > 0).astype(np.uint8), stat


# ----------------------------------------------------------------------
# Quality metric
# ----------------------------------------------------------------------
def psnr(original: np.ndarray, marked: np.ndarray) -> float:
    """Peak Signal-to-Noise Ratio in dB. Higher means more invisible."""
    mse = np.mean((original.astype(np.float64) - marked.astype(np.float64)) ** 2)
    return float("inf") if mse == 0 else 10.0 * np.log10(255.0 ** 2 / mse)


# ----------------------------------------------------------------------
# Batch driver
# ----------------------------------------------------------------------
def process_folder(input_dir: Path, output_dir: Path, key: str, message_template: str,
                   alpha: float, wavelet: str):
    output_dir.mkdir(parents=True, exist_ok=True)
    files = sorted(p for p in input_dir.iterdir() if p.suffix.lower() in IMAGE_EXTS)
    if not files:
        print(f"No images found in '{input_dir}'.")
        return

    rows = []
    for path in files:
        original = np.asarray(Image.open(path).convert("RGB"), dtype=np.uint8)

        message = message_template.format(name=path.stem)
        bits = build_payload_bits(message)

        marked = embed_dwt(original, bits, key, alpha, wavelet)

        # Lossless PNG, so the stored file is exactly what we embedded.
        # (The attack suite applies JPEG etc. later.)
        out_path = output_dir / f"{path.stem}_dwt.png"
        Image.fromarray(marked).save(out_path, format="PNG")

        # Reload from disk and decode, to prove the saved file carries the mark.
        reloaded = np.asarray(Image.open(out_path).convert("RGB"), dtype=np.uint8)
        got, _ = extract_dwt(reloaded, original, key, bits.size, wavelet)
        recovered, ok = parse_payload_bits(got)
        bit_acc = 100.0 * np.mean(got == bits)

        h, w = crop_to_levels(original.shape)
        n_coefs = 3 * (h // 2 ** LEVELS) * (w // 2 ** LEVELS)  # LH2 + HL2 + HH2
        diff = np.abs(original.astype(np.int16) - marked.astype(np.int16))
        row = {
            "image": path.name,
            "output": out_path.name,
            "size": f"{original.shape[1]}x{original.shape[0]}",
            "wavelet": wavelet,
            "alpha": alpha,
            "payload_bits": bits.size,
            "coefficients_used": n_coefs,
            "chips_per_bit": n_coefs // bits.size,
            "max_abs_change": int(diff.max()),
            "psnr_db": round(psnr(original, marked), 2),
            "bit_accuracy_pct": round(bit_acc, 2),
            "extracted_ok": ok,
            "extracted_message": recovered,
        }
        rows.append(row)
        print(f"[{'OK ' if ok else 'ERR'}] {path.name} -> {out_path.name} | "
              f"PSNR {row['psnr_db']} dB | bit acc {row['bit_accuracy_pct']}% | "
              f"max change {row['max_abs_change']} | {row['chips_per_bit']} chips/bit")

    report = output_dir / "dwt_report.csv"
    with report.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)
    print(f"\nProcessed {len(rows)} image(s). Report: {report}")


def main():
    here = Path(__file__).resolve().parent
    ap = argparse.ArgumentParser(description="Two-level DWT additive watermarking (c' = c + alpha*w).")
    ap.add_argument("--input", default=str(here / "input images"), help="folder with source images")
    ap.add_argument("--output", default=str(here / "DWT output"), help="folder for watermarked PNGs")
    ap.add_argument("--key", default="RBP-secret-key", help="secret key for the spreading sequence")
    ap.add_argument("--alpha", type=float, default=2.0,
                    help="embedding strength alpha (in luminance units, 0..255 scale)")
    ap.add_argument("--wavelet", default="haar", help="PyWavelets wavelet name, e.g. haar, db2, bior4.4")
    ap.add_argument("--message", default="AI-GENERATED|SD3.5|{name}",
                    help="payload text; {name} is replaced with the image file name")
    args = ap.parse_args()
    process_folder(Path(args.input), Path(args.output), args.key, args.message,
                   args.alpha, args.wavelet)


if __name__ == "__main__":
    main()
