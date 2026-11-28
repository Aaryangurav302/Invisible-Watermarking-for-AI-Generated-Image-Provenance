# Paper text. Executed by build_paper.py (uses B, H1, H2, BUL, EQ, TABLE, FLOW, body, P).
TITLE = ('Invisible Watermarking for AI-Generated Image Provenance: A Comparative Evaluation of '
         'Spatial, Transform-Domain, and Learning-Based Methods')

AFF = ['<i>School of Electronics and Communication Engineering</i>', '<i>REVA University</i>',
       'Bangalore, India', '[email address or ORCID]']
AUTHORS = [('Aaryan Gurav', AFF), ('Girija', AFF), ('Gourish Mokashi', AFF), ('Dr. Nikhath Tabassum', AFF)]

ABSTRACT = (
    'Diffusion models such as Stable Diffusion can produce photorealistic images in seconds, which makes fake news '
    'photos, fabricated evidence and copyright misuse easy. An invisible watermark can mark such an image as '
    'AI-generated, but it proves provenance only if it survives the edits that images undergo online. Simple '
    'spatial-domain marks based on the least significant bit (LSB), and provenance records kept in file metadata, '
    'are lost after a single JPEG save, resize, crop or screenshot, so an AI-generated image can then pass as real. '
    'This paper presents a comparative evaluation of five invisible watermarking methods from three '
    'families: an LSB spatial baseline; transform-domain methods based on the discrete cosine transform (DCT), the '
    'discrete wavelet transform (DWT) and a hybrid DWT-DCT-singular value decomposition (SVD) scheme; and a '
    'pretrained learning-based watermark. Every method embeds the same image-ID payload into the same Stable '
    'Diffusion 3.5 images and faces the same suite of everyday attacks. Invisibility is measured with the peak '
    'signal-to-noise ratio (PSNR) and the structural similarity index (SSIM); robustness with bit accuracy, detection '
    'rate and the false-positive rate on unwatermarked images; and cost with capacity and embedding and detection time on '
    'low-VRAM, student-grade hardware. We also replace exact SHA-256 matching with a perceptual hash (pHash) so that '
    'edited copies can still be linked to their provenance record. In a 20-image pilot at an equal PSNR of 38 dB and '
    'a common 30-bit payload, LSB is erased by every edit that recomputes pixels. The blind DCT and DWT methods keep '
    '100% bit accuracy after JPEG down to quality 30, resizing, noise and blur, but fall to chance after cropping with '
    'rescaling and after rotation. The pretrained HiDDeN watermark is the only method that survives cropping and '
    'rotation (78–83% bit accuracy), but it is weaker under JPEG and 20 to 60 times slower. No method survives '
    'screenshot-style re-capture. pHash links every mildly edited copy to its record, while SHA-256 matching fails '
    'after any edit.')

KEYWORDS = ('invisible watermarking, AI-generated images, image provenance, discrete cosine transform, discrete '
            'wavelet transform, singular value decomposition, perceptual hashing, Stable Diffusion')

# ------------------------------------------------------------------ I
H1('Introduction')
B('Text-to-image diffusion models now generate photorealistic pictures from a short text prompt. Latent diffusion '
  'models run the diffusion process in the compressed latent space of a pretrained autoencoder, which greatly reduces '
  'the computation needed for training and sampling [17]. Open models built on this idea, such as Stable Diffusion, '
  'therefore run on ordinary consumer hardware. The same accessibility makes it easy to produce fake news photos, '
  'fabricated evidence and copyright-infringing content.')
B('One response is passive detection, in which a classifier learns to tell generated images from real ones. Such '
  'detectors can generalize surprisingly well across generators [22], but their accuracy drops significantly when '
  'images are resized and compressed, as social networks routinely do [23]. Detectors also face fundamental '
  'robustness limits [21]. Watermarking is the active alternative: the generator hides a signal in every image at '
  'creation time, so verification does not depend on guessing from visual artefacts. Labelling AI content is also '
  'becoming a requirement, and large providers have deployed invisible watermarks. SynthID-Image, for example, has '
  'been used to watermark over ten billion images and video frames [19]. The same report notes that watermarking '
  'alone does not solve the provenance problem and must sit inside a wider ecosystem that includes C2PA content '
  'credentials [19].')
B('A watermark proves provenance only if it survives the edits that images go through after they are published. '
  'Least significant bit (LSB) marks hide data in the lowest bit of each pixel. JPEG re-quantization, resizing and '
  'screenshot resampling recompute every pixel and rewrite those bits, and metadata stored next to the pixels is '
  'stripped by most re-saves and uploads. A weak watermark is worse than none, because a fake image whose mark has '
  'been erased receives a clean “not AI-generated” verdict. A second weakness lies in the provenance record itself. '
  'An exact cryptographic hash such as SHA-256 changes completely when a single pixel changes, so an edited copy can '
  'never be matched to the record of the image it came from.')
B('This paper therefore asks one research question: which invisible watermarking technique best survives real-world '
  'edits while keeping the image visually unchanged? We answer it with a controlled benchmark, run here as a '
  '20-image pilot, and make four contributions:')
BUL('A fair, side-by-side protocol in which classic and learned watermarks use the same images, the same payload, '
    'the same attacks and the same metrics.')
BUL('Evaluation on AI-generated Stable Diffusion images instead of classic natural test images, with the '
    'unwatermarked copies used to measure false positives.')
BUL('A perceptual-hash (pHash) record lookup, so that an edited copy can still be linked to its provenance record.')
BUL('A practical focus on low-cost methods and low-VRAM, student-grade hardware, reported with embedding and '
    'detection times, and an optional generate, watermark and verify demonstration.')
B('Section II reviews related work and states the research gap. Section III describes the five methods. Section IV '
  'gives the evaluation methodology. Section V states our hypotheses and tests them with the pilot results. '
  'Section VI discusses limitations, and Section VII concludes.')

# ------------------------------------------------------------------ II
H1('Related Work')
H2('Spatial-Domain Hiding and Its Weaknesses')
B('Information-hiding systems balance three competing properties: capacity, security and robustness [7]. Watermarking '
  'puts robustness first, while steganography puts capacity and secrecy first, and its hidden data is often destroyed '
  'by trivial modifications [7]. LSB embedding is the simplest spatial method. Westfeld and Pfitzmann showed that the '
  'least significant bits of real images are not uncorrelated noise. Overwriting them leaves traces that visual and '
  'statistical attacks can detect [8]. Fridrich <i>et al.</i> estimated the length of an LSB message with RS '
  'steganalysis and determined an upper bound of 0.005 bits per pixel for safe LSB embedding [9]. These works '
  'concern detectability, but they also show that LSB embedding sits in the most fragile part of the signal. The '
  'spread-spectrum watermarking patent of Cox <i>et al.</i> likewise notes that marks placed in least significant '
  'bits are easily destroyed [10].')
H2('Transform-Domain Watermarking')
B('Cox <i>et al.</i> proposed inserting a spread-spectrum watermark into the perceptually significant frequency '
  'components of an image [1], [10]. A mark placed there survives compression and common signal processing, '
  'because any attack that removes it must also damage the image. Later transform-domain schemes use the DCT, the DWT '
  'and the SVD. The DWT-DCT and DWT-DCT-SVD combinations now serve as standard classic baselines in work on '
  'watermarking diffusion images [5], [21], and WAVES also evaluates DWT-DCT [6]. Classic DCT and DWT schemes are, '
  'however, typically not robust to geometric operations such as cropping and scaling [15].')
H2('Learning-Based Watermarking')
B('HiDDeN trains an encoder and a decoder jointly with differentiable noise layers between them, so the network '
  'learns to survive blurring, dropout, cropping and approximated JPEG compression [2]. Its experiments embed a '
  '30-bit message in 128×128 images [2]. MBRS trains with mini-batches that mix real JPEG, simulated JPEG and no '
  'distortion. It reports a bit error rate below 0.01% after JPEG at quality 50, with a PSNR above 36 dB [16]. '
  'StegaStamp encodes a 100-bit string, of which 56 bits remain after BCH error correction, and survives printing '
  'and re-photographing [3]. The authors note that the encoder residual is sometimes perceptible in large '
  'low-frequency regions [3]. RivaGAN uses attention to embed 32 bits in video frames with an average PSNR of about '
  '42 dB [15]. SynthID-O, an external variant of SynthID-Image, encodes 136-bit payloads in 512×512 images [19].')
H2('Watermarks Built into Diffusion Models')
B('Stable Signature fine-tunes the latent decoder of a latent diffusion model so that every generated image carries a '
  '48-bit signature [4]. The authors report a PSNR of around 30 dB and an SSIM of around 0.9 against the unwatermarked '
  'model. They also report a bit accuracy of 0.99 without attack and 0.95 after a crop that keeps 10% of the image '
  '[4]. Tree-Ring embeds a pattern in the Fourier space of the initial noise vector. It detects the pattern by '
  'inverting the sampling process, which only the model owner can do, and the number of distinct keys it can '
  'support is still unclear [5]. Gaussian Shading maps the watermark onto latent representations that follow the '
  'standard Gaussian distribution. It is training-free, does not reduce image quality and carries 256 bits [18]. '
  'Methods of this kind are tied to a particular model or sampler and need the generator itself, so they cannot be '
  'applied after generation to an arbitrary image.')
H2('Attacks and Benchmarks')
B('Petitcolas <i>et al.</i> showed with StirMark that small, almost unnoticeable resampling distortions defeat many '
  'marking schemes that survive each basic manipulation on its own [11]. They later argued that robustness claims '
  'cannot be compared because the criteria and test images differ between papers, and proposed a benchmark built on '
  'a common set of attacks [12]. WAVES standardizes this for modern watermarks [6]. It finds that Tree-Ring is not '
  'robust to regeneration attacks, that Stable Signature is vulnerable to almost all of them, and that StegaStamp is '
  'only mildly affected [6]. It also finds DWT-DCT highly susceptible to regeneration and to most distortion attacks '
  '[6]. WAVES further notes that bit accuracy alone hides how errors are distributed, and it recommends reporting the '
  'true-positive rate at a low false-positive rate [6]. Zhao <i>et al.</i> prove that regeneration attacks remove '
  'pixel-level invisible watermarks, and their attack removes 98% of RivaGAN watermarks while keeping the PSNR above '
  '30 dB [20]. Saberi <i>et al.</i> derive a trade-off between evasion and spoofing errors for low-perturbation '
  'watermarks under diffusion purification, and they show that real images can be spoofed into being detected as '
  'watermarked [21].')
B('For provenance records, Zauner benchmarked perceptual image hash functions. Their bit error rate is close to zero '
  'for perceptually equal images and about 0.5 for different images, and the DCT-based hash was the second most '
  'discriminative of the four functions tested [14]. Image quality in this study is measured with PSNR and SSIM. '
  'SSIM compares luminance, contrast and structure instead of pixel error alone [13]. Table I summarizes the work '
  'most relevant to this study.')
TABLE('Summary of Related Work', [50, 96, 97],
      ['Paper', 'What it does', 'What it leaves out (what we address)'],
      [['Cox <i>et al.</i> [1]', 'Spread-spectrum mark in perceptually significant frequency components',
        'Hand-designed; not tested on modern AI images'],
       ['HiDDeN [2]', 'Encoder–decoder trained with differentiable noise layers',
        'Needs training; weaker on strong JPEG; not compared with tuned classic methods'],
       ['StegaStamp [3]', 'Learned mark that survives printing and re-photographing',
        'Visible artefacts at high payloads'],
       ['Stable Signature [4]', 'Fine-tunes the latent decoder so every output is marked',
        'Tied to one model; costly fine-tuning; needs a strong GPU'],
       ['Tree-Ring [5]', 'Pattern in the Fourier space of the initial noise',
        'Only yes/no detection; carries no image ID'],
       ['WAVES [6]', 'Standardized robustness benchmark, including regeneration attacks',
        'Focuses on large learned methods, not low-cost classic ones'],
       ['MBRS [16]', 'Real and simulated JPEG mixed during training',
        'Training needed; vulnerable to resized crop, blur and rotation [6]'],
       ['Gaussian Shading [18]', 'Training-free latent watermark with 256-bit capacity',
        'Needs the generator and its inversion; not post-hoc'],
       ['Zhao <i>et al.</i> [20]', 'Regeneration attack that removes pixel-level marks',
        'Attack study; no low-cost method comparison'],
       ['Saberi <i>et al.</i> [21]', 'Limits of watermark and classifier detectors; spoofing',
        'Studies detection limits, not ID recovery after everyday edits']])
H2('Research Gap')
B('Earlier work has already compared some classic and learned watermarks on diffusion images. Tree-Ring [5] and '
  'Saberi <i>et al.</i> [21] report DWT-DCT and DWT-DCT-SVD next to RivaGAN, StegaStamp and Tree-Ring, and WAVES [6] '
  'adds DWT-DCT and MBRS. These comparisons use the classic methods as detection baselines, concentrate on '
  'regeneration and adversarial attacks, and run on research-grade hardware. Four shortcomings remain:')
BUL('<i>Access and cost:</i> the most robust schemes need fine-tuning, require access to the generative model, or are '
    'proprietary, as with Stable Signature [4], Gaussian Shading [18] and SynthID [19].')
BUL('<i>Narrow attack coverage:</i> many methods are tuned for one edit, such as JPEG compression, and are not judged '
    'on one full attack suite with PSNR, SSIM and bit accuracy.')
BUL('<i>Fragile record lookup:</i> exact hash and metadata lookups fail on any edited copy, and a perceptual hash is '
    'rarely paired with a watermark in one pipeline.')
BUL('<i>Hardware:</i> no comparison is built to run on low-VRAM student hardware, so results are hard to repeat for '
    'a project such as ours.')
B('We therefore state the gap more '
  'narrowly: <i>no study gives a fair, side-by-side comparison of an LSB baseline, transform-domain methods and a '
  'pretrained learned watermark that recover the same multi-bit image ID from Stable Diffusion images after everyday '
  'edits, including screenshot-style re-capture, link edited copies to their provenance record, and run on low-VRAM '
  'student hardware.</i>')

# ------------------------------------------------------------------ III
H1('Watermarking Methods Under Study')
B('All five methods are blind: the verifier receives only the suspect image and a secret key, never the original. '
  'Each method embeds the same <i>L</i>-bit payload <b>m</b> = (<i>m</i><sub>1</sub>, …, <i>m</i><sub><i>L</i></sub>) '
  'derived from the generation record of the image. We take the first <i>L</i> = 30 bits of the SHA-256 digest of '
  'the secret key joined with the record text, so the payload is an image ID that the verifier can rebuild from the '
  'record.')
H2('Spatial Baseline: LSB')
B('For a key-selected sequence of pixel values <i>x</i><sub><i>i</i></sub> in the range 0 to 255, the LSB method '
  'replaces the lowest bit with a payload bit:')
EQ('<i>x′</i><sub><i>i</i></sub> = 2⌊<i>x</i><sub><i>i</i></sub> / 2⌋ + <i>m</i><sub><i>i</i></sub>', 1)
B('The change is at most one grey level (for example 200 becomes 201), so the mark is invisible. Any operation that '
  'recomputes pixel values, such as JPEG, resizing or a screenshot, overwrites it, which makes LSB the reference for '
  'fragility in this study. Fig. 1 shows the embedding step and a worked example.')
FIG(IMG + r'\LSB watermark embedding with binary example.png',
    'LSB embedding: (a) the least significant bit of a selected 8-bit value is replaced by a payload bit; '
    '(b) example in which 200 becomes 201.')
H2('DCT Domain')
B('The luminance channel is split into 8×8 blocks and each block is transformed with the two-dimensional DCT, the '
  'same basis that JPEG uses. Payload bits are placed in mid-frequency coefficients. Low frequencies carry most of the '
  'image energy, so changing them makes the mark visible. JPEG discards high frequencies, so a mark placed there is '
  'lost. Mid frequencies balance the two. For additive spread-spectrum embedding we follow Cox <i>et al.</i> [1], '
  '[10]:')
EQ('<i>v′</i><sub><i>i</i></sub> = <i>v</i><sub><i>i</i></sub> (1 + <i>α w</i><sub><i>i</i></sub>)', 2)
B('where <i>v</i><sub><i>i</i></sub> are the selected coefficients, <i>w</i><sub><i>i</i></sub> is a key-dependent '
  'pseudo-random sequence modulated by the payload, and <i>α</i> sets the embedding strength. We use the 11 '
  'coefficients with <i>u</i> + <i>v</i> = 4 or 5 in each block. Each payload bit <i>m</i><sub><i>k</i></sub> is '
  'mapped to a sign <i>s</i><sub><i>k</i></sub> = ±1 and spread over about 1500 key-selected coefficients, with '
  '<i>w</i><sub><i>i</i></sub> = <i>p</i><sub><i>i</i></sub><i>s</i><sub><i>k</i></sub>, where '
  '<i>p</i><sub><i>i</i></sub> is a key-dependent ±1 sequence. Because (2) scales the magnitude, '
  '|<i>v′</i><sub><i>i</i></sub>| = |<i>v</i><sub><i>i</i></sub>|(1 + <i>α p</i><sub><i>i</i></sub><i>s</i><sub><i>k</i></sub>), '
  'the blind decoder takes the sign of Σ|<i>v′</i><sub><i>i</i></sub>|<i>p</i><sub><i>i</i></sub> over the '
  'coefficients of bit <i>k</i>. The image term in this sum has zero mean and grows only with the square root of the '
  'number of coefficients, while the watermark term grows linearly. Fig. 2 shows the three '
  'steps: block DCT, embedding in the selected mid-frequency coefficients, and reconstruction by the inverse DCT.')
FIG(IMG + r'\Block-DCT watermark embedding schematic.png',
    'Block-DCT embedding: 8×8 blocks of the luminance channel are transformed, selected mid-frequency coefficients are '
    'modified with (2), and the image is rebuilt with the inverse DCT.')
H2('DWT Domain')
B('A two-level DWT splits the image into an approximation band (LL) and detail bands (LH, HL and HH); the second '
  'level decomposes LL<sub>1</sub> only. We embed in the detail bands of the second level (LH<sub>2</sub>, '
  'HL<sub>2</sub> and HH<sub>2</sub>), which are less sensitive to resizing and additive noise than the '
  'full-resolution pixels and less visible than the approximation band. Fig. 3 illustrates this with an additive rule '
  '<i>c′</i><sub><i>i</i></sub> = <i>c</i><sub><i>i</i></sub> + <i>α w</i><sub><i>i</i></sub> on the selected '
  'coefficients <i>c</i><sub><i>i</i></sub>. We use the Haar wavelet and spread each bit over about 1600 '
  'coefficients with the same ±1 sequence as the DCT method. The blind decoder takes the sign of '
  'Σ<i>c′</i><sub><i>i</i></sub><i>p</i><sub><i>i</i></sub> = Σ<i>c</i><sub><i>i</i></sub><i>p</i><sub><i>i</i></sub> '
  '+ <i>α s</i><sub><i>k</i></sub><i>N</i><sub><i>k</i></sub> over the <i>N</i><sub><i>k</i></sub> coefficients of '
  'bit <i>k</i>.')
FIG(IMG + r'\Two-level DWT watermark embedding.png',
    'Two-level DWT embedding: the watermark is added to selected level-2 detail coefficients and the image is rebuilt '
    'with the inverse DWT.')
H2('Hybrid DWT-DCT-SVD')
B('The hybrid method takes a DWT sub-band, applies a block DCT and then decomposes each block as <b>A</b> = <b>U</b> '
  '<b>Σ</b> <b>V</b><sup>T</sup>. Singular values change very little under small edits such as noise or brightness '
  'changes. To keep extraction blind, one bit is written into the largest singular value <i>σ</i> of each block with '
  'a quantization step Δ:')
EQ('<i>σ′</i> = Δ⌊<i>σ</i> / Δ⌋ + (2<i>m</i><sub><i>i</i></sub> + 1) Δ / 4', 3)
B('The decoder reads <i>m̂</i><sub><i>i</i></sub> = 1 when (<i>σ</i> mod Δ) ≥ Δ/2. A larger Δ gives more robustness '
  'but less invisibility. We mark the LL band of a one-level Haar DWT with 4×4 DCT blocks. The 4096 blocks of a '
  '512×512 image give each of the 30 bits about 136 copies at key-selected positions, and the decoder takes a '
  'majority vote. Fig. 4 shows the complete hybrid chain and the two quantization points used for bits 0 and 1.')
FIG(IMG + r'\Hybrid DWT–DCT–SVD watermark embedding.png',
    'Hybrid DWT-DCT-SVD embedding: a DWT sub-band is split into DCT blocks, the largest singular value of each block '
    'is quantized with (3), and the image is rebuilt with the inverse DCT and DWT.')
H2('Learning-Based Watermark')
B('We integrate the pretrained HiDDeN model [2] as the learned watermark and do not train a network from scratch. '
  'Stable Signature [4] was also considered, but it works by fine-tuning the latent decoder of a specific latent '
  'diffusion model. Using it with Stable Diffusion 3.5 would require new fine-tuning, which conflicts with our '
  'no-training, low-VRAM setting. Being post-hoc, HiDDeN can watermark any image after generation. The pretrained '
  'model carries a fixed 30-bit message on 128×128 inputs [2], so we set the common payload length to <i>L</i> = 30 '
  'bits for all five methods. For our 512×512 images we apply the encoder to each of the 16 '
  '128×128 tiles with the same message and combine the decoded tiles by a majority vote on each bit. To set the '
  'visibility, the encoder residual is scaled as <i>x</i><sub>w</sub> = <i>x</i> + <i>s</i>(<i>E</i><sub><i>θ</i></sub>(<i>x</i>, <b>m</b>) − <i>x</i>), '
  'where <i>s</i> = 1 is the output of the network. We test two checkpoints of an open PyTorch implementation of '
  'HiDDeN, one trained with a combination of noise layers (HiDDeN-CN) and one trained with JPEG compression '
  '(HiDDeN-JC). Fig. 5 shows '
  'the pipeline: the frozen encoder <i>E</i><sub><i>θ</i></sub> embeds the message, the image is modified by an '
  'attack <i>T</i>, and the frozen decoder <i>D</i><sub><i>φ</i></sub> recovers the bits.')
FIG(IMG + r'\Pretrained HiDDeN watermarking pipeline.png',
    'Pretrained HiDDeN pipeline: a 30-bit message is embedded by the frozen encoder and read back by the frozen '
    'decoder after an image modification, with no additional training.')
H2('Detection Decision')
B('A method declares an image watermarked when at least <i>T</i> of the <i>L</i> decoded bits match the expected '
  'payload. For an unwatermarked image each bit matches with probability one half, so the theoretical '
  'false-positive rate is a binomial tail, as in [4]:')
EQ('FPR(<i>T</i>) = 2<sup>−<i>L</i></sup> Σ<sub><i>j</i>=<i>T</i></sub><sup><i>L</i></sup> C(<i>L</i>, <i>j</i>)', 4)
B('<i>T</i> is chosen for a target false-positive rate and then checked empirically on the unwatermarked images. '
  'For <i>L</i> = 30 and a target of 10<sup>−6</sup>, (4) gives <i>T</i> = 28, with a theoretical false-positive '
  'rate of 4.3×10<sup>−7</sup>.')

# ------------------------------------------------------------------ IV
H1('Evaluation Methodology')
B('Fig. 6 shows the five-step pipeline. Every step is implemented in Python, so the whole benchmark can be rerun from '
  'one shared code repository.')
FLOW([('1. Dataset', 'Stable Diffusion 3.5 images (512×512)'),
      ('2. Embed', 'Same image-ID payload with all five methods'),
      ('3. Attack', 'Common attack suite (Table II)'),
      ('4. Decode and measure', 'PSNR, SSIM, bit accuracy, TPR, FPR, time'),
      ('5. Verify', 'pHash record lookup; report which attacks the image survived')],
     'Proposed benchmark and verification pipeline.')
H2('Dataset')
B('We will generate a few hundred 512×512 images with Stable Diffusion 3.5 through the Hugging Face Diffusers '
  'library, using varied text prompts and fixed random seeds. To fit low-VRAM '
  'hardware we plan to use the Medium variant of the model, which needs less GPU memory than the Large variant. The unwatermarked '
  'copies of the same images form the negative set for measuring false positives. Testing on generated images matters because most classic watermarking '
  'results were obtained on natural test images such as Lena. The pilot reported in this paper uses 20 images of '
  'varied content (landscapes, animals, city and street scenes, interiors, portraits and hands); the full study will '
  'repeat the same protocol on the larger set.')
H2('Embedding and Fair Tuning')
B('Each image receives the same 30-bit payload with every method. To compare robustness at equal visibility, the '
  'strength of each method (<i>α</i> for DCT and DWT, Δ for the hybrid, and the residual scale <i>s</i> for HiDDeN) is '
  'tuned so that all methods reach the same mean PSNR. We use 38 dB, the level at which a watermarked image is '
  'generally indistinguishable from the original. The tuning is a bisection on a logarithmic scale that finds the '
  'largest strength whose mean PSNR over the 20 images is still at least 38 dB. LSB has no strength parameter, so '
  'it keeps its fixed change of one grey level. Table III lists the tuned values.')
H2('Attack Suite')
B('Every watermarked image passes through the 30 attack settings in Table II, implemented with OpenCV, Pillow and '
  'NumPy, plus the no-attack case. Every attack returns an image of the original 512×512 size, so that the '
  'fixed-grid decoders can read it. Crop is applied in two ways: the kept centre region is either scaled back to full '
  'size, as when a cropped image is re-posted, or left in place with the rest of the image set to black. The '
  'screenshot-style attack chains rescaling, a gamma change, a border crop and JPEG re-encoding to imitate capturing '
  'an image from a screen.')
TABLE('Attack Suite', [70, 120, 53],
      ['Attack', 'Parameters', 'Tool'],
      [['JPEG compression', 'Quality 90, 70, 50, 30', 'Pillow'],
       ['Resize', 'Scale 0.5, 0.75, 1.5, then restore to 512×512', 'OpenCV'],
       ['Crop', 'Keep 90%, 75%, 50% of the area (centre); resized back or kept in place', 'OpenCV'],
       ['Rotation', '±2°, ±5°, ±15° about the centre, reflected border', 'OpenCV'],
       ['Gaussian noise', 'σ = 5, 10, 15 grey levels (fixed seeds)', 'NumPy'],
       ['Gaussian blur', 'Kernel 3, 5, 7', 'OpenCV'],
       ['Brightness / contrast', 'Factor 0.7 and 1.3 each', 'Pillow'],
       ['Screenshot re-capture', 'Rescale 0.8 + gamma 1.1 + 2% border crop + JPEG Q = 85', 'OpenCV, Pillow']])
H2('Metrics')
B('Invisibility is measured with PSNR and SSIM between the original image <i>x</i> and the watermarked image '
  '<i>x′</i>:')
EQ('PSNR = 10 log<sub>10</sub> (255<sup>2</sup> / MSE)', 5)
EQ('SSIM = (2<i>μ</i><sub><i>x</i></sub><i>μ</i><sub><i>y</i></sub> + <i>C</i><sub>1</sub>)(2<i>σ</i><sub><i>xy</i></sub> + '
   '<i>C</i><sub>2</sub>) / <i>D</i>', 6)
B('with <i>D</i> = (<i>μ</i><sub><i>x</i></sub><sup>2</sup> + <i>μ</i><sub><i>y</i></sub><sup>2</sup> + '
  '<i>C</i><sub>1</sub>)(<i>σ</i><sub><i>x</i></sub><sup>2</sup> + <i>σ</i><sub><i>y</i></sub><sup>2</sup> + '
  '<i>C</i><sub>2</sub>), where MSE is the mean squared error, and SSIM uses local means <i>μ</i>, variances <i>σ</i><sup>2</sup>, the '
  'covariance <i>σ</i><sub><i>xy</i></sub> and small constants <i>C</i><sub>1</sub> and <i>C</i><sub>2</sub> [13]. '
  'A PSNR above about 38 dB and an SSIM close to 1 indicate no visible change. Robustness after each attack is '
  'measured with the bit accuracy:')
EQ('BA = 1 − (1/<i>L</i>) Σ<sub><i>i</i></sub> |<i>m</i><sub><i>i</i></sub> − <i>m̂</i><sub><i>i</i></sub>|', 7)
B('A bit accuracy of 100% is perfect recovery, while about 50% is no better than random guessing. Because bit '
  'accuracy alone can hide how errors are distributed [6], we also report the detection rate as the true-positive '
  'rate (TPR) at the threshold <i>T</i> = 28, and the false-positive rate on the unwatermarked images, where each '
  'image is tested against five different image IDs. Wrongly flagging '
  'an unmarked image as watermarked is especially harmful. Capacity in bits, embedding time and detection time complete '
  'the comparison.')
H2('Perceptual-Hash Provenance Lookup')
B('At generation time, the record of each image stores its payload and a 64-bit pHash <b>h</b> of the image. At '
  'verification time, the pHash <b>h′</b> of the suspect image is compared with the stored hashes using the '
  'normalized Hamming distance:')
EQ('<i>d</i>(<b>h</b>, <b>h′</b>) = (1/<i>k</i>) Σ<sub><i>i</i></sub> <i>h</i><sub><i>i</i></sub> ⊕ '
   '<i>h′</i><sub><i>i</i></sub>', 8)
B('A record matches when <i>d</i> ≤ <i>τ</i>. Perceptually equal images give <i>d</i> close to 0, and unrelated '
  'images give <i>d</i> close to 0.5 [14]. We choose <i>τ</i> from our own data, midway between the 95th '
  'percentile of the distances for mildly edited copies and the 5th percentile of the distances between unrelated '
  'images, which gives <i>τ</i> = 0.234 (15 of 64 bits). An exact SHA-256 lookup fails after any edit, so '
  'it serves as the reference. The optional verification demo combines the decoded payload and the pHash match, and '
  'reports which attacks the image survived.')
H2('Hardware and Tools')
B('The pilot runs on a student laptop with an AMD Ryzen 7 7435HS CPU and 24 GB of RAM, using the CPU build of '
  'PyTorch, so all embedding and detection times below are CPU times. The full study will add timing and memory '
  'figures on a low-VRAM, student-grade GPU. The software stack is Python 3.11, PyTorch, Hugging Face Diffusers, '
  'OpenCV, Pillow, PyWavelets, scikit-image and the imagehash library. Seeds, attack parameters and method settings '
  'are fixed in the code, and one script runs the whole benchmark.')

# ------------------------------------------------------------------ V
H1('Hypotheses and Pilot Results')
B('Before running any experiment, we stated five hypotheses drawn from the reviewed literature:')
BUL('<i>H1:</i> LSB fails almost every attack, with bit accuracy close to 50% after a single JPEG save, resize or '
    'screenshot.')
BUL('<i>H2:</i> DCT and DWT methods survive moderate JPEG compression and noise at a PSNR above about 38 dB, but '
    'remain weak against cropping and rotation, consistent with [15].')
BUL('<i>H3:</i> The learned method is the most robust overall but the slowest and most demanding on GPU memory. '
    'Published learned methods report high bit accuracy after JPEG and cropping [4], [16].')
BUL('<i>H4:</i> Heavy cropping, regeneration attacks and deliberate removal stay hard for every method, as WAVES '
    '[6] and [20], [21] show.')
BUL('<i>H5:</i> pHash matching links mildly edited copies to their records, where SHA-256 matching always fails.')
B('This section tests them with the pilot benchmark: 20 Stable Diffusion images, six watermark configurations (the '
  'two HiDDeN checkpoints are reported separately), 31 attack settings including no attack, and 3720 decoded '
  'images. All values are means over the 20 images. They come from a small pilot and will be updated with the '
  'full dataset.')

H2('Invisibility, Capacity and Cost')
B('Table III shows that the tuning places every tunable method at a mean PSNR of 38.0 dB. DWT sits slightly higher '
  '(38.5 dB) because its PSNR changes in steps once pixel values are rounded. The mean hides some spread: the '
  'multiplicative DCT rule changes textured images more than flat ones, so its per-image PSNR ranges from 34.2 to '
  '44.0 dB, while the hybrid stays within 37.8 to 38.2 dB. At the same PSNR, the additive DWT rule gives the lowest '
  'SSIM (0.962), because it changes flat and textured regions by the same amount. LSB changes at most one grey '
  'level and stays near 95 dB. All methods carry the same 30 bits. The classic methods embed in 11 to 25 ms and '
  'decode in under 15 ms on the CPU, while HiDDeN needs 300 to 390 ms to embed and 420 to 545 ms to decode, about '
  '20 to 60 times longer. No method produced a false positive in 100 trials on the unwatermarked images. This is '
  'consistent with the theoretical rate of 4.3×10<sup>−7</sup>, but 100 trials cannot confirm a rate that low.')
TABLE('Invisibility and Cost at Equal PSNR (Pilot, 20 Images)', [54, 38, 29, 27, 32, 32, 30],
      ['Method', 'Strength', 'PSNR (dB)', 'SSIM', 'Embed (ms)', 'Detect (ms)', 'FP'],
      [['LSB', '—', '95.4', '1.000', '24.8', '<0.1', '0/100'],
       ['DCT', '<i>α</i> = 0.369', '38.0', '0.986', '11.0', '4.4', '0/100'],
       ['DWT', '<i>α</i> = 7.33', '38.5', '0.962', '15.3', '6.8', '0/100'],
       ['DWT-DCT-SVD', 'Δ = 67.3', '38.0', '0.977', '21.9', '14.7', '0/100'],
       ['HiDDeN-CN', '<i>s</i> = 0.484', '38.0', '0.985', '392.3', '544.8', '0/100'],
       ['HiDDeN-JC', '<i>s</i> = 0.510', '38.0', '0.983', '299.0', '417.8', '0/100']],
      'L = 30 bits for every method. Times are medians on an AMD Ryzen 7 7435HS CPU. FP: false positives at '
      'T = 28 on the 20 unwatermarked images, each tested against five image IDs.')

H2('Robustness to Everyday Edits')
B('Table IV gives the bit accuracy after each attack, and Fig. 7 shows how it falls as four attacks get stronger. '
  'Three patterns stand out. First, LSB is erased by every edit that recomputes pixels, including JPEG at quality '
  '90 (47.7%). Its only partial survivals are upscaling by 1.5 (69.7%) and cropping in place, which leaves the '
  'remaining pixels untouched. Second, at the common payload all three transform methods keep 100% bit accuracy '
  'through JPEG down to quality 30, every resize, noise up to σ = 15 and blur up to a 5×5 kernel. Each bit is '
  'spread over about 1500 coefficients (DCT and DWT) or 136 blocks (hybrid), which averages the attack noise out. '
  'The same methods fall to about 50% once the image is cropped and rescaled or rotated by 5° or more, because '
  'their fixed block and wavelet grids lose alignment. The hybrid has a weakness of its own: a brightness or '
  'contrast change of 30% scales every singular value and moves it out of its quantization cell, so its bit '
  'accuracy drops to 49.7%, while DCT and DWT stay at 100%. Third, HiDDeN is the only method that survives the '
  'geometric attacks, with 77 to 87% after cropping and rescaling and 71 to 83% after rotation. It is, however, '
  'clearly weaker under JPEG and noise at 38 dB: HiDDeN-JC falls to 69.3% at quality 50, and HiDDeN-CN reads only '
  '87.3% of the bits even without an attack. No method survives the screenshot attack, whose best result is '
  '64.8% (HiDDeN-JC).')
TABLE('Bit Accuracy (%) After Each Attack (Pilot, 20 Images)', [68, 28, 28, 28, 31, 30, 30],
      ['Attack', 'LSB', 'DCT', 'DWT', 'Hybrid', 'HiD-CN', 'HiD-JC'],
      [['No attack', '100.0', '100.0', '100.0', '100.0', '87.3', '97.3'],
       ['JPEG Q = 90', '47.7', '100.0', '100.0', '100.0', '63.2', '81.2'],
       ['JPEG Q = 70', '51.0', '100.0', '100.0', '100.0', '56.2', '73.5'],
       ['JPEG Q = 50', '52.2', '100.0', '100.0', '100.0', '53.8', '69.3'],
       ['JPEG Q = 30', '48.8', '100.0', '100.0', '100.0', '52.7', '64.2'],
       ['Resize 0.5', '48.3', '100.0', '100.0', '100.0', '78.2', '89.7'],
       ['Resize 0.75', '51.7', '100.0', '100.0', '100.0', '82.7', '96.7'],
       ['Resize 1.5', '69.7', '100.0', '100.0', '100.0', '87.0', '97.3'],
       ['Crop 90% + resize', '51.5', '56.0', '46.7', '54.8', '85.2', '86.8'],
       ['Crop 75% + resize', '49.8', '50.8', '48.8', '52.3', '83.3', '85.3'],
       ['Crop 50% + resize', '49.8', '50.7', '52.8', '52.2', '78.2', '77.2'],
       ['Crop 50% in place', '76.0', '100.0', '100.0', '72.8', '83.5', '88.5'],
       ['Rotation ±2°', '46.8', '60.5', '50.3', '60.6', '83.2', '81.4'],
       ['Rotation ±5°', '50.5', '49.9', '49.3', '51.8', '81.2', '80.7'],
       ['Rotation ±15°', '52.2', '48.7', '51.4', '49.4', '70.7', '72.7'],
       ['Noise σ = 5', '45.8', '100.0', '100.0', '100.0', '81.0', '94.8'],
       ['Noise σ = 10', '51.0', '100.0', '100.0', '100.0', '67.5', '86.2'],
       ['Noise σ = 15', '49.0', '100.0', '100.0', '100.0', '60.3', '75.8'],
       ['Blur k = 3', '53.3', '100.0', '100.0', '100.0', '81.7', '94.3'],
       ['Blur k = 5', '53.8', '100.0', '100.0', '100.0', '77.5', '90.2'],
       ['Blur k = 7', '46.7', '98.3', '98.2', '100.0', '73.2', '82.7'],
       ['Brightness / contrast', '50.9', '100.0', '100.0', '49.7', '86.3', '96.5'],
       ['Screenshot', '44.7', '59.0', '50.8', '52.2', '56.2', '64.8'],
       ['<b>Mean (30 attacks)</b>', '<b>54.4</b>', '<b>84.4</b>', '<b>83.3</b>', '<b>76.9</b>', '<b>76.3</b>',
        '<b>84.9</b>']],
      '50% is random guessing. Hybrid = DWT-DCT-SVD; HiD = HiDDeN. Rotation rows average both directions, and the '
      'brightness / contrast row averages the four settings.')
FIG(r'D:\RBP\paper\build\figs\fig_ba_curves.png',
    'Bit accuracy against attack strength for (a) JPEG, (b) Gaussian noise, (c) crop with rescaling and (d) '
    'rotation. The dotted line marks 50% (random guessing). DCT, DWT and DWT-DCT-SVD overlap at 100% in (a) and (b).')
B('Bit accuracy well above 50% does not always mean the image ID is recovered. Table V gives the detection rate, '
  'the share of images in which at least 28 of the 30 bits are correct. The transform methods are detected in '
  'every image after JPEG, resizing and noise. HiDDeN keeps 77 to 87% bit accuracy after cropping, but only 7 to '
  '15% of those images reach the threshold, so its errors are spread over many bits rather than a few. After rotation at most 3% of the images are '
  'detected, and after screenshot re-capture none are.')
TABLE('Detection Rate (%) at T = 28 by Attack Group (Pilot, 20 Images)', [68, 28, 28, 28, 31, 30, 30],
      ['Attack group', 'LSB', 'DCT', 'DWT', 'Hybrid', 'HiD-CN', 'HiD-JC'],
      [['No attack', '100', '100', '100', '100', '30', '95'],
       ['JPEG', '0', '100', '100', '100', '0', '0'],
       ['Resize', '2', '100', '100', '100', '13', '77'],
       ['Crop + resize', '0', '0', '0', '0', '7', '15'],
       ['Crop in place', '57', '100', '100', '67', '20', '67'],
       ['Rotation', '0', '0', '0', '0', '2', '3'],
       ['Noise', '0', '100', '100', '100', '0', '32'],
       ['Blur', '0', '100', '98', '100', '3', '47'],
       ['Brightness / contrast', '0', '100', '100', '0', '26', '86'],
       ['Screenshot', '0', '0', '0', '0', '0', '0']],
      'Share of attacked images with at least 28 of 30 correct bits (theoretical false-positive rate 4.3×10<sup>−7</sup>).')

H2('Effect of the Fair Setting')
B('The fair setting changes the ranking. In an earlier run with the native settings of each script, the classic '
  'methods carried 280 to 448-bit text payloads and the methods ran at very different PSNRs (about 85 dB for LSB, '
  '48 to 49 dB for DCT and DWT, 45 dB for the hybrid and 32 dB for HiDDeN). In that run HiDDeN-JC led clearly, '
  'with a mean bit accuracy of 89.2% against 78.4% for DWT. With the same 30 bits and the same 38 dB, DCT rises '
  'from 74.6% to 84.4% and HiDDeN-JC falls to 84.9%. A comparison at unequal visibility or payload would therefore '
  'have favoured the learned method. We also compared the blind DCT and DWT decoders with informed decoders that '
  'use the original image. The blind decoders were as accurate or better on every attack that the methods '
  'survive (the two differ only by noise where both are at chance level), for example 98.3% against 82.5% for DCT '
  'after a 7×7 blur, because blur also changes the original coefficients that the informed decoder subtracts.')

H2('Provenance Lookup with pHash')
B('With <i>τ</i> = 0.234, pHash linked every mildly edited copy to its own record, and it also matched every copy '
  'after JPEG at any quality, resizing, noise, blur and brightness or contrast changes, as well as screenshot '
  're-capture (mean distance 0.069). It found no false matches among the 190 pairs of unrelated images. Matching '
  'weakens as more of the image is lost: recall is 69% after a 75% crop with rescaling and drops to 0% after a 50% '
  'crop and to at most 5% after a 15° rotation. The exact SHA-256 lookup matched only the unedited files and failed '
  'after every one of the 30 attacks.')

H2('Measured Trade-Off and Hypotheses')
B('Table VI replaces the trade-off that we expected from the literature with the measured ratings. Where the two '
  'differ, the expected rating is shown in brackets.')
TABLE('Measured Trade-Off (Expected Rating in Brackets Where Different)', [53, 47, 47, 47, 49],
      ['Method', 'JPEG', 'Resize', 'Crop', 'Cost'],
      [['LSB', 'Fails', 'Fails', 'Fails', 'Very low'],
       ['DCT', 'Good', 'Good (Medium)', 'Fails (Weak)', 'Very low (Low)'],
       ['DWT', 'Good (Medium)', 'Good', 'Fails (Weak)', 'Very low (Low)'],
       ['DWT-DCT-SVD', 'Good', 'Good', 'Fails (Weak)', 'Very low (Low)'],
       ['HiDDeN-CN', 'Fails (Good)', 'Medium (Good)', 'Medium', 'High'],
       ['HiDDeN-JC', 'Weak (Good)', 'Good (Medium)', 'Medium', 'High']],
      'Mean bit accuracy per group: Good ≥ 90%, Medium 75–90%, Weak 60–75%, Fails < 60%. Crop = crop with '
      'rescaling. Cost from embedding plus detection time. Invisibility is High (38 dB) for every method except LSB '
      '(Very high, as expected); HiDDeN was expected to be Medium to high.')
B('Against the five hypotheses, the pilot shows the following:')
BUL('<i>H1 – supported.</i> LSB stays between 44% and 54% after JPEG, noise, blur, brightness changes and the '
    'screenshot attack, and is detected after none of them.')
BUL('<i>H2 – supported, more strongly than expected.</i> DCT and DWT survive JPEG and noise completely at 38 dB, '
    'and also every resize. They fail cropping with rescaling and rotation, so the weakness is geometric '
    'alignment, not the crop itself: when the crop is kept in place, both stay at 100%.')
BUL('<i>H3 – partly supported.</i> HiDDeN-JC has the highest mean bit accuracy (84.9%), but only 0.5 points above '
    'DCT, and it is the slowest method by a factor of 20 to 60. It is the most robust method only for geometric '
    'edits and is weaker than every transform method under JPEG and noise. GPU memory was not measured in the CPU '
    'pilot.')
BUL('<i>H4 – partly supported.</i> A 50% crop with rescaling defeats every classic method (50 to 53%). HiDDeN keeps '
    '77 to 78% of the bits, but recovers the full ID in only 0 to 5% of the images. Regeneration attacks and '
    'deliberate removal were not tested.')
BUL('<i>H5 – supported.</i> pHash links all mildly edited copies with no false matches, while SHA-256 fails after '
    'every edit.')
B('For low-cost provenance of AI-generated images, the pilot therefore points to a blind transform-domain mark, '
  'with DCT ahead on mean bit accuracy and SSIM, paired with a pHash record lookup. It survives the re-encoding, '
  'resizing, filtering and tone changes that images commonly undergo, at about 15 ms per image on a CPU. Its open '
  'weakness is geometric change, which only the learned watermark partly survives.')

# ------------------------------------------------------------------ VI
H1('Limitations')
B('The results come from a 20-image pilot of one generator (Stable Diffusion 3.5), so they may not carry over to '
  'other generators or to a larger and more varied set. The false-positive test uses the unwatermarked copies of '
  'the same 20 images, and its 100 trials cannot confirm a false-positive rate as low as 10<sup>−6</sup>. The pilot '
  'ran on a CPU, so it reports CPU times and no GPU memory figures. The PSNR target fixes the mean, not every '
  'image: the per-image PSNR of DCT ranges from 34.2 to 44.0 dB. The pretrained HiDDeN model was trained on '
  '128×128 images [2], and applying it tile by tile to 512×512 images may reduce its robustness, especially under '
  'cropping and resizing, which shift the tile grid. Our two crop definitions give very different answers for the '
  'transform methods, so results depend on how a platform crops. Regeneration attacks, which provably remove '
  'pixel-level watermarks [20], and spoofing attacks [21] were not tested and remain known limits. Finally, a '
  'perceptual hash can link visually similar but unrelated images. We found no false match among 190 unrelated '
  'pairs, but a larger set is needed to measure this rate properly.')

# ------------------------------------------------------------------ VII
H1('Conclusion and Future Work')
B('This paper built a fair benchmark of spatial, transform-domain and learning-based invisible watermarks for the '
  'provenance of AI-generated images, in which every method shares the same images, payload, visibility, attacks '
  'and metrics, and ran it as a 20-image pilot on student hardware. LSB fails after a single re-save. At an equal '
  'PSNR of 38 dB and a common 30-bit payload, blind DCT and DWT spread-spectrum marks survive JPEG, resizing, noise '
  'and blur completely at a cost of a few milliseconds, while the pretrained HiDDeN watermark is the only method '
  'that partly survives cropping and rotation, at 20 to 60 times the cost. No method survives screenshot-style '
  're-capture. A pHash record lookup links every mildly edited copy to its record, where exact SHA-256 matching '
  'always fails. The ranking changed once visibility and payload were equalized, which shows that a fair protocol '
  'matters for this comparison.')
B('Next, we will run the benchmark on the full dataset and on a low-VRAM GPU, and add regeneration attacks. To '
  'close the geometric gap, we plan to add a synchronization template to the transform-domain marks or combine them '
  'with a learned decoder. Further work includes watermarking inside the diffusion process itself [4], [5], [18], '
  'integration with C2PA content credentials [19], and stronger defences against regeneration attacks and deliberate '
  'removal [20], [21].')

body.append(P('Heading5', 'References'))
REFS = [
 'I. J. Cox, J. Kilian, F. T. Leighton and T. Shamoon, “Secure spread spectrum watermarking for multimedia,” <i>IEEE Trans. Image Process.</i>, vol. 6, no. 12, pp. 1673–1687, 1997.',
 'J. Zhu, R. Kaplan, J. Johnson and L. Fei-Fei, “HiDDeN: Hiding data with deep networks,” in <i>Proc. European Conf. Computer Vision (ECCV)</i>, 2018.',
 'M. Tancik, B. Mildenhall and R. Ng, “StegaStamp: Invisible hyperlinks in physical photographs,” in <i>Proc. IEEE/CVF Conf. Computer Vision and Pattern Recognition (CVPR)</i>, 2020.',
 'P. Fernandez, G. Couairon, H. Jégou, M. Douze and T. Furon, “The Stable Signature: Rooting watermarks in latent diffusion models,” in <i>Proc. IEEE/CVF Int. Conf. Computer Vision (ICCV)</i>, 2023.',
 'Y. Wen, J. Kirchenbauer, J. Geiping and T. Goldstein, “Tree-Ring watermarks: Fingerprints for diffusion images that are invisible and robust,” in <i>Advances in Neural Information Processing Systems (NeurIPS)</i>, 2023.',
 'B. An <i>et al.</i>, “WAVES: Benchmarking the robustness of image watermarks,” in <i>Proc. Int. Conf. Machine Learning (ICML)</i>, 2024.',
 'N. Provos and P. Honeyman, “Hide and seek: An introduction to steganography,” <i>IEEE Security &amp; Privacy</i>, pp. 32–44, May/Jun. 2003.',
 'A. Westfeld and A. Pfitzmann, “Attacks on steganographic systems: Breaking the steganographic utilities EzStego, Jsteg, Steganos, and S-Tools—and some lessons learned,” [venue and year to be confirmed].',
 'J. Fridrich, M. Goljan and R. Du, “Reliable detection of LSB steganography in color and grayscale images,” [venue and year to be confirmed].',
 'I. J. Cox, J. J. Kilian and T. G. Shamoon, “Secure spread spectrum watermarking for multimedia data,” U.S. Patent 6 208 735 B1, Mar. 27, 2001.',
 'F. A. P. Petitcolas, R. J. Anderson and M. G. Kuhn, “Attacks on copyright marking systems,” in <i>Proc. 2nd Int. Workshop Information Hiding</i>, LNCS vol. 1525, Portland, OR, USA, 1998, pp. 218–238.',
 'F. A. P. Petitcolas and R. J. Anderson, “Evaluation of copyright marking systems,” in <i>Proc. IEEE Multimedia Systems</i>, vol. 1, Florence, Italy, 1999, pp. 574–579.',
 'Z. Wang, A. C. Bovik, H. R. Sheikh and E. P. Simoncelli, “Image quality assessment: From error visibility to structural similarity,” <i>IEEE Trans. Image Process.</i>, vol. 13, no. 4, pp. 600–612, Apr. 2004.',
 'C. Zauner, “Implementation and benchmarking of perceptual image hash functions,” Diploma thesis, Univ. of Applied Sciences Hagenberg, Austria, Jul. 2010.',
 'K. A. Zhang, L. Xu, A. Cuesta-Infante and K. Veeramachaneni, “Robust invisible video watermarking with attention,” arXiv:1909.01285, 2019.',
 'Z. Jia, H. Fang and W. Zhang, “MBRS: Enhancing robustness of DNN-based watermarking by mini-batch of real and simulated JPEG compression,” in <i>Proc. 29th ACM Int. Conf. Multimedia</i>, 2021.',
 'R. Rombach, A. Blattmann, D. Lorenz, P. Esser and B. Ommer, “High-resolution image synthesis with latent diffusion models,” in <i>Proc. IEEE/CVF Conf. Computer Vision and Pattern Recognition (CVPR)</i>, 2022, pp. 10684–10695.',
 'Z. Yang, K. Zeng, K. Chen, H. Fang, W. Zhang and N. Yu, “Gaussian Shading: Provable performance-lossless image watermarking for diffusion models,” in <i>Proc. IEEE/CVF Conf. Computer Vision and Pattern Recognition (CVPR)</i>, 2024.',
 'S. Gowal <i>et al.</i>, “SynthID-Image: Image watermarking at internet scale,” arXiv:2510.09263, 2025.',
 'X. Zhao <i>et al.</i>, “Invisible image watermarks are provably removable using generative AI,” in <i>Advances in Neural Information Processing Systems (NeurIPS)</i>, 2024.',
 'M. Saberi <i>et al.</i>, “Robustness of AI-image detectors: Fundamental limits and practical attacks,” in <i>Proc. Int. Conf. Learning Representations (ICLR)</i>, 2024.',
 'S.-Y. Wang, O. Wang, R. Zhang, A. Owens and A. A. Efros, “CNN-generated images are surprisingly easy to spot… for now,” in <i>Proc. IEEE/CVF Conf. Computer Vision and Pattern Recognition (CVPR)</i>, 2020.',
 'R. Corvi, D. Cozzolino, G. Zingarini, G. Poggi, K. Nagano and L. Verdoliva, “On the detection of synthetic images generated by diffusion models,” arXiv:2211.00680, 2022.',
]
for r in REFS:
    body.append(P('references', r.replace('&amp;', '&'), '<w:ind w:start="17.70pt" w:hanging="17.70pt"/>'))
