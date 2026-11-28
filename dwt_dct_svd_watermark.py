"""
Transform Domain: hybrid DWT-DCT-SVD watermarking with quantization (QIM)
==========================================================================

Implements Eq. (3) from the paper:

        sigma' = Delta * floor(sigma / Delta) + (2 m_i + 1) * Delta / 4

  sigma  : largest singular value of one block
  m_i    : the payload bit (0 or 1) written into that block
  Delta  : quantization step (bigger = more robust, but more visible)
  sigma' : the watermarked singular value

Decoder (blind, needs only the key and Delta, NOT the original image):

        m_hat_i = 1  if (sigma mod Delta) >= Delta / 2  else 0

Why quantization makes extraction blind
---------------------------------------
Each cell [k*Delta, (k+1)*Delta) of the sigma axis has two "reconstruction
points":
        bit 0 -> k*Delta +   Delta/4    (first half of the cell)
        bit 1 -> k*Delta + 3*Delta/4    (second half of the cell)
After embedding, sigma sits exactly in the middle of the half that encodes
its bit. An attack can move sigma by up to +/- Delta/4 before it crosses
into the other half, so the decoder only has to ask "which half am I in?".
No original image is needed. A larger Delta widens this safety margin
(more robust) but moves sigma further (more visible).

The chain (Fig. 4)
------------------
    RGB -> Y (luminance)
        -> 1-level Haar DWT           : pick one sub-band (LL by default)
        -> block DCT (4x4 by default) : on that sub-band
        -> SVD of every block         : A = U S V^T
        -> QIM on the largest sigma   : Eq. (3)
        -> inverse SVD, inverse DCT, inverse DWT -> new Y -> RGB

Why each stage
--------------
  * DWT : splits the image into an approximation band LL (coarse content,
          survives JPEG, resizing and blur) and detail bands LH/HL/HH.
          LL is the most robust choice for an SVD-based mark.
  * DCT : the JPEG basis; working per block keeps the change local.
  * SVD : the largest singular value is the "energy" of a block and
          changes very little under noise, brightness or small edits.

Note for the write-up: the 2-D DCT is orthonormal (D = C A C^T), so the
DCT block has exactly the same singular values as the DWT block. The DCT
stage therefore does not change which sigma is read; it fixes the basis in
which the singular vectors are expressed. We keep it to follow the hybrid
scheme in the paper.

Making extraction blind for the whole payload
---------------------------------------------
The decoder must know how many bits to read without the original image,
so the payload is a fixed-size slot:
        [32-bit length][message padded to SLOT_BYTES][32-bit CRC]
Each bit is repeated in several blocks chosen by a key-seeded permutation
(spread over the whole image). The decoder reads every block and takes a
majority vote per bit, which corrects isolated block errors.

Efficiency
----------
Everything is vectorised with NumPy: the DWT is array slicing, the DCT of
all blocks is one batched matrix product, and np.linalg.svd decomposes all
blocks in a single call. Only the change to the largest singular value is
pushed back (delta_A = (sigma' - sigma) u1 v1^T), and because DCT and DWT
are linear the luminance change is computed directly and added to RGB.

Usage
-----
    python dwt_dct_svd_watermark.py
    python dwt_dct_svd_watermark.py --delta 40 --band LL --block 4
    python dwt_dct_svd_watermark.py --input "input images" --output "Hybrid DWT-DCT-SVD output"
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

SLOT_BYTES = 48   # fixed message slot (bytes); blind decoder knows the length
BANDS = ("LL", "LH", "HL", "HH")


# ----------------------------------------------------------------------
# Payload helpers: fixed-size slot so the decoder is fully blind
# ----------------------------------------------------------------------
def build_payload_bits(message: str, slot_bytes: int = SLOT_BYTES) -> np.ndarray:
    """
    Layout: [len (32 bits)] [message, zero-padded to slot_bytes] [CRC-32 (32 bits)]
    Total = 8 * (slot_bytes + 8) bits, the same for every image.
    """
    msg = message.encode("utf-8")
    if len(msg) > slot_bytes:
        raise ValueError(f"Message is {len(msg)} bytes, slot holds {slot_bytes}. Use --slot-bytes.")
    header = len(msg).to_bytes(4, "big")
    body = msg.ljust(slot_bytes, b"\x00")
    crc = zlib.crc32(msg).to_bytes(4, "big")
    return np.unpackbits(np.frombuffer(header + body + crc, dtype=np.uint8))


def parse_payload_bits(bits: np.ndarray, slot_bytes: int = SLOT_BYTES):
    """Read length, cut out the message, check the CRC. Returns (message or None, crc_ok)."""
    data = np.packbits(bits.astype(np.uint8)).tobytes()
    msg_len = int.from_bytes(data[:4], "big")
    if msg_len == 0 or msg_len > slot_bytes:
        return None, False  # header damaged
    msg = data[4:4 + msg_len]
    crc_ok = zlib.crc32(msg) == int.from_bytes(data[4 + slot_bytes:8 + slot_bytes], "big")
    return (msg.decode("utf-8", errors="replace") if crc_ok else None), crc_ok


def payload_bit_count(slot_bytes: int = SLOT_BYTES) -> int:
    return 8 * (slot_bytes + 8)


# ----------------------------------------------------------------------
# Colour: only luminance is marked (same as dct_watermark.py)
# ----------------------------------------------------------------------
def rgb_to_y(rgb: np.ndarray) -> np.ndarray:
    """Luminance Y with BT.601 weights (float64, 0..255)."""
    rgb = rgb.astype(np.float64)
    return 0.299 * rgb[..., 0] + 0.587 * rgb[..., 1] + 0.114 * rgb[..., 2]


def add_luma_delta(rgb: np.ndarray, delta_y: np.ndarray) -> np.ndarray:
    """
    Changing Y by d with Cb, Cr fixed equals adding d to R, G and B
    (Y enters each with weight 1 in YCbCr -> RGB). Avoids a full colour round trip.
    """
    out = rgb.astype(np.float64) + delta_y[..., None]
    return np.clip(np.rint(out), 0, 255).astype(np.uint8)


# ----------------------------------------------------------------------
# Stage 1: one-level orthonormal Haar DWT (pure NumPy, no PyWavelets)
# ----------------------------------------------------------------------
def haar_dwt2(x: np.ndarray) -> dict:
    """
    Split x (even H, W) into four half-size sub-bands.
    For each 2x2 pixel group [[a, b], [c, d]]:
        LL = (a + b + c + d) / 2   approximation (coarse image)
        LH = (a + b - c - d) / 2   horizontal edges (vertical high-pass)
        HL = (a - b + c - d) / 2   vertical edges   (horizontal high-pass)
        HH = (a - b - c + d) / 2   diagonal detail
    The factor 1/2 makes the transform orthonormal (energy preserving),
    so a change of size e in a sub-band is a change of size e in pixels.
    """
    a, b = x[0::2, 0::2], x[0::2, 1::2]
    c, d = x[1::2, 0::2], x[1::2, 1::2]
    return {
        "LL": (a + b + c + d) / 2,
        "LH": (a + b - c - d) / 2,
        "HL": (a - b + c - d) / 2,
        "HH": (a - b - c + d) / 2,
    }


def haar_idwt2(bands: dict) -> np.ndarray:
    """Exact inverse of haar_dwt2 (the 4x4 Haar matrix is its own inverse)."""
    ll, lh, hl, hh = bands["LL"], bands["LH"], bands["HL"], bands["HH"]
    h, w = ll.shape
    x = np.empty((2 * h, 2 * w), dtype=np.float64)
    x[0::2, 0::2] = (ll + lh + hl + hh) / 2
    x[0::2, 1::2] = (ll + lh - hl - hh) / 2
    x[1::2, 0::2] = (ll - lh + hl - hh) / 2
    x[1::2, 1::2] = (ll - lh - hl + hh) / 2
    return x


# ----------------------------------------------------------------------
# Stage 2: block DCT, vectorised over all blocks
# ----------------------------------------------------------------------
def dct_matrix(n: int) -> np.ndarray:
    """Orthonormal DCT-II matrix C: DCT(B) = C B C^T, IDCT(X) = C^T X C."""
    x = np.arange(n)
    c = np.sqrt(2.0 / n) * np.cos((2 * x[None, :] + 1) * x[:, None] * np.pi / (2 * n))
    c[0, :] = np.sqrt(1.0 / n)
    return c


def to_blocks(x: np.ndarray, n: int) -> np.ndarray:
    """(H, W) -> (H/n, W/n, n, n) view, no copy."""
    h, w = x.shape
    return x.reshape(h // n, n, w // n, n).transpose(0, 2, 1, 3)


def from_blocks(blocks: np.ndarray) -> np.ndarray:
    """(H/n, W/n, n, n) -> (H, W)."""
    hb, wb, n, _ = blocks.shape
    return blocks.transpose(0, 2, 1, 3).reshape(hb * n, wb * n)


# ----------------------------------------------------------------------
# Stage 3: QIM on singular values, Eq. (3) and its decoder
# (generic: works on any array, so the same rule can mark raw DCT or DWT
#  coefficients too, letting all three methods share the one parameter Delta)
# ----------------------------------------------------------------------
def qim_embed(values: np.ndarray, bits: np.ndarray, delta: float) -> np.ndarray:
    """Eq. (3): sigma' = Delta*floor(sigma/Delta) + (2m+1)*Delta/4."""
    return delta * np.floor(values / delta) + (2.0 * bits + 1.0) * delta / 4.0


def qim_extract(values: np.ndarray, delta: float) -> np.ndarray:
    """m_hat = 1 when (sigma mod Delta) >= Delta/2, else 0."""
    return (np.mod(values, delta) >= delta / 2.0).astype(np.uint8)


# ----------------------------------------------------------------------
# Key-dependent block -> bit assignment (shared by embedder and decoder)
# ----------------------------------------------------------------------
def block_plan(key: str, n_blocks: int, n_bits: int) -> np.ndarray:
    """
    bit_of[j] = which payload bit block j carries.
    A key-seeded permutation scatters each bit's copies over the whole
    image, so a crop or local edit damages every bit a little instead of
    destroying a few bits completely. Bits are dealt round-robin, so each
    bit gets floor or ceil of n_blocks / n_bits copies.
    """
    if n_bits > n_blocks:
        raise ValueError(f"Payload ({n_bits} bits) exceeds capacity ({n_blocks} blocks). "
                         "Use a smaller --block or --slot-bytes.")
    seed = int.from_bytes(hashlib.sha256(key.encode("utf-8")).digest(), "big")
    perm = np.random.default_rng(seed).permutation(n_blocks)
    bit_of = np.empty(n_blocks, dtype=np.int64)
    bit_of[perm] = np.arange(n_blocks) % n_bits
    return bit_of


# ----------------------------------------------------------------------
# Shared front end: Y -> DWT band -> DCT blocks -> SVD
# ----------------------------------------------------------------------
def usable_size(shape, block: int):
    """Largest H, W divisible by 2*block (DWT halves, then blocks). Edges stay unmarked."""
    m = 2 * block
    return (shape[0] // m) * m, (shape[1] // m) * m


def analyse(rgb: np.ndarray, band: str, block: int):
    """
    Run the forward chain. Returns everything the embedder needs:
      bands : all four DWT sub-bands of Y
      C     : DCT matrix
      U, S, Vt : batched SVD of every DCT block, shapes (N,n,n), (N,n), (N,n,n)
      grid  : (hb, wb) block grid shape
    """
    h, w = usable_size(rgb.shape, block)
    y = rgb_to_y(rgb[:h, :w])
    bands = haar_dwt2(y)                                   # Stage 1
    C = dct_matrix(block)
    blocks = C @ to_blocks(bands[band], block) @ C.T       # Stage 2, all blocks at once
    grid = blocks.shape[:2]
    # Stage 3: one batched LAPACK call. Singular values come sorted
    # descending, so S[:, 0] is the largest sigma of each block.
    U, S, Vt = np.linalg.svd(blocks.reshape(-1, block, block))
    return bands, C, U, S, Vt, grid


# ----------------------------------------------------------------------
# Embedding and blind extraction
# ----------------------------------------------------------------------
def embed_hybrid(rgb: np.ndarray, bits: np.ndarray, key: str, delta: float,
                 band: str = "LL", block: int = 4) -> np.ndarray:
    """Embed `bits` into an RGB uint8 image. Returns the watermarked RGB uint8 image."""
    h, w = usable_size(rgb.shape, block)
    bands, C, U, S, Vt, grid = analyse(rgb, band, block)

    # Which bit each block carries, then Eq. (3) on the largest sigma.
    bit_of = block_plan(key, S.shape[0], bits.size)
    sigma = S[:, 0]
    sigma_new = qim_embed(sigma, bits[bit_of].astype(np.float64), delta)

    # Inverse SVD, but only the part that changed:
    #   A' - A = (sigma' - sigma) * u1 v1^T     (rank-1 update per block)
    d_sigma = sigma_new - sigma
    d_dct = d_sigma[:, None, None] * U[:, :, :1] @ Vt[:, :1, :]
    d_dct = d_dct.reshape(grid + (block, block))

    # Inverse DCT of the change, back to the sub-band.
    d_band = from_blocks(C.T @ d_dct @ C)

    # Inverse DWT of the change (other sub-bands unchanged = zero change).
    zero = np.zeros_like(d_band)
    d_y = haar_idwt2({b: (d_band if b == band else zero) for b in BANDS})

    out = rgb.copy()
    out[:h, :w] = add_luma_delta(rgb[:h, :w], d_y)
    return out


def extract_hybrid(marked: np.ndarray, key: str, delta: float, n_bits: int,
                   band: str = "LL", block: int = 4):
    """
    Blind extraction: only the suspect image, the key and Delta are needed.
    Returns (bits, confidence) where confidence is the per-bit fraction of
    block votes that agreed with the decided bit (0.5 = coin flip, 1.0 = unanimous).
    """
    _, _, _, S, _, _ = analyse(marked, band, block)
    votes = qim_extract(S[:, 0], delta)                    # one hard bit per block
    bit_of = block_plan(key, S.shape[0], n_bits)

    ones = np.bincount(bit_of, weights=votes, minlength=n_bits)   # votes for 1
    total = np.bincount(bit_of, minlength=n_bits)                 # copies per bit
    frac_one = ones / total
    bits = (frac_one >= 0.5).astype(np.uint8)              # majority vote
    confidence = np.where(bits == 1, frac_one, 1.0 - frac_one)
    return bits, confidence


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
                   delta: float, band: str, block: int, slot_bytes: int):
    output_dir.mkdir(parents=True, exist_ok=True)
    files = sorted(p for p in input_dir.iterdir() if p.suffix.lower() in IMAGE_EXTS)
    if not files:
        print(f"No images found in '{input_dir}'.")
        return

    n_bits = payload_bit_count(slot_bytes)
    rows = []
    for path in files:
        original = np.asarray(Image.open(path).convert("RGB"), dtype=np.uint8)

        message = message_template.format(name=path.stem)
        bits = build_payload_bits(message, slot_bytes)

        marked = embed_hybrid(original, bits, key, delta, band, block)

        # Lossless PNG, so the saved file is exactly what was embedded.
        out_path = output_dir / f"{path.stem}_dwtdctsvd.png"
        Image.fromarray(marked).save(out_path, format="PNG")

        # Reload and decode BLINDLY (original image not passed in).
        reloaded = np.asarray(Image.open(out_path).convert("RGB"), dtype=np.uint8)
        got, conf = extract_hybrid(reloaded, key, delta, n_bits, band, block)
        recovered, ok = parse_payload_bits(got, slot_bytes)
        bit_acc = 100.0 * np.mean(got == bits)

        h, w = usable_size(original.shape, block)
        n_blocks = (h // 2 // block) * (w // 2 // block)
        diff = np.abs(original.astype(np.int16) - marked.astype(np.int16))
        row = {
            "image": path.name,
            "output": out_path.name,
            "size": f"{original.shape[1]}x{original.shape[0]}",
            "delta": delta,
            "band": band,
            "block": block,
            "payload_bits": n_bits,
            "blocks_used": n_blocks,
            "copies_per_bit": n_blocks // n_bits,
            "max_abs_change": int(diff.max()),
            "psnr_db": round(psnr(original, marked), 2),
            "bit_accuracy_pct": round(bit_acc, 2),
            "mean_vote_confidence": round(float(conf.mean()), 3),
            "extracted_ok": ok,
            "extracted_message": recovered,
        }
        rows.append(row)
        print(f"[{'OK ' if ok else 'ERR'}] {path.name} -> {out_path.name} | "
              f"PSNR {row['psnr_db']} dB | bit acc {row['bit_accuracy_pct']}% | "
              f"vote conf {row['mean_vote_confidence']} | max change {row['max_abs_change']}")

    report = output_dir / "dwt_dct_svd_report.csv"
    with report.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)
    print(f"\nProcessed {len(rows)} image(s). Report: {report}")


def main():
    here = Path(__file__).resolve().parent
    ap = argparse.ArgumentParser(description="Hybrid DWT-DCT-SVD watermarking with QIM (Eq. 3).")
    ap.add_argument("--input", default=str(here / "input images"), help="folder with source images")
    ap.add_argument("--output", default=str(here / "Hybrid DWT-DCT-SVD output"),
                    help="folder for watermarked PNGs")
    ap.add_argument("--key", default="RBP-secret-key", help="secret key for the block permutation")
    ap.add_argument("--delta", type=float, default=30.0, help="quantization step Delta in Eq. (3)")
    ap.add_argument("--band", default="LL", choices=BANDS, help="DWT sub-band to mark")
    ap.add_argument("--block", type=int, default=4, help="DCT/SVD block size inside the sub-band")
    ap.add_argument("--slot-bytes", type=int, default=SLOT_BYTES,
                    help="fixed message slot size in bytes (blind decoder needs it)")
    ap.add_argument("--message", default="AI-GENERATED|SD3.5|{name}",
                    help="payload text; {name} is replaced with the image file name")
    args = ap.parse_args()
    process_folder(Path(args.input), Path(args.output), args.key, args.message,
                   args.delta, args.band, args.block, args.slot_bytes)


if __name__ == "__main__":
    main()
