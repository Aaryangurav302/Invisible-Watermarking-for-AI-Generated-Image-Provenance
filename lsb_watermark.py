"""
Spatial Baseline: LSB (Least Significant Bit) watermarking
==========================================================

Implements Eq. (1) from the paper:

        x'_i = 2 * floor(x_i / 2) + m_i

  x_i   : a pixel value (0..255) chosen by a secret key
  m_i   : one payload bit (0 or 1)
  x'_i  : the watermarked pixel value

2 * floor(x_i / 2) clears the lowest bit (200 -> 200, 201 -> 200), then
adding m_i writes the payload bit there. Each pixel changes by at most
one grey level, so the mark can't be seen. Because it lives only in the
lowest bit, any operation that recomputes pixel values (JPEG, resize,
screenshot) destroys it. That is why LSB is the fragility reference.

Pipeline
--------
1. Read every image in  "input images/".
2. Build the payload: [32-bit length header][message bytes][32-bit CRC].
3. Use the secret key to seed a PRNG and pick which pixel values
   (positions in the flattened H x W x C array) carry the bits.
4. Apply Eq. (1) to those positions, vectorised with NumPy.
5. Save the result as lossless PNG in "LSB output/".
6. Read the mark back and check it, report PSNR and max change,
   and write a CSV summary.

Usage
-----
    python lsb_watermark.py
    python lsb_watermark.py --input "input images" --output "LSB output" --key "my-secret"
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

# The payload is framed so the extractor knows how many bits to read
# (header) and can check they came back intact (CRC).
HEADER_BITS = 32  # unsigned 32-bit message length, in bytes
CRC_BITS = 32     # CRC-32 of the message bytes


# ----------------------------------------------------------------------
# Payload helpers: bytes <-> bits
# ----------------------------------------------------------------------
def build_payload_bits(message: str) -> np.ndarray:
    """
    Convert a text message into the bit sequence m_i to embed.

    Layout: [len (32 bits)] [message bytes (8*len bits)] [CRC-32 (32 bits)]
    np.unpackbits turns each byte into 8 bits (MSB first), all at once.
    """
    msg = message.encode("utf-8")
    header = len(msg).to_bytes(4, "big")
    crc = zlib.crc32(msg).to_bytes(4, "big")
    framed = np.frombuffer(header + msg + crc, dtype=np.uint8)
    return np.unpackbits(framed)  # uint8 array of 0/1 values


def bits_to_bytes(bits: np.ndarray) -> bytes:
    """Inverse of unpackbits: pack groups of 8 bits back into bytes."""
    return np.packbits(bits.astype(np.uint8)).tobytes()


# ----------------------------------------------------------------------
# Key-based pixel selection
# ----------------------------------------------------------------------
def key_to_rng(key: str) -> np.random.Generator:
    """
    Turn the secret key into a reproducible random generator.

    SHA-256 maps any key string to a fixed 256-bit seed. Embedder and
    extractor get the same seed from the same key, so they pick the same
    pixel positions. Without the key, an attacker can't tell which
    pixels carry the mark.
    """
    seed = int.from_bytes(hashlib.sha256(key.encode("utf-8")).digest(), "big")
    return np.random.default_rng(seed)


def key_permutation(key: str, total_values: int) -> np.ndarray:
    """
    Key-seeded random ordering of every pixel-value index (0 .. H*W*C-1).

    Payload bit k goes to perm[k]. A full permutation means:
      * no pixel value carries two bits (indices are distinct), and
      * any prefix perm[:n] is the same whatever n is, so the extractor
        can read the 32-bit header first and then the rest without
        knowing the payload length in advance.
    """
    return key_to_rng(key).permutation(total_values)


# ----------------------------------------------------------------------
# Core: Eq. (1) embedding and its inverse
# ----------------------------------------------------------------------
def embed_lsb(pixels: np.ndarray, bits: np.ndarray, key: str) -> np.ndarray:
    """
    Embed `bits` into `pixels` with x'_i = 2*floor(x_i/2) + m_i.

    pixels : uint8 array of shape (H, W, C)
    bits   : uint8 array of 0/1 payload bits
    returns: a new watermarked uint8 array of the same shape
    """
    flat = pixels.reshape(-1).copy()             # 1-D copy of every channel value
    if bits.size > flat.size:
        raise ValueError(f"Payload ({bits.size} bits) exceeds capacity ({flat.size} values).")
    pos = key_permutation(key, flat.size)[:bits.size]  # key-selected sequence x_i

    x = flat[pos]
    # Eq. (1), done literally and vectorised:
    #   (x // 2) * 2  -> 2*floor(x/2), which clears the LSB
    #   + bits        -> writes m_i into the LSB
    # (x & 0xFE) | bits gives the same result with bit operations.
    flat[pos] = (x // 2) * 2 + bits

    return flat.reshape(pixels.shape)


def extract_lsb(pixels: np.ndarray, key: str):
    """
    Recover the message: regenerate the key's positions, read each LSB
    (x mod 2 = m_i), parse the header, and check the CRC.

    Returns (message or None, crc_ok: bool).
    """
    flat = pixels.reshape(-1)
    total = flat.size
    perm = key_permutation(key, total)            # same order the embedder used

    # Step 1: read the 32-bit length header from the first positions.
    msg_len = int.from_bytes(bits_to_bytes(flat[perm[:HEADER_BITS]] & 1), "big")

    n_bits = HEADER_BITS + 8 * msg_len + CRC_BITS
    if msg_len == 0 or n_bits > total:
        return None, False  # header is garbage: no or damaged watermark

    # Step 2: read the full payload. LSB = x mod 2 = m_i.
    bits = flat[perm[:n_bits]] & 1
    data = bits_to_bytes(bits)

    msg = data[4:4 + msg_len]
    crc_stored = int.from_bytes(data[4 + msg_len:8 + msg_len], "big")
    crc_ok = zlib.crc32(msg) == crc_stored
    return (msg.decode("utf-8", errors="replace") if crc_ok else None), crc_ok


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
def process_folder(input_dir: Path, output_dir: Path, key: str, message_template: str):
    output_dir.mkdir(parents=True, exist_ok=True)
    files = sorted(p for p in input_dir.iterdir() if p.suffix.lower() in IMAGE_EXTS)
    if not files:
        print(f"No images found in '{input_dir}'.")
        return

    rows = []
    for path in files:
        # Convert to RGB so every image has the same 3-channel uint8 layout
        # (Stable Diffusion PNGs are RGB, sometimes RGBA).
        img = Image.open(path).convert("RGB")
        original = np.asarray(img, dtype=np.uint8)

        # A per-image message, so each output can be traced to its source.
        message = message_template.format(name=path.stem)
        bits = build_payload_bits(message)

        marked = embed_lsb(original, bits, key)

        # PNG is lossless. Saving as JPEG would destroy the LSB mark,
        # which is the fragility this baseline is meant to show.
        out_path = output_dir / f"{path.stem}_lsb.png"
        Image.fromarray(marked).save(out_path, format="PNG")

        # Reload from disk to prove the mark survived the save.
        reloaded = np.asarray(Image.open(out_path).convert("RGB"), dtype=np.uint8)
        recovered, ok = extract_lsb(reloaded, key)

        diff = np.abs(original.astype(np.int16) - marked.astype(np.int16))
        changed = int(np.count_nonzero(diff))
        row = {
            "image": path.name,
            "output": out_path.name,
            "size": f"{original.shape[1]}x{original.shape[0]}",
            "payload_bits": bits.size,
            "pixels_changed": changed,        # about half of payload_bits: LSB already matched for the rest
            "max_abs_change": int(diff.max()),  # always <= 1 for LSB
            "psnr_db": round(psnr(original, marked), 2),
            "extracted_ok": ok,
            "extracted_message": recovered,
        }
        rows.append(row)
        print(f"[{'OK ' if ok else 'ERR'}] {path.name} -> {out_path.name} | "
              f"PSNR {row['psnr_db']} dB | max change {row['max_abs_change']} | "
              f"{changed}/{bits.size} values flipped")

    # Save a summary table for the report.
    report = output_dir / "lsb_report.csv"
    with report.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)
    print(f"\nProcessed {len(rows)} image(s). Report: {report}")


def main():
    here = Path(__file__).resolve().parent
    ap = argparse.ArgumentParser(description="LSB spatial watermarking baseline (Eq. 1).")
    ap.add_argument("--input", default=str(here / "input images"), help="folder with source images")
    ap.add_argument("--output", default=str(here / "LSB output"), help="folder for watermarked PNGs")
    ap.add_argument("--key", default="RBP-secret-key", help="secret key that selects the pixel positions")
    ap.add_argument("--message", default="AI-GENERATED|SD3.5|{name}",
                    help="payload text; {name} is replaced with the image file name")
    args = ap.parse_args()
    process_folder(Path(args.input), Path(args.output), args.key, args.message)


if __name__ == "__main__":
    main()
