# Benchmark results (pilot run)

Measured on 20 Stable Diffusion 3.5 images (512x512) from 'input images'. This is a pilot run, not the full few-hundred-image study.

- Mode: regenerated with the common 30-bit image ID for every method; strengths tuned for a mean PSNR >= 38.0 dB (LSB has no strength to tune)
  - LSB: no strength parameter (fixed +/-1 grey level)
- Detection threshold: theoretical FPR <= 1e-06 (Eq. 4), T chosen per method from its L
- FPR negatives: STAND-IN: the 20 unwatermarked originals in 'input images' (no COCO negatives supplied)
- Device: cpu (embed/detect times are for this machine)

## Invisibility, capacity and cost

| Method | Strength | PSNR (dB) | SSIM | L (bits) | Blind | T | Embed (ms) | Detect (ms) | Empirical FPR |
|---|---|---|---|---|---|---|---|---|---|
| LSB | n/a | 95.39 | 1.0000 | 30 | yes | 28 | 24.8 | 0.0 | 0.000 (0/100) |
| DCT | alpha = 0.3687 | 38.00 | 0.9863 | 30 | yes | 28 | 11.0 | 4.4 | 0.000 (0/100) |
| DWT | alpha = 7.33 | 38.51 | 0.9619 | 30 | yes | 28 | 15.3 | 6.8 | 0.000 (0/100) |
| DWT-DCT-SVD | Delta = 67.3 | 38.00 | 0.9767 | 30 | yes | 28 | 21.9 | 14.7 | 0.000 (0/100) |
| HiDDeN (combined-noise) | strength = 0.484 | 38.00 | 0.9853 | 30 | yes | 28 | 392.3 | 544.8 | 0.000 (0/100) |
| HiDDeN (jpeg-compression) | strength = 0.5099 | 38.00 | 0.9825 | 30 | yes | 28 | 299.0 | 417.8 | 0.000 (0/100) |

## Bit accuracy (%) per attack

| Attack | LSB | DCT | DWT | DWT-DCT-SVD | HiDDeN (combined-noise) | HiDDeN (jpeg-compression) |
|---|---|---|---|---|---|---|
| none | 100.0 | 100.0 | 100.0 | 100.0 | 87.3 | 97.3 |
| jpeg_q90 | 47.7 | 100.0 | 100.0 | 100.0 | 63.2 | 81.2 |
| jpeg_q70 | 51.0 | 100.0 | 100.0 | 100.0 | 56.2 | 73.5 |
| jpeg_q50 | 52.2 | 100.0 | 100.0 | 100.0 | 53.8 | 69.3 |
| jpeg_q30 | 48.8 | 100.0 | 100.0 | 100.0 | 52.7 | 64.2 |
| resize_0.5 | 48.3 | 100.0 | 100.0 | 100.0 | 78.2 | 89.7 |
| resize_0.75 | 51.7 | 100.0 | 100.0 | 100.0 | 82.7 | 96.7 |
| resize_1.5 | 69.7 | 100.0 | 100.0 | 100.0 | 87.0 | 97.3 |
| crop_resize_90 | 51.5 | 56.0 | 46.7 | 54.8 | 85.2 | 86.8 |
| crop_pad_90 | 96.5 | 100.0 | 100.0 | 100.0 | 87.2 | 96.5 |
| crop_resize_75 | 49.8 | 50.8 | 48.8 | 52.3 | 83.3 | 85.3 |
| crop_pad_75 | 93.2 | 100.0 | 100.0 | 100.0 | 86.2 | 96.3 |
| crop_resize_50 | 49.8 | 50.7 | 52.8 | 52.2 | 78.2 | 77.2 |
| crop_pad_50 | 76.0 | 100.0 | 100.0 | 72.8 | 83.5 | 88.5 |
| rotate_+2 | 48.3 | 61.8 | 49.5 | 61.3 | 83.5 | 81.8 |
| rotate_-2 | 45.2 | 59.2 | 51.2 | 59.8 | 83.0 | 81.0 |
| rotate_+5 | 51.2 | 50.3 | 49.2 | 50.0 | 80.8 | 81.7 |
| rotate_-5 | 49.8 | 49.5 | 49.5 | 53.7 | 81.7 | 79.8 |
| rotate_+15 | 52.5 | 49.2 | 53.8 | 49.2 | 70.3 | 72.3 |
| rotate_-15 | 51.8 | 48.3 | 49.0 | 49.7 | 71.0 | 73.0 |
| noise_s5 | 45.8 | 100.0 | 100.0 | 100.0 | 81.0 | 94.8 |
| noise_s10 | 51.0 | 100.0 | 100.0 | 100.0 | 67.5 | 86.2 |
| noise_s15 | 49.0 | 100.0 | 100.0 | 100.0 | 60.3 | 75.8 |
| blur_k3 | 53.3 | 100.0 | 100.0 | 100.0 | 81.7 | 94.3 |
| blur_k5 | 53.8 | 100.0 | 100.0 | 100.0 | 77.5 | 90.2 |
| blur_k7 | 46.7 | 98.3 | 98.2 | 100.0 | 73.2 | 82.7 |
| brightness_0.7 | 53.7 | 100.0 | 100.0 | 47.5 | 86.3 | 96.7 |
| contrast_0.7 | 51.3 | 100.0 | 100.0 | 48.8 | 86.3 | 97.0 |
| brightness_1.3 | 50.2 | 100.0 | 100.0 | 50.5 | 87.0 | 97.0 |
| contrast_1.3 | 48.5 | 100.0 | 100.0 | 51.8 | 85.7 | 95.5 |
| screenshot | 44.7 | 59.0 | 50.8 | 52.2 | 56.2 | 64.8 |

## Detection rate (TPR at the threshold T) per attack

| Attack | LSB | DCT | DWT | DWT-DCT-SVD | HiDDeN (combined-noise) | HiDDeN (jpeg-compression) |
|---|---|---|---|---|---|---|
| none | 1.00 | 1.00 | 1.00 | 1.00 | 0.30 | 0.95 |
| jpeg_q90 | 0.00 | 1.00 | 1.00 | 1.00 | 0.00 | 0.00 |
| jpeg_q70 | 0.00 | 1.00 | 1.00 | 1.00 | 0.00 | 0.00 |
| jpeg_q50 | 0.00 | 1.00 | 1.00 | 1.00 | 0.00 | 0.00 |
| jpeg_q30 | 0.00 | 1.00 | 1.00 | 1.00 | 0.00 | 0.00 |
| resize_0.5 | 0.00 | 1.00 | 1.00 | 1.00 | 0.00 | 0.50 |
| resize_0.75 | 0.00 | 1.00 | 1.00 | 1.00 | 0.10 | 0.90 |
| resize_1.5 | 0.05 | 1.00 | 1.00 | 1.00 | 0.30 | 0.90 |
| crop_resize_90 | 0.00 | 0.00 | 0.00 | 0.00 | 0.15 | 0.30 |
| crop_pad_90 | 1.00 | 1.00 | 1.00 | 1.00 | 0.30 | 0.85 |
| crop_resize_75 | 0.00 | 0.00 | 0.00 | 0.00 | 0.05 | 0.10 |
| crop_pad_75 | 0.70 | 1.00 | 1.00 | 1.00 | 0.20 | 0.90 |
| crop_resize_50 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.05 |
| crop_pad_50 | 0.00 | 1.00 | 1.00 | 0.00 | 0.10 | 0.25 |
| rotate_+2 | 0.00 | 0.00 | 0.00 | 0.00 | 0.05 | 0.05 |
| rotate_-2 | 0.00 | 0.00 | 0.00 | 0.00 | 0.05 | 0.05 |
| rotate_+5 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.10 |
| rotate_-5 | 0.00 | 0.00 | 0.00 | 0.00 | 0.05 | 0.00 |
| rotate_+15 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 |
| rotate_-15 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 |
| noise_s5 | 0.00 | 1.00 | 1.00 | 1.00 | 0.00 | 0.75 |
| noise_s10 | 0.00 | 1.00 | 1.00 | 1.00 | 0.00 | 0.20 |
| noise_s15 | 0.00 | 1.00 | 1.00 | 1.00 | 0.00 | 0.00 |
| blur_k3 | 0.00 | 1.00 | 1.00 | 1.00 | 0.10 | 0.75 |
| blur_k5 | 0.00 | 1.00 | 1.00 | 1.00 | 0.00 | 0.45 |
| blur_k7 | 0.00 | 1.00 | 0.95 | 1.00 | 0.00 | 0.20 |
| brightness_0.7 | 0.00 | 1.00 | 1.00 | 0.00 | 0.30 | 0.85 |
| contrast_0.7 | 0.00 | 1.00 | 1.00 | 0.00 | 0.25 | 0.85 |
| brightness_1.3 | 0.00 | 1.00 | 1.00 | 0.00 | 0.30 | 0.95 |
| contrast_1.3 | 0.00 | 1.00 | 1.00 | 0.00 | 0.20 | 0.80 |
| screenshot | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 |

## Table III: measured vs expected

Ratings from mean BA per attack group: Good >= 90%, Medium 75-90%, Weak 60-75%, Fails < 60%. Invisibility from mean PSNR: Very high >= 45 dB, High 38-45, Medium to high 33-38, Medium < 33. Crop column = resized crop (90/75/50% area).

| Method | Invisibility | JPEG | Resize | Crop | Cost | Cells matching expectation |
|---|---|---|---|---|---|---|
| LSB | Very high | Fails | Fails | Fails | Very low | 5/5 |
| DCT | High | Good | Good (exp. Medium) | Fails (exp. Weak) | Very low (exp. Low) | 2/5 |
| DWT | High | Good (exp. Medium) | Good | Fails (exp. Weak) | Very low (exp. Low) | 2/5 |
| DWT-DCT-SVD | High | Good | Good | Fails (exp. Weak) | Very low (exp. Low) | 3/5 |
| HiDDeN (combined-noise) | High (exp. Medium to high) | Fails (exp. Good) | Medium (exp. Good) | Medium | High | 2/5 |
| HiDDeN (jpeg-compression) | High (exp. Medium to high) | Weak (exp. Good) | Good | Medium | High | 3/5 |

## Hypotheses

- **H1: SUPPORTED**. LSB fails almost every attack (BA ~50% after one JPEG save, resize or screenshot). Evidence: LSB BA after JPEG q90 / resize 0.75 / screenshot = 47.7%, 51.7%, 44.7%; attacks with BA>=90%: 2 of 30.
- **H2: SUPPORTED**. DCT and DWT survive moderate JPEG and noise at PSNR > ~38 dB but are weak against crop and rotation. Evidence: DCT: PSNR 38.0 dB, JPEG q70/50 100.0%, noise s5/10 100.0%, crop+rotation 52.9%; DWT: PSNR 38.5 dB, JPEG q70/50 100.0%, noise s5/10 100.0%, crop+rotation 50.1%.
- **H3: SUPPORTED**. The learned method is the most robust overall but the slowest (GPU memory not measured on CPU). Evidence: mean BA over all attacks: LSB 54.4%, DCT 84.4%, DWT 83.3%, DWT-DCT-SVD 76.9%, HiDDeN (combined-noise) 76.3%, HiDDeN (jpeg-compression) 84.9%; slowest = HiDDeN (combined-noise) (937 ms embed+detect).
- **H4: NOT SUPPORTED**. Heavy cropping stays hard for every method (regeneration / removal NOT implemented). Evidence: BA after 50% resized crop: LSB 49.8%, DCT 50.7%, DWT 52.8%, DWT-DCT-SVD 52.2%, HiDDeN (combined-noise) 78.2%, HiDDeN (jpeg-compression) 77.2%.
- **H5: SUPPORTED**. pHash links mildly edited copies to their records; SHA-256 always fails. Evidence: tau = 0.2344; pHash recall on mild edits = 1.000; SHA-256 recall on any edit = 0.000; false-match rate between unrelated images at tau = 0.000.

## Provenance lookup: pHash vs SHA-256

tau = 0.2344 (normalised Hamming distance over 64 bits). False-match rate between unrelated originals at tau: 0.000 over 190 pairs.

| Attack | Mild | Mean pHash distance | pHash recall | SHA-256 recall |
|---|---|---|---|---|
| none | yes | 0.0 | 1.0 | 1.0 |
| jpeg_q90 | yes | 0.0026 | 1.0 | 0.0 |
| jpeg_q70 | yes | 0.0021 | 1.0 | 0.0 |
| jpeg_q50 |  | 0.0021 | 1.0 | 0.0 |
| jpeg_q30 |  | 0.0034 | 1.0 | 0.0 |
| resize_0.5 |  | 0.0026 | 1.0 | 0.0 |
| resize_0.75 | yes | 0.0013 | 1.0 | 0.0 |
| resize_1.5 | yes | 0.0013 | 1.0 | 0.0 |
| crop_resize_90 | yes | 0.0836 | 1.0 | 0.0 |
| crop_pad_90 |  | 0.1318 | 0.95 | 0.0 |
| crop_resize_75 |  | 0.2149 | 0.692 | 0.0 |
| crop_pad_75 |  | 0.2391 | 0.55 | 0.0 |
| crop_resize_50 |  | 0.3865 | 0.0 | 0.0 |
| crop_pad_50 |  | 0.2872 | 0.25 | 0.0 |
| rotate_+2 | yes | 0.0562 | 1.0 | 0.0 |
| rotate_-2 | yes | 0.0627 | 1.0 | 0.0 |
| rotate_+5 |  | 0.1357 | 1.0 | 0.0 |
| rotate_-5 |  | 0.1391 | 0.95 | 0.0 |
| rotate_+15 |  | 0.3531 | 0.0 | 0.0 |
| rotate_-15 |  | 0.3536 | 0.05 | 0.0 |
| noise_s5 | yes | 0.0021 | 1.0 | 0.0 |
| noise_s10 |  | 0.0031 | 1.0 | 0.0 |
| noise_s15 |  | 0.0055 | 1.0 | 0.0 |
| blur_k3 | yes | 0.0013 | 1.0 | 0.0 |
| blur_k5 |  | 0.0026 | 1.0 | 0.0 |
| blur_k7 |  | 0.0018 | 1.0 | 0.0 |
| brightness_0.7 |  | 0.0031 | 1.0 | 0.0 |
| contrast_0.7 |  | 0.0031 | 1.0 | 0.0 |
| brightness_1.3 | yes | 0.0294 | 1.0 | 0.0 |
| contrast_1.3 | yes | 0.0216 | 1.0 | 0.0 |
| screenshot | yes | 0.0687 | 1.0 | 0.0 |