"""
Learning-Based Watermark: pretrained HiDDeN (Zhu et al., ECCV 2018), applied tile-wise
======================================================================================

Pipeline (Fig. 5)
-----------------
        message m (L = 30 bits)
                |
    image x --> [ frozen encoder E_theta ] --> x_w --> attack T --> x_w' --> [ frozen decoder D_phi ] --> m_hat

  * No network is trained here. The encoder E_theta and decoder D_phi are loaded
    from a pretrained HiDDeN checkpoint and kept frozen (eval mode, no gradients).
  * HiDDeN is post-hoc: it marks any finished image, so it works on Stable
    Diffusion 3.5 outputs without touching the diffusion model (unlike Stable
    Signature, which would need the SD3.5 latent decoder to be fine-tuned).
  * The pretrained model carries L = 30 bits on 128x128 inputs, so L = 30 is the
    common payload length for all five methods.

Tiling for 512x512 images
-------------------------
The network was trained on 128x128 images, so a 512x512 image is cut into a
4x4 grid of 16 non-overlapping 128x128 tiles:

    +----+----+----+----+
    | t0 | t1 | t2 | t3 |      * every tile is encoded with the SAME 30-bit message;
    +----+----+----+----+      * all 16 tiles go through the encoder as one batch
    | t4 | .. | .. | .. |        (one forward pass per image, small VRAM footprint);
    +----+----+----+----+      * the marked tiles are stitched back together.
    | .. | .. | .. | .. |
    +----+----+----+----+      Decoding runs D_phi on all 16 tiles, giving 16 noisy
    | .. | .. | .. | t15|      copies of each bit, combined by a per-bit MAJORITY VOTE.
    +----+----+----+----+

The vote is what makes the tiling worthwhile: an attack that damages a few
tiles (a crop, a local edit) only removes a few of the 16 votes per bit.
Ties (8 vs 8) are broken by the mean of the decoder's soft outputs.

Images whose side is not a multiple of 128 are handled like the other scripts:
the largest 128-aligned region is marked and the border is left unchanged.

Payload
-------
To keep the benchmark fair, the payload is an image ID derived from the same
generation record text as the other methods ("AI-GENERATED|SD3.5|<name>").
A 30-bit ID cannot hold that text, so the ID is the first 30 bits of
SHA-256(key | text). The verifier rebuilds the same ID from the record and
compares bit by bit. (--fixed-message gives every image one shared ID instead.)

HiDDeN conventions reproduced exactly (they must match training)
----------------------------------------------------------------
  * pixels are normalised to [-1, 1]   (x / 127.5 - 1)
  * the message is a {0, 1} float vector
  * a decoded bit is 1 when the decoder output is >= 0.5 (round + clip to {0,1})

Checkpoint
----------
Point --checkpoint at a pretrained HiDDeN .pth/.pyt file from the reference
implementation (github.com/ando-khachatryan/HiDDeN). It stores the
encoder/decoder weights under 'enc-dec-model' with keys 'encoder.*' and
'decoder.*'. The layer counts, channel widths and message length are read
from the weight shapes, so no options file is needed.

Usage
-----
    python hidden_watermark.py --checkpoint "asset/hidden/combined-noise.pyt"
    python hidden_watermark.py --checkpoint ckpt.pyt --strength 0.8 --device cpu
    python hidden_watermark.py --checkpoint ckpt.pyt --input "input images" --output "Learning-Based Watermark output"

Requires: torch, numpy, pillow   (pip install torch numpy pillow)
"""

import argparse
import csv
import hashlib
import re
import time
from pathlib import Path

import numpy as np
import torch
import torch.nn as nn
from PIL import Image

# File types we accept as input.
IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".bmp", ".tif", ".tiff", ".webp"}

TILE = 128          # input size the pretrained HiDDeN network was trained on
MESSAGE_BITS = 30   # L: payload length of the pretrained model (common to all methods)


# ----------------------------------------------------------------------
# HiDDeN architecture (same layer names as the reference code, so the
# pretrained state dict loads with strict=True)
# ----------------------------------------------------------------------
class ConvBNRelu(nn.Module):
    """3x3 convolution -> batch norm -> ReLU, the basic HiDDeN building block."""

    def __init__(self, c_in: int, c_out: int):
        super().__init__()
        self.layers = nn.Sequential(
            nn.Conv2d(c_in, c_out, kernel_size=3, stride=1, padding=1),
            nn.BatchNorm2d(c_out),
            nn.ReLU(inplace=True),
        )

    def forward(self, x):
        return self.layers(x)


class HiDDeNEncoder(nn.Module):
    """
    E_theta(x, m):
      1. conv_layers extract image features            (B, C, H, W)
      2. the message m (B, L) is copied to every pixel (B, L, H, W)
      3. [message, features, image] are concatenated   (B, L + C + 3, H, W)
      4. one more ConvBNRelu and a 1x1 conv give the watermarked image (B, 3, H, W)
    Feeding the raw image again in step 3 lets the network output an image
    close to the input, so the change it makes stays small.
    """

    def __init__(self, blocks: int, channels: int, msg_len: int):
        super().__init__()
        layers = [ConvBNRelu(3, channels)] + [ConvBNRelu(channels, channels) for _ in range(blocks - 1)]
        self.conv_layers = nn.Sequential(*layers)
        self.after_concat_layer = ConvBNRelu(channels + 3 + msg_len, channels)
        self.final_layer = nn.Conv2d(channels, 3, kernel_size=1)

    def forward(self, image, message):
        features = self.conv_layers(image)
        h, w = image.shape[-2:]
        expanded = message[:, :, None, None].expand(-1, -1, h, w)   # spread m over space
        x = torch.cat([expanded, features, image], dim=1)
        return self.final_layer(self.after_concat_layer(x))


class HiDDeNDecoder(nn.Module):
    """
    D_phi(x_w'):
      ConvBNRelu stack -> ConvBNRelu down to L channels -> global average pool
      -> linear layer -> L soft bit values (about 0 for bit 0, about 1 for bit 1).
    The global average pool means every pixel of the tile votes for every bit,
    which is why the mark is spread over the whole tile.
    """

    def __init__(self, blocks: int, channels: int, msg_len: int):
        super().__init__()
        layers = [ConvBNRelu(3, channels)] + [ConvBNRelu(channels, channels) for _ in range(blocks - 1)]
        layers += [ConvBNRelu(channels, msg_len), nn.AdaptiveAvgPool2d((1, 1))]
        self.layers = nn.Sequential(*layers)
        self.linear = nn.Linear(msg_len, msg_len)

    def forward(self, image):
        return self.linear(self.layers(image).flatten(1))


# ----------------------------------------------------------------------
# Checkpoint loading: infer the architecture from the weight shapes
# ----------------------------------------------------------------------
def _sub_state(state: dict, prefix: str) -> dict:
    """Keep the keys that start with `prefix` and strip it."""
    return {k[len(prefix):]: v for k, v in state.items() if k.startswith(prefix)}


def _count_blocks(state: dict, seq_name: str) -> int:
    """Number of ConvBNRelu blocks inside nn.Sequential `seq_name` (by distinct indices)."""
    pat = re.compile(rf"^{seq_name}\.(\d+)\.layers\.0\.weight$")
    return sum(1 for k in state if pat.match(k))


def load_hidden(checkpoint: Path, device: torch.device, trust: bool = False):
    """
    Load a pretrained HiDDeN checkpoint and return the frozen (encoder, decoder, L).

    weights_only=True refuses to unpickle arbitrary code; pass --trust-checkpoint
    only for a file from a source you trust if that safe load fails.
    """
    ckpt = torch.load(checkpoint, map_location="cpu", weights_only=not trust)

    # Reference checkpoints keep the model under 'enc-dec-model'; accept a bare state dict too.
    state = ckpt.get("enc-dec-model", ckpt) if isinstance(ckpt, dict) else ckpt
    state = {k.removeprefix("module."): v for k, v in state.items()}  # DataParallel wrapper
    enc_sd, dec_sd = _sub_state(state, "encoder."), _sub_state(state, "decoder.")
    if not enc_sd or not dec_sd:
        raise ValueError(f"{checkpoint} has no 'encoder.*' / 'decoder.*' weights; is it a HiDDeN checkpoint?")

    # Architecture from shapes:
    #   conv_layers.0 conv weight: (C, 3, 3, 3)        -> encoder channels C
    #   after_concat conv weight:  (C, C + 3 + L, 3, 3) -> message length L
    #   decoder.layers has (blocks + 1) ConvBNRelu (the last one maps to L channels)
    enc_blocks = _count_blocks(enc_sd, "conv_layers")
    enc_ch = enc_sd["conv_layers.0.layers.0.weight"].shape[0]
    msg_len = enc_sd["after_concat_layer.layers.0.weight"].shape[1] - enc_ch - 3
    dec_blocks = _count_blocks(dec_sd, "layers") - 1
    dec_ch = dec_sd["layers.0.layers.0.weight"].shape[0]
    if dec_sd["linear.weight"].shape[0] != msg_len:
        raise ValueError("Encoder and decoder disagree on the message length.")

    encoder = HiDDeNEncoder(enc_blocks, enc_ch, msg_len)
    decoder = HiDDeNDecoder(dec_blocks, dec_ch, msg_len)
    encoder.load_state_dict(enc_sd, strict=True)
    decoder.load_state_dict(dec_sd, strict=True)

    # Frozen: eval() makes batch norm use its stored statistics, and no
    # parameter will ever need a gradient.
    for net in (encoder, decoder):
        net.eval().requires_grad_(False).to(device)

    print(f"Loaded HiDDeN: encoder {enc_blocks}x{enc_ch}ch, decoder {dec_blocks}x{dec_ch}ch, "
          f"L = {msg_len} bits, device = {device}")
    return encoder, decoder, msg_len


# ----------------------------------------------------------------------
# Payload: 30-bit image ID from the generation record
# ----------------------------------------------------------------------
def message_bits(record: str, key: str, n_bits: int) -> np.ndarray:
    """First n_bits of SHA-256(key | record) as a {0,1} uint8 vector (deterministic)."""
    digest = hashlib.sha256(f"{key}|{record}".encode("utf-8")).digest()
    return np.unpackbits(np.frombuffer(digest, dtype=np.uint8))[:n_bits]


def bits_to_str(bits: np.ndarray) -> str:
    return "".join(map(str, bits.astype(int)))


# ----------------------------------------------------------------------
# Tiling helpers: (H, W, 3) uint8  <->  (N, 3, 128, 128) tensor in [-1, 1]
# ----------------------------------------------------------------------
def usable_size(shape, tile: int = TILE):
    """Largest H, W divisible by the tile size. The border outside stays unmarked."""
    return (shape[0] // tile) * tile, (shape[1] // tile) * tile


def to_tiles(rgb: np.ndarray, device: torch.device, tile: int = TILE) -> torch.Tensor:
    """
    Cut the 128-aligned region into tiles with reshapes only (no Python loop):
        (H, W, 3) -> (gh, tile, gw, tile, 3) -> (gh, gw, 3, tile, tile) -> (gh*gw, 3, tile, tile)
    Tile order is row-major (t0 top-left ... t15 bottom-right for 512x512).
    """
    h, w = usable_size(rgb.shape, tile)
    x = torch.from_numpy(np.ascontiguousarray(rgb[:h, :w])).to(device=device, dtype=torch.float32)
    x = x / 127.5 - 1.0                                   # [0, 255] -> [-1, 1], as in training
    gh, gw = h // tile, w // tile
    return x.reshape(gh, tile, gw, tile, 3).permute(0, 2, 4, 1, 3).reshape(gh * gw, 3, tile, tile)


def from_tiles(tiles: torch.Tensor, grid, tile: int = TILE) -> np.ndarray:
    """Inverse of to_tiles: (N, 3, tile, tile) in [-1, 1] -> (H, W, 3) uint8."""
    gh, gw = grid
    x = tiles.reshape(gh, gw, 3, tile, tile).permute(0, 3, 1, 4, 2).reshape(gh * tile, gw * tile, 3)
    x = ((x.clamp(-1.0, 1.0) + 1.0) * 127.5).round()      # back to [0, 255] integers
    return x.to(torch.uint8).cpu().numpy()


# ----------------------------------------------------------------------
# Embedding (E_theta) and extraction (D_phi + majority vote)
# ----------------------------------------------------------------------
@torch.inference_mode()
def embed(rgb: np.ndarray, bits: np.ndarray, encoder: nn.Module, device: torch.device,
          strength: float = 1.0) -> np.ndarray:
    """
    Watermark an RGB uint8 image with `bits` (same message in every tile).

    strength scales the residual the encoder adds:
        x_w = x + strength * (E_theta(x, m) - x)
    1.0 is the network's own output; < 1 is more invisible but less robust.
    """
    tiles = to_tiles(rgb, device)
    msg = torch.as_tensor(bits, dtype=torch.float32, device=device).expand(tiles.shape[0], -1)
    encoded = encoder(tiles, msg)                         # all tiles in one batch
    marked_tiles = tiles + strength * (encoded - tiles)

    h, w = usable_size(rgb.shape)
    out = rgb.copy()                                      # border (if any) left unchanged
    out[:h, :w] = from_tiles(marked_tiles, (h // TILE, w // TILE))
    return out


@torch.inference_mode()
def extract(rgb: np.ndarray, decoder: nn.Module, device: torch.device):
    """
    Blind extraction (no original image, no message needed).

    Returns
      bits       : (L,) uint8, majority vote over tiles
      confidence : (L,) fraction of tiles that agree with the voted bit
                   (0.5 = coin flip, 1.0 = unanimous)
      tile_bits  : (N, L) uint8, each tile's own hard decision
    """
    soft = decoder(to_tiles(rgb, device)).cpu().numpy()   # (N, L) soft values, ~0 or ~1
    tile_bits = (soft >= 0.5).astype(np.uint8)            # = round().clip(0, 1) in HiDDeN

    n = tile_bits.shape[0]
    ones = tile_bits.sum(axis=0)                          # votes for "1" per bit
    bits = (2 * ones > n).astype(np.uint8)                # strict majority
    tie = 2 * ones == n                                   # only possible for even n
    bits[tie] = (soft.mean(axis=0)[tie] >= 0.5)           # break ties with the mean soft value
    confidence = np.where(bits == 1, ones, n - ones) / n
    return bits, confidence, tile_bits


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
def process_folder(input_dir: Path, output_dir: Path, checkpoint: Path, key: str,
                   message_template: str, strength: float, device: torch.device,
                   trust: bool, fixed_message: bool):
    files = sorted(p for p in input_dir.iterdir() if p.suffix.lower() in IMAGE_EXTS)
    if not files:
        print(f"No images found in '{input_dir}'.")
        return
    output_dir.mkdir(parents=True, exist_ok=True)

    encoder, decoder, n_bits = load_hidden(checkpoint, device, trust)
    if n_bits != MESSAGE_BITS:
        print(f"Note: checkpoint carries {n_bits} bits, not {MESSAGE_BITS}; using {n_bits}.")

    rows = []
    for path in files:
        original = np.asarray(Image.open(path).convert("RGB"), dtype=np.uint8)
        h, w = usable_size(original.shape)
        if h == 0 or w == 0:
            print(f"[SKIP] {path.name}: smaller than one {TILE}x{TILE} tile.")
            continue

        record = message_template.format(name="shared" if fixed_message else path.stem)
        bits = message_bits(record, key, n_bits)

        if device.type == "cuda":
            torch.cuda.synchronize()
        t0 = time.perf_counter()
        marked = embed(original, bits, encoder, device, strength)
        t_embed = time.perf_counter() - t0

        # Lossless PNG, so the saved file is exactly what the encoder produced.
        out_path = output_dir / f"{path.stem}_hidden.png"
        Image.fromarray(marked).save(out_path, format="PNG")

        # Reload and decode BLINDLY (no attack here: T = identity).
        reloaded = np.asarray(Image.open(out_path).convert("RGB"), dtype=np.uint8)
        t0 = time.perf_counter()
        got, conf, tile_bits = extract(reloaded, decoder, device)
        t_extract = time.perf_counter() - t0

        bit_acc = 100.0 * np.mean(got == bits)
        tile_acc = 100.0 * np.mean(tile_bits == bits[None, :])   # before the vote
        diff = np.abs(original.astype(np.int16) - marked.astype(np.int16))
        row = {
            "image": path.name,
            "output": out_path.name,
            "size": f"{original.shape[1]}x{original.shape[0]}",
            "tiles": tile_bits.shape[0],
            "strength": strength,
            "payload_bits": n_bits,
            "message": bits_to_str(bits),
            "decoded": bits_to_str(got),
            "max_abs_change": int(diff.max()),
            "psnr_db": round(psnr(original, marked), 2),
            "tile_bit_accuracy_pct": round(tile_acc, 2),
            "bit_accuracy_pct": round(bit_acc, 2),
            "mean_vote_confidence": round(float(conf.mean()), 3),
            "extracted_ok": bool(np.array_equal(got, bits)),
            "embed_ms": round(1000 * t_embed, 1),
            "extract_ms": round(1000 * t_extract, 1),
        }
        rows.append(row)
        print(f"[{'OK ' if row['extracted_ok'] else 'ERR'}] {path.name} -> {out_path.name} | "
              f"PSNR {row['psnr_db']} dB | bit acc {row['bit_accuracy_pct']}% "
              f"(per tile {row['tile_bit_accuracy_pct']}%) | vote conf {row['mean_vote_confidence']} | "
              f"embed {row['embed_ms']} ms")

    if not rows:
        return
    report = output_dir / "hidden_report.csv"
    with report.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)
    ok = sum(r["extracted_ok"] for r in rows)
    print(f"\nProcessed {len(rows)} image(s), {ok} decoded exactly. "
          f"Mean PSNR {np.mean([r['psnr_db'] for r in rows]):.2f} dB. Report: {report}")


def main():
    here = Path(__file__).resolve().parent
    ap = argparse.ArgumentParser(description="Tiled pretrained-HiDDeN watermarking (no training).")
    ap.add_argument("--checkpoint", required=True, help="pretrained HiDDeN checkpoint (.pth / .pyt)")
    ap.add_argument("--input", default=str(here / "input images"), help="folder with source images")
    ap.add_argument("--output", default=str(here / "Learning-Based Watermark output"),
                    help="folder for watermarked PNGs")
    ap.add_argument("--key", default="RBP-secret-key", help="secret key mixed into the 30-bit image ID")
    ap.add_argument("--message", default="AI-GENERATED|SD3.5|{name}",
                    help="generation record hashed into the ID; {name} = image file name")
    ap.add_argument("--fixed-message", action="store_true",
                    help="embed one shared ID in every image instead of a per-image ID")
    ap.add_argument("--strength", type=float, default=1.0,
                    help="scale of the encoder residual (1.0 = network output)")
    ap.add_argument("--device", default="cuda" if torch.cuda.is_available() else "cpu",
                    help="cuda or cpu (default: cuda if available)")
    ap.add_argument("--trust-checkpoint", action="store_true",
                    help="allow full unpickling if the safe weights-only load fails (trusted files only)")
    args = ap.parse_args()

    process_folder(Path(args.input), Path(args.output), Path(args.checkpoint), args.key,
                   args.message, args.strength, torch.device(args.device),
                   args.trust_checkpoint, args.fixed_message)


if __name__ == "__main__":
    main()
