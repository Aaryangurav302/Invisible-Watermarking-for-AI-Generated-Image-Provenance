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
    'This paper presents the design of a comparative evaluation of five invisible watermarking methods from three '
    'families: an LSB spatial baseline; transform-domain methods based on the discrete cosine transform (DCT), the '
    'discrete wavelet transform (DWT) and a hybrid DWT-DCT-singular value decomposition (SVD) scheme; and a '
    'pretrained learning-based watermark. Every method embeds the same image-ID payload into the same Stable '
    'Diffusion 3.5 images and faces the same suite of everyday attacks. Invisibility is measured with the peak '
    'signal-to-noise ratio (PSNR) and the structural similarity index (SSIM); robustness with bit accuracy, detection '
    'rate and the false-positive rate on unwatermarked images; and cost with capacity and embedding and detection time on '
    'low-VRAM, student-grade hardware. We also replace exact SHA-256 matching with a perceptual hash (pHash) so that '
    'edited copies can still be linked to their provenance record. The experiments have not been run yet. This paper '
    'reports the methodology and hypotheses drawn from the literature, not measured results.')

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
  'edits while keeping the image visually unchanged? We plan to answer it with a controlled benchmark and make four '
  'contributions:')
BUL('A fair, side-by-side protocol in which classic and learned watermarks use the same images, the same payload, '
    'the same attacks and the same metrics.')
BUL('Evaluation on AI-generated Stable Diffusion images instead of classic natural test images, with the '
    'unwatermarked copies used to measure false positives.')
BUL('A perceptual-hash (pHash) record lookup, so that an edited copy can still be linked to its provenance record.')
BUL('A practical focus on low-cost methods and low-VRAM, student-grade hardware, reported with embedding and '
    'detection times, and an optional generate, watermark and verify demonstration.')
B('Section II reviews related work and states the research gap. Section III describes the five methods. Section IV '
  'gives the evaluation methodology. Section V states the expected outcomes as hypotheses. Section VI discusses '
  'limitations, and Section VII concludes.')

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
  'Each method embeds an <i>L</i>-bit payload <b>m</b> = (<i>m</i><sub>1</sub>, …, <i>m</i><sub><i>L</i></sub>) '
  'derived from the generation record of the image.')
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
  'pseudo-random sequence modulated by the payload, and <i>α</i> sets the embedding strength. Fig. 2 shows the three '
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
  'coefficients <i>c</i><sub><i>i</i></sub>.')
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
  'but less invisibility. The same quantization rule can also be applied to the DCT and DWT coefficients, so all '
  'three transform methods can be tuned with one parameter. Fig. 4 shows the complete hybrid chain and the two '
  'quantization points used for bits 0 and 1.')
FIG(IMG + r'\Hybrid DWT–DCT–SVD watermark embedding.png',
    'Hybrid DWT-DCT-SVD embedding: a DWT sub-band is split into DCT blocks, the largest singular value of each block '
    'is quantized with (3), and the image is rebuilt with the inverse DCT and DWT.')
H2('Learning-Based Watermark')
B('We integrate the pretrained HiDDeN model [2] as the learned watermark and do not train a network from scratch. '
  'Stable Signature [4] was also considered, but it works by fine-tuning the latent decoder of a specific latent '
  'diffusion model. Using it with Stable Diffusion 3.5 would require new fine-tuning, which conflicts with our '
  'no-training, low-VRAM setting. Being post-hoc, HiDDeN can watermark any image after generation. The pretrained '
  'model carries a fixed 30-bit message on 128×128 inputs [2], so we set the common payload length to <i>L</i> = 30 '
  'bits for all five methods. For our 512×512 images, the planned approach is to apply the encoder to each of the 16 '
  '128×128 tiles with the same message and to combine the decoded tiles by a majority vote on each bit. Fig. 5 shows '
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
B('<i>T</i> is chosen for a target false-positive rate and then checked empirically on the unwatermarked images.')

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
  'results were obtained on natural test images such as Lena.')
H2('Embedding and Fair Tuning')
B('Each image receives the same payload with every method. To compare robustness at equal visibility, the strength '
  'of each classic method (<i>α</i> or Δ) will be tuned so that all methods reach a comparable mean PSNR. We will '
  'use about 38 dB, the level at which a watermarked image is generally indistinguishable from the original, as the '
  'starting target.')
H2('Attack Suite')
B('Every watermarked image passes through the attacks in Table II, implemented with OpenCV and Pillow. The '
  'parameters listed are planned values and will be finalized before the experiments. The screenshot-style attack '
  'chains rescaling, a gamma change, a border crop and JPEG re-encoding to imitate capturing an image from a screen.')
TABLE('Planned Attack Suite', [70, 120, 53],
      ['Attack', 'Planned parameters', 'Tool'],
      [['JPEG compression', 'Quality 90, 70, 50, 30', 'Pillow'],
       ['Resize', 'Scale 0.5, 0.75, 1.5, then restore', 'OpenCV'],
       ['Crop', 'Keep 90%, 75%, 50% of the area', 'OpenCV'],
       ['Rotation', '±2°, ±5°, ±15°', 'OpenCV'],
       ['Gaussian noise', 'σ = 5, 10, 15 grey levels', 'NumPy'],
       ['Gaussian blur', 'Kernel 3, 5, 7', 'OpenCV'],
       ['Brightness / contrast', 'Factor 0.7 and 1.3', 'Pillow'],
       ['Screenshot re-capture', 'Rescale + gamma + border crop + JPEG', 'OpenCV, Pillow']],
      'Parameters are planned values, not results.')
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
  'rate at a fixed low false-positive rate, and the false-positive rate on the unwatermarked images. Wrongly flagging '
  'an unmarked image as watermarked is especially harmful. Capacity in bits, embedding time and detection time complete '
  'the comparison.')
H2('Perceptual-Hash Provenance Lookup')
B('At generation time, the record of each image stores its payload and a 64-bit pHash <b>h</b> of the image. At '
  'verification time, the pHash <b>h′</b> of the suspect image is compared with the stored hashes using the '
  'normalized Hamming distance:')
EQ('<i>d</i>(<b>h</b>, <b>h′</b>) = (1/<i>k</i>) Σ<sub><i>i</i></sub> <i>h</i><sub><i>i</i></sub> ⊕ '
   '<i>h′</i><sub><i>i</i></sub>', 8)
B('A record matches when <i>d</i> ≤ <i>τ</i>. Perceptually equal images give <i>d</i> close to 0, and unrelated '
  'images give <i>d</i> close to 0.5 [14]. The threshold <i>τ</i> will be chosen from distances measured between '
  'attacked copies and between unrelated images in our own dataset. An exact SHA-256 lookup fails after any edit, so '
  'it serves as the reference. The optional verification demo combines the decoded payload and the pHash match, and '
  'reports which attacks the image survived.')
H2('Hardware and Tools')
B('All experiments run on a single low-VRAM, student-grade GPU, and its exact model and memory will be reported with '
  'the results. The software stack is Python, PyTorch, Hugging Face Diffusers, OpenCV, Pillow, PyWavelets, '
  'scikit-image and the imagehash library. Seeds, prompts, attack parameters and method settings will be fixed and '
  'published with the code.')

# ------------------------------------------------------------------ V
H1('Expected Outcomes')
B('No experiments have been run yet. Table III and the statements below are hypotheses drawn from the reviewed '
  'literature. They are not measured results, and they will be replaced by our measurements.')
BUL('<i>H1:</i> LSB fails almost every attack, with bit accuracy close to 50% after a single JPEG save, resize or '
    'screenshot.')
BUL('<i>H2:</i> DCT and DWT methods survive moderate JPEG compression and noise at a PSNR above about 38 dB, but '
    'remain weak against cropping and rotation, consistent with [15].')
BUL('<i>H3:</i> The learned method is the most robust overall but the slowest and most demanding on GPU memory. '
    'Published learned methods report high bit accuracy after JPEG and cropping [4], [16].')
BUL('<i>H4:</i> Heavy cropping, regeneration attacks and deliberate removal stay hard for every method, as WAVES '
    '[6] and [20], [21] show. We will report these as limits.')
BUL('<i>H5:</i> pHash matching links mildly edited copies to their records, where SHA-256 matching always fails.')
TABLE('Expected Trade-Off (Hypothesis Based on Literature, Not Measured)', [54, 46, 35, 36, 35, 37],
      ['Method', 'Invisibility', 'JPEG', 'Resize', 'Crop', 'Cost'],
      [['LSB', 'Very high', 'Fails', 'Fails', 'Fails', 'Very low'],
       ['DCT', 'High', 'Good', 'Medium', 'Weak', 'Low'],
       ['DWT', 'High', 'Medium', 'Good', 'Weak', 'Low'],
       ['DWT-DCT-SVD', 'High', 'Good', 'Good', 'Weak', 'Low'],
       ['Learned (pretrained)', 'Medium to high', 'Good', 'Good', 'Medium', 'High']],
      'Expected values only. No experiments have been run.')
B('The deliverables are a reproducible benchmark, an analysis of the trade-off between invisibility, robustness and '
  'capacity, a recommended method, and the measured results that will replace Table III.')

# ------------------------------------------------------------------ VI
H1('Limitations')
B('The study covers one generator (Stable Diffusion 3.5) and a dataset of a few hundred images, so its conclusions '
  'may not carry over to other generators without further tests. The pretrained HiDDeN model was trained on '
  '128×128 images [2], so applying it tile by tile to 512×512 images may reduce its robustness, especially under '
  'cropping and resizing, which shift the tile grid. The attack suite targets everyday edits. Regeneration attacks, which provably remove pixel-level '
  'watermarks [20], and spoofing attacks [21] are outside the main benchmark and will be reported only as known '
  'limits. Finally, a perceptual hash can link visually similar but unrelated images, so the false-match rate of the '
  'pHash lookup must be measured alongside its recall.')

# ------------------------------------------------------------------ VII
H1('Conclusion and Future Work')
B('This paper designed a fair benchmark of spatial, transform-domain and learning-based invisible watermarks for the '
  'provenance of AI-generated images. Every method shares the same Stable Diffusion images, payload, attacks and '
  'metrics, and the benchmark runs on low-VRAM hardware. A pHash record lookup replaces exact hash matching, so '
  'edited copies can still be traced. The literature suggests that LSB will fail, that transform-domain methods will '
  'give a low-cost middle ground, and that learned methods will be the most robust at the highest cost. Our '
  'experiments will test these hypotheses. Future work includes watermarking inside the diffusion process itself '
  '[4], [5], [18], integration with C2PA content credentials [19], and stronger defences against regeneration '
  'attacks and deliberate removal [20], [21].')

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
