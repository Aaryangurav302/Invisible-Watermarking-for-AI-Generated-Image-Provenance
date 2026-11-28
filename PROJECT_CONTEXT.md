# Project Context: Research-Based Project (RBP)

You are helping a team of 3rd-year ECE students with their Research-Based Project (RBP). Read this whole file before doing anything. Reference files are in the `references/` folder next to this file (see Section 12).

---

## 1. HARD RULE: Do not mention "Mark AI" anywhere

The reference files mention an earlier student project called **MarkAI / Mark AI** (a React + Flask + Stable Diffusion web app with an LSB watermark, a SHA-256 hash in PNG metadata, and a simulated JSON "blockchain" ledger).

**Do not include Mark AI anywhere: not in documents, slides, code, comments, file names, commit messages or reports.** Do not write "our earlier project", "our existing system", "the current system", "upgrade/improve the system" or anything else that implies a prior system either. Treat this as a standalone research study. When a reference file depends on Mark AI, rewrite that part using the replacements in Section 6.

---

## 2. Project details

- **Project title (use exactly this, it replaces the old title in the references):**
  **Invisible Watermarking for AI-Generated Image Provenance: A Comparative Evaluation of Spatial, Transform-Domain, and Learning-Based Methods**
- **Old title (do NOT use):** "Robust Invisible Watermarking for Provenance Verification of AI-Generated Images: A Comparative Study of Spatial, Transform-Domain and Learned Techniques"
- **Institution:** School of Electronics and Communication Engineering (ECE), REVA University, Bangalore – 560064
- **Program:** ECM, 5th Semester, Section E, Academic Year 2026–27
- **Guide:** Dr. Nikhath Tabassum, Assistant Professor, School of ECE, REVA University. Guide consent letter dated 10/09/2026.
- **Team:**

| Name | SRN |
|---|---|
| Aaryan Gurav | R24EP001 |
| Girija | R24EP012 |
| Gourish Mokashi | R24EP013 |

- **Team No / Team Name:** not assigned yet (blank in the synopsis). Leave a visible placeholder; do not invent one.
- Do not copy student phone numbers from the reference files into any output.

---

## 3. Summary

**One line:** we hide an invisible "made by AI" mark inside AI-generated images and study which hiding method survives everyday edits (JPEG compression, resizing, cropping, screenshots) while keeping the image visually unchanged.

**Problem statement:** Common invisible watermarks on AI-generated images, especially simple spatial-domain (LSB) marks and metadata-based provenance, are fragile. Ordinary edits such as JPEG compression, resizing, cropping and screenshots erase them, so an AI-generated image can pass as real. A weak watermark is worse than none, because the fake image then gets a clean "not AI-generated" result.

**Research question:** Which invisible watermarking technique best survives real-world edits while keeping the image visually unchanged?

**Sub-problems:**
1. An exact hash (SHA-256) changes completely if even one pixel changes, so an edited copy can never be matched to its provenance record. A perceptual hash (pHash) stays nearly the same for images that look the same.
2. There is no fair side-by-side comparison of classic and learned watermarks on Stable Diffusion images on low-VRAM, student-grade hardware.

**Background / motivation:**
- Diffusion models (e.g., Stable Diffusion) produce photorealistic images in seconds. This enables fake news photos, fake evidence and copyright misuse.
- Labelling AI content is becoming a rule. The EU AI Act asks for machine-readable marking of AI-generated content, and the C2PA "content credentials" standard defines how to attach provenance. Google (SynthID) and Meta already watermark their AI images. Use these as background only; they are not cited on slides.
- Provenance means "where did this image come from". A watermark proves provenance only if it survives the edits images go through online.
- Fits the ECE branch: DCT, DWT and SVD are core signal and image processing tools.

**Story hook (about 1 minute, for presentations):** Two days before a city election, a photo spreads on WhatsApp showing a candidate taking a bag of cash. It was made in ten seconds with an AI generator. The generator's company hid an invisible "I am AI-generated" watermark in it, but after a screenshot, WhatsApp's JPEG compression and a crop, the mark is gone. A journalist's checker says "Not an AI-generated image." Our research asks where to hide the stamp so it survives the screenshot, the compression and the crop while the picture still looks untouched.

---

## 4. Technical scope

### Watermarking methods (5 methods in 3 families)

| Family | Methods | Where the mark hides |
|---|---|---|
| Spatial | LSB (least significant bit), the **baseline** | Last bit of each pixel |
| Transform domain | DCT, DWT, hybrid DWT-DCT-SVD | Mid-frequency coefficients |
| Learning-based | Pretrained HiDDeN or Stable Signature (if GPU allows); no training from scratch | Spread by a neural network |

- **LSB:** changes the last bit of pixel values (e.g., 200 → 201). Invisible, but any JPEG save, resize or screenshot rewrites those bits.
- **DCT (Discrete Cosine Transform):** 8×8 block frequency patterns, the same basis JPEG uses. A mark in mid frequencies survives compression better.
- **DWT (Discrete Wavelet Transform):** an approximation band plus detail bands. Robust to resizing and noise.
- **SVD (Singular Value Decomposition):** singular values barely change under small edits like noise or brightness changes. DWT-DCT-SVD stacks all three.
- **Mid-frequency rationale:** low frequencies make the mark visible, high frequencies are discarded by JPEG, and mid frequencies balance the two.
- **Learning-based:** an encoder network hides the message and a decoder reads it. It is trained on attacked images so it learns to survive them.

### Pipeline (5 steps)
1. **Dataset:** a few hundred 512×512 images generated with Stable Diffusion 2.1 through Hugging Face Diffusers, plus real photos from the public COCO dataset to measure false positives.
2. **Embed:** the same payload (an image ID derived from the generation record) is embedded in every image with every method.
3. **Attack:** every watermarked image goes through the same attack suite in Python (OpenCV, Pillow): JPEG at several quality levels, resize, crop, rotation, Gaussian noise, blur, brightness/contrast change, and screenshot-style re-capture.
4. **Decode and measure:** recover the payload and record the metrics below.
5. **Verification pipeline (optional, confirm with the team):** a standalone generate → watermark → verify demo using the best method, with a pHash-based record lookup instead of an exact SHA-256 match, reporting which attacks an image survived.

### Metrics
- **Invisibility:** PSNR (dB, higher is better; above ~38 dB looks identical) and SSIM (0–1, closer to 1 is better).
- **Robustness:** bit accuracy (% of payload bits recovered after an attack; 100% is perfect, ~50% is random guessing) and detection rate.
- **False-positive rate** on real COCO photos (wrongly saying "AI-generated" for a real photo).
- **Capacity** in bits; **embed and detect time**.

### Tools
Python, PyTorch, Hugging Face Diffusers, OpenCV, Pillow, PyWavelets, scikit-image, imagehash (pHash). Flask/React only if a demo UI is built.

### Hardware constraint
Low-VRAM, student-grade GPU. This is part of the research setting.

---

## 5. Objectives (rewritten without Mark AI)

- **O1:** Build the attack suite and measure how fragile the LSB baseline is under common edits.
- **O2:** Implement DCT, DWT and DWT-DCT-SVD watermarking and integrate a pretrained learning-based watermark (HiDDeN or Stable Signature).
- **O3:** Run the common benchmark (same images, payload, attacks and metrics) and rank the methods on the invisibility, robustness, capacity and speed trade-off.
- **O4:** Replace exact SHA-256 matching with perceptual-hash (pHash) matching so edited copies can still be linked to their provenance record.
- **O5:** Recommend the best method and demonstrate it in a standalone generate → watermark → verify pipeline (the demo is optional; confirm with the team).

---

## 6. How to rewrite Mark AI-dependent content from the references

| Reference says | Write instead |
|---|---|
| "MarkAI, our earlier project…" / "we found a weakness in our own system" | Present the general problem: LSB and metadata-based provenance break after one JPEG save, resize, crop or screenshot |
| "the current MarkAI watermark" | "the LSB baseline" |
| "existing MarkAI backend (Flask, SD 2.1)" | "Stable Diffusion 2.1 via Hugging Face Diffusers, 512×512" |
| "integrate the best method into MarkAI" / "upgraded MarkAI" | "recommend the best method; demonstrate it in a standalone verification pipeline" |
| "replace the LSB layer in MarkAI; React verify page" | "a verification step that reports which attacks the image survived" (generic) |
| Simulated blockchain / JSON ledger; "real distributed ledger" as future work | Drop it completely |
| README "spread-spectrum" vs. code LSB "trap" Q&A | Drop it completely |
| "Gourish built the original MarkAI" | Gourish: Stable Diffusion pipeline, learning-based methods, system integration |

Future-work items that are still valid: watermarking inside the diffusion process itself, C2PA content-credentials integration, and stronger defences against regeneration attacks and deliberate removal.

---

## 7. Literature review (6 papers) and research gap

| Paper | What it does | What it leaves out (what we address) |
|---|---|---|
| Cox et al. (1997) | Spread-spectrum watermark in perceptually significant frequency components | Hand-designed; never tested on modern AI images |
| HiDDeN, Zhu et al. (2018) | Encoder-decoder network trained with differentiable noise layers | Needs training; weaker on strong JPEG; not compared against tuned classic methods |
| StegaStamp, Tancik et al. (2020) | Learned mark that survives printing and re-photographing | Visible artefacts at high payloads |
| Stable Signature, Fernandez et al. (2023) | Fine-tunes the latent diffusion decoder so every output is marked | Tied to one model; costly fine-tuning; needs a strong GPU |
| Tree-Ring, Wen et al. (2023) | Pattern in the Fourier space of the initial noise | Only yes/no detection; carries no message or image ID |
| WAVES, An et al. (2024) | Benchmark of watermark robustness | Shows most methods fail regeneration attacks; focuses on big learned methods, not low-cost classic ones |

**Common gaps:** the invisibility vs. robustness trade-off, high training cost for learned methods, and little evaluation on low-VRAM hardware.

**Research gap (state this verbatim on slides):** No fair, side-by-side comparison of classic and learned watermarks on Stable Diffusion images, on low-VRAM student hardware.

**Novelty:**
1. A fair side-by-side benchmark: classic and learned methods with the same images, payload, attacks and metrics.
2. Evaluation on AI-generated (Stable Diffusion) images instead of classic natural test images such as Lena.
3. A perceptual-hash (pHash) record lookup so edited copies still match their provenance record.
4. Practical focus on low-cost methods and student-grade hardware, with an end-to-end verification demo.

### References (IEEE style; use exactly these)
1. I. J. Cox, J. Kilian, F. T. Leighton and T. Shamoon, "Secure Spread Spectrum Watermarking for Multimedia," *IEEE Transactions on Image Processing*, vol. 6, no. 12, pp. 1673–1687, 1997.
2. J. Zhu, R. Kaplan, J. Johnson and L. Fei-Fei, "HiDDeN: Hiding Data With Deep Networks," in *Proc. European Conference on Computer Vision (ECCV)*, 2018.
3. M. Tancik, B. Mildenhall and R. Ng, "StegaStamp: Invisible Hyperlinks in Physical Photographs," in *Proc. IEEE/CVF Conference on Computer Vision and Pattern Recognition (CVPR)*, 2020.
4. P. Fernandez, G. Couairon, H. Jégou, M. Douze and T. Furon, "The Stable Signature: Rooting Watermarks in Latent Diffusion Models," in *Proc. IEEE/CVF International Conference on Computer Vision (ICCV)*, 2023.
5. Y. Wen, J. Kirchenbauer, J. Geiping and T. Goldstein, "Tree-Ring Watermarks: Fingerprints for Diffusion Images that are Invisible and Robust," in *Advances in Neural Information Processing Systems (NeurIPS)*, 2023.
6. B. An et al., "WAVES: Benchmarking the Robustness of Image Watermarks," in *Proc. International Conference on Machine Learning (ICML)*, 2024.

(The arXiv links in the prep notes were added from memory and never checked. Verify any link before using it.)

---

## 8. Expected outcomes (hypotheses, NOT measured results)

- LSB fails almost every attack.
- DCT/DWT survive moderate JPEG compression and noise with PSNR above ~38 dB.
- Learning-based methods are the most robust, but the slowest and most expensive to run.
- Heavy cropping, regeneration attacks (passing the image through another AI model) and deliberate removal stay hard for every method, as WAVES shows. These will be reported honestly as limits.
- Deliverables: a reproducible benchmark, a trade-off analysis (invisibility vs. robustness vs. capacity), a recommended method, and a research paper.

---

## 9. Team roles

| Member | Main area | Contribution |
|---|---|---|
| Gourish Mokashi | System and learning-based methods | Stable Diffusion generation pipeline, learning-based watermark, pHash matching and final system integration |
| Girija | Transform-domain methods and literature | DCT, DWT, DWT-DCT-SVD embedding; literature review; presenting and documentation |
| Aaryan Gurav | Attack suite and evaluation | Attack scripts (JPEG, resize, crop, noise, blur, etc.), metric code (PSNR, SSIM, bit accuracy), results tables and graphs |

All three share the dataset, the paper writing and weekly reviews with the guide. Code lives in one shared GitHub repository.

---

## 10. Progress

**Phase 1 (done):**
- Topic and title finalised; guide consent signed by Dr. Nikhath Tabassum.
- Analysed why LSB watermarks and PNG metadata are lost on re-save, resize and screenshot.
- Literature review of 6 key papers (Cox 1997 → WAVES 2024); research gap identified.
- Defined 5 objectives, the attack suite, metrics and tools.
- Wrote the synopsis and the Phase 1 presentation (11 slides, presented by Girija; Gourish and Aaryan joined online).

**Next (Phase 2 onwards):**
1. Build the test dataset (SD 2.1 images + COCO photos).
2. Code the attack suite and measure LSB failure (O1).
3. Implement DCT, DWT, DWT-DCT-SVD and a pretrained learning-based watermark (O2).
4. Run the benchmark and rank the methods (O3).
5. Add pHash matching (O4) and build the verification demo / recommendation (O5).
6. Write the research paper.

**Known fixes for existing material:** the synopsis/deck title slide has "Team No" blank, the guide's Designation is blank in the synopsis form (should be "Assistant Professor"), the old title must be replaced with the new one, and slide numbers repeat in the Phase 1 deck (slides 5, 6, 7 all show "5").

---

## 11. Rules for any output

1. **No Mark AI**, ever (Section 1).
2. **Use the new title** exactly as written in Section 2.
3. **Never present expected results as measured data.** No experiments have been run yet. Label any results table "expected / hypothesis based on literature" until real numbers exist. Never invent numbers.
4. Do not invent a Team No, Team Name, references or citations. Use the 6 core references above plus any research papers the team adds to `references/papers/` (see Section 13). Never cite a paper that is not in one of those two places.
5. Use "we" for the team. Keep the language simple and clear, suitable for a 5th-semester ECE presentation and review panel.
6. Spell out acronyms on first use: LSB, DCT, DWT, SVD, PSNR, SSIM, pHash.
7. Do not include student phone numbers.
8. Ask what to produce if it is unclear (synopsis, slides, report, code, paper, Q&A prep, etc.). More reference files may be added to `references/` later. Read any new ones, applying the same rules.

---

## 12. Reference files (in `references/`)

Folder layout:
```
references/
├── Presentation_Prep_Notes.pdf
├── Synopsis_RBP.pdf
└── papers/            ← research papers added by the team (see Section 13)
    └── PAPER_NOTES.md ← running notes, maintained by you
```

- `Presentation_Prep_Notes.pdf`: Phase 1 presentation prep notes (11 pages): intro, background, problem, approach, innovation, literature table, team split, progress, story hook, 20 panel Q&A answers and presenting tips. **Contains Mark AI content; rewrite it per Section 6.** It also uses the old title.
- `Synopsis_RBP.pdf`: guide consent letter (page 1), synopsis form (page 2), and the synopsis text: Abstract, Introduction, Objectives, Literature Review, Methodology, Expected Outcome, References. **Contains Mark AI content and the old title; rewrite per Sections 2 and 6.**

Section 7 is the reference text for the literature and citations. Where a reference file conflicts with this document, **this document wins**.

---

## 13. Additional research papers (being added by the team)

The team will keep adding research papers (PDFs) to **`references/papers/`**. The 6 papers in Section 7 are the core set; the new ones extend the literature review.

For every paper you find in `references/papers/`:
1. **Read it fully** before using it. Take the title, authors, venue and year from the paper itself, never from memory.
2. **Add it to the literature review** with the same three columns as Section 7: *Paper / What it does / What it leaves out (what we address)*. Place it in the right family: spatial, transform-domain (DCT/DWT/SVD), learning-based, diffusion-specific, or benchmark/attack.
3. **Add it to the reference list** in IEEE style, numbered after the existing 6 (7, 8, 9, …). Keep the numbering consistent across every document.
4. **Check how it affects the research gap and novelty** (Section 7). If a new paper already does part of what we claim as new (e.g., a fair classic vs. learned comparison on diffusion images, or low-VRAM evaluation), **flag it to the team** and suggest how to narrow or reword the gap. Do not silently keep a claim the literature contradicts.
5. **Use it for methods and numbers:** if a paper gives embedding parameters, attack settings or reported PSNR/bit-accuracy values, note them as *reported by that paper* (with citation). They are useful for designing our experiments and setting expectations, but they are never our measured results.
6. Keep a running file **`references/papers/PAPER_NOTES.md`** with one short entry per paper (citation, 3–5 line summary, relevance to our project, which section of our work it supports). Update it whenever papers are added.
7. If a paper is unreadable (scanned or image-only), or its metadata is unclear, ask the team instead of guessing.
8. The Mark AI rule (Section 1) still applies to everything derived from these papers.
