"""
Transform Domain: block-DCT spread-spectrum watermarking (Cox et al.)
=====================================================================

Implements Eq. (2) from the paper:

        v'_i = v_i * (1 + alpha * w_i)

  v_i    : a selected mid-frequency DCT coefficient of the luminance (Y)
  w_i    : a key-dependent pseudo-random +/-1 sequence, modulated by the payload
  alpha  : embedding strength (bigger = more robust, but more visible)
  v'_i   : the watermarked coefficient

Why the DCT, and why mid frequencies
------------------------------------
The luminance channel is cut into 8x8 blocks and each block goes through
the 2-D DCT, the same basis JPEG uses. Inside a block, coefficient (0,0)
is the average brightness and (u,v) further from the corner are finer
detail:
  * low frequencies  carry most of the energy, so changing them is visible;
  * high frequencies are thrown away by JPEG, so a mark there is lost;
  * mid frequencies  balance the two, so the payload goes there.

How the payload becomes w_i (spread spectrum)
---------------------------------------------
Each payload bit b_k is turned into a sign s_k = +1 (bit 1) or -1 (bit 0)
and spread over many coefficients ("chips"). A key-seeded permutation
decides which coefficients belong to which bit, scattered over the whole
image, and a key-seeded +/-1 noise sequence p_i scrambles the sign:

        w_i = p_i * s_{bit(i)}

Without the key, w looks like random noise. With the key, the extractor
correlates the coefficient changes with p_i for each bit and sums over
all of that bit's chips. Noise from attacks averages out while the mark
adds up, which is why spread spectrum survives JPEG and noise.

Extraction (informed / non-blind, as in Cox et al.)
---------------------------------------------------
From Eq. (2):  v'_i - v_i = alpha * v_i * w_i.  Multiplying by sign(v_i)
and p_i gives  alpha * |v_i| * s_k, which always has the sign of s_k. So:

        stat_k = sum over bit k's chips of (v'_i - v_i) * sign(v_i) * p_i
        bit_k  = 1 if stat_k > 0 else 0

This needs the original image (it is in "input images/"). No division
by v_i is needed, so small coefficients don't blow up the estimate.

Blind extraction (extract_dct_blind, used by benchmark.py)
----------------------------------------------------------
Without the original, use the magnitudes: |v'_i| = |v_i| (1 + alpha p_i s_k), so
        stat_k = sum |v'_i| p_i = sum |v_i| p_i + alpha s_k sum |v_i|
The host term is zero-mean noise that grows only as sqrt(N), so with a
short payload (L = 30, ~1500 chips per bit) the sign still gives s_k.

Pipeline
--------
1. Read every image in "input images/".
2. Build the payload: [32-bit length][message bytes][32-bit CRC]
   (same framing and message as the LSB baseline, for a fair comparison).
3. Convert RGB -> luminance Y (BT.601, as in JPEG), split into 8x8 blocks,
   DCT all blocks at once with matrix products.
4. Pick the mid-frequency coefficients, apply Eq. (2).
5. Inverse DCT, put the change back into RGB, save lossless PNG in
   "DCT output/".
6. Reload, extract, report PSNR, bit accuracy and CRC check, write a CSV.

Usage
-----
    python dct_watermark.py
    python dct_watermark.py --alpha 0.2 --key "my-secret"
    python dct_watermark.py --input "input images" --output "DCT output"
"""

import argparse
import csv
import hashlib
import zlib
from pathlib import Path

import numpy as np
from PIL import Image

# File types we accept as input.
IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".bmp", ".tif", ".tiff", ".webp"}

HEADER_BITS = 32  # unsigned 32-bit message length, in bytes
CRC_BITS = 32     # CRC-32 of the message bytes
BLOCK = 8         # JPEG block size

# Mid-frequency band: coefficients (u, v) inside an 8x8 block with
# u + v in this set. u + v is the anti-diagonal of the zig-zag scan, so
# this is a "ring" of medium detail between the DC/low corner (u+v <= 3)
# and the high-frequency corner. u+v = 4 has 5 positions and u+v = 5 has
# 6, giving 11 coefficients per block.
MID_BAND = (4, 5)


# ----------------------------------------------------------------------
# Payload helpers: bytes <-> bits  (same framing as lsb_watermark.py)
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

    In YCbCr -> RGB, Y enters R, G and B with weight 1:
        R = Y + 1.402 (Cr-128), G = Y - ..., B = Y + 1.772 (Cb-128)
    So changing Y by d (with Cb, Cr fixed) is the same as adding d to all
    three channels. This avoids a full colour round trip, which would add
    rounding error to pixels we never meant to touch.
    """
    out = rgb.astype(np.float64) + delta_y[..., None]
    return np.clip(np.rint(out), 0, 255).astype(np.uint8)


# ----------------------------------------------------------------------
# Block DCT, vectorised
# ----------------------------------------------------------------------
def dct_matrix(n: int = BLOCK) -> np.ndarray:
    """
    Orthonormal DCT-II matrix C (n x n). For a block B:
        DCT(B)  = C @ B @ C.T
        IDCT(X) = C.T @ X @ C        (C is orthonormal, so C^-1 = C.T)
    Row u is the u-th cosine basis vector:
        C[u, x] = a(u) * cos((2x + 1) u pi / 2n),  a(0)=sqrt(1/n), a(u>0)=sqrt(2/n)
    """
    x = np.arange(n)
    u = x[:, None]
    c = np.sqrt(2.0 / n) * np.cos((2 * x[None, :] + 1) * u * np.pi / (2 * n))
    c[0, :] = np.sqrt(1.0 / n)
    return c


DCT_C = dct_matrix()


def to_blocks(y: np.ndarray) -> np.ndarray:
    """
    (H, W) -> (H/8, W/8, 8, 8) as a view, no copying.
    Reshape splits each axis into (block index, offset in block), then the
    transpose groups the two block indices first.
    """
    h, w = y.shape
    return y.reshape(h // BLOCK, BLOCK, w // BLOCK, BLOCK).transpose(0, 2, 1, 3)


def from_blocks(blocks: np.ndarray) -> np.ndarray:
    """Inverse of to_blocks: (H/8, W/8, 8, 8) -> (H, W)."""
    hb, wb = blocks.shape[:2]
    return blocks.transpose(0, 2, 1, 3).reshape(hb * BLOCK, wb * BLOCK)


def block_dct(y: np.ndarray) -> np.ndarray:
    """2-D DCT of every 8x8 block at once. NumPy matmul broadcasts C over all blocks."""
    return DCT_C @ to_blocks(y) @ DCT_C.T


def block_idct(coefs: np.ndarray) -> np.ndarray:
    """Inverse 2-D DCT of every block, reassembled into an image."""
    return from_blocks(DCT_C.T @ coefs @ DCT_C)


def mid_band_mask(band=MID_BAND) -> np.ndarray:
    """8x8 boolean mask of the mid-frequency positions (u + v in band)."""
    u, v = np.indices((BLOCK, BLOCK))
    return np.isin(u + v, band)


MID_MASK = mid_band_mask()


# ----------------------------------------------------------------------
# Key-dependent spreading sequence
# ----------------------------------------------------------------------
def key_to_rng(key: str) -> np.random.Generator:
    """SHA-256 of the key seeds the PRNG, so embedder and extractor agree."""
    seed = int.from_bytes(hashlib.sha256(key.encode("utf-8")).digest(), "big")
    return np.random.default_rng(seed)


def spreading_plan(key: str, n_coefs: int, n_bits: int):
    """
    Decide, from the key alone, how bits map onto coefficients.

    Returns
      bit_of : int array (n_coefs,) - which payload bit coefficient i carries
      pn     : +/-1 array (n_coefs,) - the pseudo-random noise p_i

    Every coefficient is used. Bit k gets about n_coefs / n_bits chips,
    spread over the whole image by a random permutation, so a local
    edit (a crop, a sticker) hurts every bit a little instead of
    wiping out some bits entirely.
    """
    if n_bits > n_coefs:
        raise ValueError(f"Payload ({n_bits} bits) exceeds capacity ({n_coefs} coefficients).")
    rng = key_to_rng(key)
    perm = rng.permutation(n_coefs)
    bit_of = np.empty(n_coefs, dtype=np.int64)
    bit_of[perm] = np.arange(n_coefs) % n_bits      # round-robin chips over shuffled positions
    pn = rng.choice(np.array([-1.0, 1.0]), size=n_coefs)
    return bit_of, pn


# ----------------------------------------------------------------------
# Core: Eq. (2) embedding and correlation extraction
# ----------------------------------------------------------------------
def crop_to_blocks(shape):
    """Largest multiple of 8 in each dimension. Leftover edge pixels stay unmarked."""
    return (shape[0] // BLOCK) * BLOCK, (shape[1] // BLOCK) * BLOCK


def embed_dct(rgb: np.ndarray, bits: np.ndarray, key: str, alpha: float) -> np.ndarray:
    """
    Embed `bits` into an RGB uint8 image with v'_i = v_i (1 + alpha w_i).
    Returns the watermarked RGB uint8 image (same shape).
    """
    h, w = crop_to_blocks(rgb.shape)
    y = rgb_to_y(rgb[:h, :w])

    # Step 1: block DCT.
    coefs = block_dct(y)                       # (hb, wb, 8, 8)

    # Step 2: pick mid-frequency coefficients from all blocks.
    # Boolean indexing on the last two axes gives a flat vector v.
    v = coefs[..., MID_MASK].reshape(-1)       # (n_blocks * 11,)

    # Build w_i = p_i * s_bit(i), with s = +1 for bit 1 and -1 for bit 0.
    bit_of, pn = spreading_plan(key, v.size, bits.size)
    s = 2.0 * bits.astype(np.float64) - 1.0
    wseq = pn * s[bit_of]

    # Eq. (2): multiplicative embedding. Big coefficients (texture, edges)
    # get a bigger change, flat areas a smaller one. This is the built-in
    # perceptual masking of Cox's scheme.
    v_marked = v * (1.0 + alpha * wseq)

    # Step 3: write back and inverse DCT. Only the change in Y is needed,
    # and by linearity IDCT(coefs') - Y = IDCT(coefs' - coefs).
    delta = np.zeros_like(coefs)
    delta[..., MID_MASK] = (v_marked - v).reshape(coefs.shape[:2] + (-1,))
    delta_y = block_idct(delta)

    out = rgb.copy()
    out[:h, :w] = add_luma_delta(rgb[:h, :w], delta_y)
    return out


def extract_dct(marked: np.ndarray, original: np.ndarray, key: str, n_bits: int):
    """
    Recover the payload bits by correlation (needs the original image).

    marked   : RGB uint8 image to test (possibly attacked; same size as original)
    original : the unmarked RGB uint8 image
    n_bits   : payload length in bits

    Returns (bits, stat): the decoded 0/1 bits and the per-bit correlation
    values (sign = bit, magnitude = confidence).
    """
    h, w = crop_to_blocks(original.shape)
    v = block_dct(rgb_to_y(original[:h, :w]))[..., MID_MASK].reshape(-1)
    v2 = block_dct(rgb_to_y(marked[:h, :w]))[..., MID_MASK].reshape(-1)

    bit_of, pn = spreading_plan(key, v.size, n_bits)

    # (v' - v) * sign(v) * p_i = alpha |v_i| s_k + noise.
    chip = (v2 - v) * np.sign(v) * pn
    # Sum every chip into its bit's bucket in one pass.
    stat = np.bincount(bit_of, weights=chip, minlength=n_bits)
    return (stat > 0).astype(np.uint8), stat


def extract_dct_blind(marked: np.ndarray, key: str, n_bits: int):
    """
    Blind extraction: only the suspect image and the key, NO original.

    Eq. (2) scales the magnitude:  |v'_i| = |v_i| (1 + alpha * p_i * s_k).
    Correlating the magnitudes with p_i over bit k's chips gives

        stat_k = sum |v'_i| p_i = sum |v_i| p_i  +  alpha * s_k * sum |v_i|
                                  (host noise,      (watermark, grows with
                                   zero mean,        the number of chips N)
                                   grows ~ sqrt(N))

    so sign(stat_k) = s_k once each bit has enough chips. With L = 30 bits
    on a 512x512 image every bit gets ~1500 chips; with long text payloads
    (~300 bits, ~150 chips per bit) the host noise wins at small alpha.

    Returns (bits, stat).
    """
    h, w = crop_to_blocks(marked.shape)
    v2 = block_dct(rgb_to_y(marked[:h, :w]))[..., MID_MASK].reshape(-1)
    bit_of, pn = spreading_plan(key, v2.size, n_bits)
    stat = np.bincount(bit_of, weights=np.abs(v2) * pn, minlength=n_bits)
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
def process_folder(input_dir: Path, output_dir: Path, key: str, message_template: str, alpha: float):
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

        marked = embed_dct(original, bits, key, alpha)

        # Lossless PNG, so the stored file is exactly what we embedded.
        # (The attack suite applies JPEG etc. later.)
        out_path = output_dir / f"{path.stem}_dct.png"
        Image.fromarray(marked).save(out_path, format="PNG")

        # Reload from disk and decode, to prove the saved file carries the mark.
        reloaded = np.asarray(Image.open(out_path).convert("RGB"), dtype=np.uint8)
        got, _ = extract_dct(reloaded, original, key, bits.size)
        recovered, ok = parse_payload_bits(got)
        bit_acc = 100.0 * np.mean(got == bits)

        h, w = crop_to_blocks(original.shape)
        n_coefs = (h // BLOCK) * (w // BLOCK) * int(MID_MASK.sum())
        diff = np.abs(original.astype(np.int16) - marked.astype(np.int16))
        row = {
            "image": path.name,
            "output": out_path.name,
            "size": f"{original.shape[1]}x{original.shape[0]}",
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

    report = output_dir / "dct_report.csv"
    with report.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)
    print(f"\nProcessed {len(rows)} image(s). Report: {report}")


def main():
    here = Path(__file__).resolve().parent
    ap = argparse.ArgumentParser(description="Block-DCT spread-spectrum watermarking (Eq. 2, Cox et al.).")
    ap.add_argument("--input", default=str(here / "input images"), help="folder with source images")
    ap.add_argument("--output", default=str(here / "DCT output"), help="folder for watermarked PNGs")
    ap.add_argument("--key", default="RBP-secret-key", help="secret key for the spreading sequence")
    ap.add_argument("--alpha", type=float, default=0.1, help="embedding strength alpha in Eq. (2)")
    ap.add_argument("--message", default="AI-GENERATED|SD3.5|{name}",
                    help="payload text; {name} is replaced with the image file name")
    args = ap.parse_args()
    process_folder(Path(args.input), Path(args.output), args.key, args.message, args.alpha)


if __name__ == "__main__":
    main()
