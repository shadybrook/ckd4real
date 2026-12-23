Research for the GNSS-denied navigation project, written overnight Dec 22 to 23, 2026. Thermal cameras are left out on purpose.

## The short answer

Neither of your two matchers is learned, so a trained matcher would be a genuinely new, third opinion. The best-supported option is a dense pretrained matcher (GIM-DKM), added only as a third vote in the fused front end’s agreement rule. The cheapest is ALIKED or XFeat features with LightGlue, but it has failed outright on sparse, eroded terrain like yours. The best fit with your code is a small learned “season-removing” filter in front of your existing NCC, trained on your own archive NAIP years.

The one experiment for 11 AM: run GIM-DKM and ALIKED+LightGlue offline on the patches you already capture, at the dev sites where you get few fixes today, and score them with the same agreement rule and dev-only calibration you used for the edge matcher. It needs no new flights and doesn’t touch the test sites.

## What your code does today (read from the gnss-denied branch, commit 8bbeeb8)

- **First matcher, `matcher_v2.py`:** local contrast normalisation (4 m), normalised cross-correlation (NCC) over a 60 m search radius, the runner-up peak at least 6 m away, then sub-pixel refinement with your ECC step. Phase correlation is kept only as a logged second opinion.
- **Second matcher, `matcher_struct.py`:** hand-built, not learned. It splits image gradients into 8 edge-direction channels, normalises edge strength, blurs each channel about 1 m and sums NCC over the channels. Its own docstring says it sees the same patch and pose as matcher\_v2, “so it is a different test of the same evidence, not a separate sensor.”
- **Fusion, `frontend.py`:** (A) matcher\_v2 passes its frozen gates, or (B) both matchers agree within 3 m, on ground that held still in both archive years, with combined margin above 0.10 (calibrated on dev sites only), or (C) no fix.
- **Patches:** 80 m square at the map’s 0.6 m NAIP pixels, so about 133 x 133 px.
- **Dependencies:** numpy and OpenCV only (`requirements.lock`). No PyTorch, ONNX or any trained weights anywhere in the branch.
- **Where fixes are scarce (dev sites, recent swarm logs):** louisiana\_marsh, black\_rock\_playa and ozarks give none; kelso\_dunes, badlands and idaho\_conifer give a few percent; central\_valley and chandler sit around 0 to 45% depending on the system. The map certificate shows why some fail: at idaho\_conifer most tiles “moved” between the 2019 and 2021 archive flights, at central\_valley only 14% held still against 2018, and louisiana\_marsh registers no tiles at all.

One honest limit before anything else: a learned matcher can’t fix ground that physically changed. Moving dunes or a re-planted field are different places now, and your stable-ground certificate is right to refuse them. Learned matchers help where the ground is the same but looks different: sun angle, crop colour, water level, leaf-on versus leaf-off, snow.

## The options, with what published work reports

| Option | What it is | Reported accuracy | Compute | Licence |
| --- | --- | --- | --- | --- |
| **GIM-DKM** | Dense matcher (DKM) trained on internet video with the GIM method | Best of 16 matchers on OrthoLoC: 74.1% of UAV images within 1 m and 1 degree, 0.40 m translation error. VistaLoc (9 real UAV-VisLoc flights, 72 km): single-frame 89% success, mean 9.9 m, but worst error 93 m; inside a particle filter, mean 5.5 m and 100% success | 562 ms per image pair on an RTX 4090; 1.3 s per image on OrthoLoC’s (unstated) hardware. Not shown on any Jetson | Code MIT, but the repo says weights are “for research purposes only” |
| **RoMa** (and Tiny RoMa) | Dense matcher on DINOv2 features; Tiny RoMa is an XFeat-based light version | OrthoLoC: 44.4% within 1 m/1 deg, 1.47 m error (54.6% and 0.75 m with their AdHoP step). Tied best (3.0 px) on SAR-to-optical registration zero-shot | 1.1 s per image on OrthoLoC; about 5 s per pair in the SAR study | MIT, DINOv2 part Apache-2.0 |
| **SuperPoint or ALIKED + LightGlue** | Sparse learned keypoints with a learned matcher | OrthoLoC: SuperPoint+LightGlue 64.0% within 1 m/1 deg, 0.37 m error, about 0.1 s. VistaLoc: LightGlue gave **no valid matches at all** on two of three real sets, including the wind-eroded, sparse-vegetation one | About 20 fps on a desktop CPU at 512 keypoints, about 150 fps on an RTX 3080; 45 ms per pair on an RTX 4090 in VistaLoc | LightGlue Apache-2.0; ALIKED BSD-3; DISK Apache-2.0; **SuperPoint weights restrictive (non-commercial)** |
| **XFeat + LighterGlue** | Very light learned features (VGA real-time on a laptop CPU) | OrthoLoC: XFeat+LightGlue 42.5% within 1 m/1 deg, 0.57 m error; XFeat\* semi-dense 48.8% | Real-time on an i5 laptop CPU per its authors; no measured Jetson figure; no official ONNX export | Apache-2.0 |
| **Learned season-invariant transform** (Fragoso, Lee, Chung, Caltech/JPL) | A small U-Net that turns both images into a season-free version, then your NCC runs unchanged | Caltech’s summary: summer foliage against winter leaf-off, plain correlation matched 50%, with the transform 92%, and the remaining 8% could be flagged in advance | One U-Net pass per patch; size not stated | Training code public with **no licence file**; Caltech has a **patent pending**. No pretrained weights clearly offered |
| **Season-invariant Siamese CNN** (Kinnari et al., Aalto, RA-L 2022) | Scores map-vs-camera patch similarity per particle | Real flights: mean 26.5 to 30.6 m after about 2 km, converging from a 100 x 100 m start | 0.13 s CNN time per 1000 particles on a laptop GPU | Trained model linked from the paper; licence not stated |
| **LSVL** (Kinnari et al., 2023) | Learned season-invariant descriptors in a point-mass filter | 12.6 to 18.7 m mean over 8 flights (41 km, autumn, spring and winter against summer maps), starting from 100 km^2 | 1.0 s network time per update on a Jetson Nano CPU, 3.15 s per update in all | No code release mentioned |
| **LiteSAM** (2025) | Lightweight satellite-aerial dense matcher, 6.3 M parameters | RMSE@30 of 17.86 m on UAV-VisLoc, better than EfficientLoFTR | 497 ms on a Jetson AGX Orin (about 20% faster than EfficientLoFTR there) | Code not confirmed |
| **LoFTR family** (LoFTR, EfficientLoFTR, XoFTR) | Semi-dense transformer matchers | Poor on OrthoLoC: below 23% within 1 m/1 deg and translation errors above 80 m | About 0.1 s per image on OrthoLoC | LoFTR Apache-2.0; EfficientLoFTR not checked |
| **DINOv2 / DINOv3 dense features** | Foundation-model features, correlated directly | Used as the coarse stage in a 2025 hierarchical method (81 to 93% within 25 m, mean 17.7 to 18.7 m). Features come at 1/14 (v2) or 1/16 (v3) of the input, so about 8 to 10 m cells at your pixel size | ViT-S/14 is 21 M parameters | DINOv2 Apache-2.0. **DINOv3’s licence bans military and warfare use and ITAR-regulated work** |
| **MegaLoc and other place recognition** | Picks which map tile you’re over from a global descriptor | No aerial figures in its repo | Not measured by its authors on Jetson | MIT |
| **MASt3R** | 3D foundation matcher | OrthoLoC: 62.4% within 1 m/1 deg, 0.61 m | 2.2 s per image | Code CC BY-NC-SA 4.0 (non-commercial), plus training-data licences |

Two patterns stand out across these sources.

1. **Learned matchers are not automatically safer.** GIM-DKM is the strongest single-frame matcher in both UAV studies, and on real flights in VistaLoc it was still off by up to 93 m on single frames. Both papers got their headline numbers only after wrapping the matcher in a filter. Your health gates are doing the same job and must stay in front.
2. **Changing reference imagery hurts every matcher.** In OrthoLoC, swapping in older public orthophotos roughly tripled GIM-DKM’s error; changing the elevation data too made it about seven times worse. In a single-scene satellite-to-orthophoto study, LightGlue, RoMa and LoFTR all landed at about 2.8 m against surveyed check points, no better than SIFT.

## Top 3 for your system

### 1. GIM-DKM as a third opinion (best evidence)

- **Why:** top of OrthoLoC, and on VistaLoc’s wind-eroded, sparse-vegetation set (the closest published terrain to your deserts) the system built on it reached a 4.4 m mean error, where LightGlue found no valid matches.
- **How it plugs in:** a new `run_learned.py` copied from `run_struct.py`. It reads the same captured patches and the same 60 m search window, and writes `est_x, est_y` plus a confidence (inlier count and DKM’s own certainty). In `frontend.py`, it joins rule B only: a fix passes when matcher\_v2 and the learned matcher agree within 3 m on certified-stable ground, with a confidence threshold set on dev sites by `calibrate_fusion.py`. Rule A stays as it is, and the learned matcher never makes a fix on its own. Injected wrong matches keep replacing the fused fix, so the exam still tests both matchers failing together.
- **Catches:** about half a second per pair on a big desktop GPU, so likely too slow for 2 Hz on a small companion computer (no Jetson figure published). The weights are labelled research-only. Its training data (internet video) has no aerial imagery, so how it behaves on 133-pixel ortho patches has to be measured.

### 2. A learned season-removing transform in front of your NCC (best fit)

- **Why:** it keeps matcher\_v2 exactly as it is: the NCC surface, the runner-up margin, ECC refinement and every frozen gate. Only the images going in change. Caltech’s summary reports correct matches rising from 50% to 92% on summer-against-winter imagery.
- **How it plugs in:** train the small U-Net on pairs of your own archive NAIP years at dev sites (the same pairs `certify_maps.py` already uses), with NCC registration as the training goal. At run time, transform the patch and the map window, then call `match_v2` unchanged. The certificate step could use the same transform and may certify more ground at central\_valley and idaho\_conifer.
- **Catches:** the strongest number is from a press summary; I couldn’t read the full paper’s tables. Caltech has a patent pending, and the code has no licence file, so it’s fine to study and prototype but needs permission before a product. Your flight maps are all April to October NAIP, so training on them teaches year-to-year change more than true seasons.

### 3. ALIKED + LightGlue, or XFeat + LighterGlue (cheapest)

- **Why:** fast enough for a small onboard computer, permissive licences (avoid SuperPoint’s weights), and the most accurate fixes where it does find a match (0.37 m on OrthoLoC).
- **How it plugs in:** the same `run_learned.py` route as option 1, with a RANSAC homography and the inlier count as confidence.
- **Catches:** zero valid matches on two of VistaLoc’s three real sets, including the sparse eroded one. Expect it to help on fields and towns, and to add little at dunes, playa and marsh.

**Not in the top 3, and why:** the LoFTR family did badly on OrthoLoC. DINO features on their own (about 8 m cells on your patches) and place recognition (MegaLoc, LSVL, with 12.6 m mean error at best) are too coarse for fixes well inside your 15 m alert limit, but are the right tools for finding yourself again after a long outage, when the error is bigger than the 60 m search window. MASt3R and DINOv3 have licences that don’t fit a defence-adjacent product.

## The experiment for 11 AM, Dec 23

**Question:** on dev sites where fixes are scarce today, does a learned matcher add correct fixes through rule B without adding wrong ones?

1. Install PyTorch in a separate venv, so `requirements.lock` stays as it is. Install GIM’s DKM weights and LightGlue with ALIKED.
2. Copy `run_struct.py` to `run_learned.py`. For each captured patch: matcher output, `est_x, est_y`, confidence. Truth is not read, exactly as now.
3. Run on dev sites only: central\_valley, idaho\_conifer, chandler, badlands, kelso\_dunes, louisiana\_marsh, plus west\_texas and amboy as easy controls. If you only have a CPU, use `--every 4` for GIM-DKM.
4. Score offline against truth: share within 3 m and 5 m, worst error, and whether confidence separates right from wrong (the highest-confidence match that was more than 10 m off).
5. Re-run `calibrate_fusion.py` with the learned matcher as rule B’s partner, holding out one dev site at a time. Count added fixes and wrong agreements.
6. Time one patch per matcher on the computer you plan to fly.

**Go on if:** availability at the hard dev sites rises by at least 10 percentage points with no agreement more than 10 m wrong. **Drop it if** wrong agreements appear that the stable-ground check doesn’t catch, or nothing is added. Test sites stay sealed until a rule is frozen.

## Next experiments

1. **Train the season-removing transform on archive NAIP pairs (dev sites).** Confirms if matcher\_v2 passes more frames and the certificate marks more tiles stable at central\_valley and idaho\_conifer, with zero hazardous outputs. Rules it out if it doesn’t beat plain contrast normalisation.
2. **Try bigger patches for the learned matchers.** 133 px is small for matchers trained on 500 to 1000 px images. Compare 80, 120 and 160 m patches; it confirms if accuracy climbs with size and the 40 m spacing still holds.
3. **Test true season change with imagery you already have.** Every world image and flight map is an April to October flight, so seasons aren’t tested yet. But some archive flights are late-season: west\_texas (Dec 2, 2018) and louisiana\_marsh (Nov 30, 2021) among dev sites, and white\_sands (Jan 12, 2019), gila\_bend (Nov 2021) and mississippi\_delta (Nov 2021) among test sites. Use the two dev ones as stand-in maps. It confirms the season problem is real for you if matcher\_v2 drops sharply on them and a learned matcher holds up; it rules the problem out if matcher\_v2 copes.
4. **Check whether the learned matcher’s mistakes are independent of matcher\_v2’s.** Both see the same orthorectified patch, so a pose error fools both. Measure how often both are wrong together under the persistent-attitude errors from round 5; rule B only helps if that’s rare.
5. **Re-acquisition after a long outage.** When the prior is worse than 60 m, test place recognition (MegaLoc, or an LSVL-style descriptor) to pick the right tile, then hand over to your normal matchers. It confirms if the right tile is in the top 5 most of the time at hard sites.

## Review rounds

I reviewed the draft three times as a critical reader, opening each source again rather than trusting search snippets.

- **Round 1, claims against sources:** VistaLoc’s single-frame figures in the first draft mixed real and synthetic flights; they now use the 9 real flights only (89%, 9.9 m mean, 93 m worst). LoFTR’s Apache-2.0 licence and MASt3R’s CC BY-NC-SA 4.0 licence were checked on their own repos. Jetson speeds quoted by a survey blog (for example XFeat at 30+ Hz on an Orin AGX) are left out, because no primary source gave them. The 50% to 92% Caltech figure is marked as a press summary.
- **Round 2, missing work:** searched again for newer cross-season and cross-modal comparisons. Cross-modal matchers (XoFTR, MINIMA) did no better than plain RoMa in the SAR-optical study, which also warns that test protocol changed one matcher’s error up to 33 times, so nothing there beats the top 3. A Dec 2026 paper, TokenGeo (zero-shot UAV-satellite token matching, arXiv 2612.25006), was found but couldn’t be read: the fetch service hit its limit twice. It’s worth a look next.
- **Round 3, fit with your data:** found that the “summer only” claim was wrong for archive years. Five sites have November to January archive flights, which turned next experiment 3 into something you can run with data you already have. Also flagged the small 133 px patch as a real risk for learned matchers (next experiment 2). This round found nothing that changes the ranking, so I stopped.

## Sources

- [OrthoLoC (NeurIPS 2025 datasets track)](https://arxiv.org/html/2509.18350v2)
- [Li et al., zero-shot matcher and particle filter (Satellite Navigation, 2026)](https://link.springer.com/article/10.1186/s43020-026-00232-w)
- [GIM](https://github.com/xuelunshen/gim)
- [RoMa](https://github.com/Parskatt/RoMa)
- [LightGlue](https://github.com/cvg/LightGlue)
- [XFeat](https://github.com/verlab/accelerated_features)
- [Fragoso et al., Science Robotics 2021](https://authors.library.caltech.edu/109566/), [code](https://github.com/connorlee77/seasonally-invariant-image-transform), [Caltech summary](https://www.caltech.edu/about/news/new-algorithm-helps-autonomous-vehicles-find-themselves-summer-or-winter)
- [Kinnari et al., season-invariant GNSS-denied localization](https://arxiv.org/pdf/2110.01967v2)
- [LSVL](https://arxiv.org/pdf/2212.03581)
- [LiteSAM](https://www.mdpi.com/2072-4292/17/19/3349)
- [Hierarchical matching with DINOv2](https://arxiv.org/html/2506.09748v1)
- [Satellite-to-aerial band study](https://www.mdpi.com/1424-8220/26/13/4165)
- [SAR-optical pretrained matchers](https://arxiv.org/html/2604.10217v4)
- [DINOv2](https://github.com/facebookresearch/dinov2)
- [DINOv3 licence](https://github.com/facebookresearch/dinov3/blob/main/LICENSE.md)
- [MegaLoc](https://github.com/gmberton/MegaLoc)
- [Survey blog, used only to find papers](https://egordmitriev.dev/blog/2026-05-23-drone-to-satellite-localization-2026)
