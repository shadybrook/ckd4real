# GNSS-denied nav: sim realism upgrades and 11 AM swarm plan

Dec 23, 2026 · @Chintan Dedhia

The plan adds four realism factors to the simulator and runs them as a 4-shard stress swarm at 11 AM IST on Dec 23, scored apart from the locked exam. The two cheapest upgrades to test first are rate-aware fix noise for camera-to-IMU timing lag, and committing tonight’s multi-hypothesis filter, which already cut stuck-match hazards by about 90% on dev.

- **Biggest finding:** your simulated flights are smooth, tilting at under 1 deg/s and turning at under 9 deg/s, so a 50 ms camera lag costs only 0.6 to 0.9 m there. Real flight with gusts is rougher, so the plan adds gusts and fits the lag from real logs before trusting either number.
- **No learned model is in the code today.** The second matcher is hand-built edge-direction matching. A learned matcher stays a research track.
- **Self-improvement loop:** the brief ends with up to 3 rounds of find the worst flights, fix, retest, and turn each failure into a permanent dev regression case, with the locked exam still deciding. A persistent research log carries the work across rounds and usage windows, with five next experiments already queued.
- **Not in tomorrow’s run:** hardware in the loop needs the board on your desk, and log replay needs real logs.

## What exists today

The code is classical image matching plus a health-gated filter, with no learned model anywhere. Read from the `gnss-denied` branch at `8bbeeb8` (Dec 22, 19:03 UTC) and the swarm result branches.

- **Main matcher (`matcher_v2.py`):** local contrast normalisation, normalised cross-correlation (NCC), ECC sub-pixel refinement. Phase correlation is kept only as a logged second opinion, because it fails on smooth dunes.
- **Second matcher (`matcher_struct.py`):** hand-built edge-direction channels (8 gradient orientations, matched by correlation). It throws away brightness sign, so a field that went dark to bright still matches. Not learned.
- **Filter (`nav_system.py`, champion):** `fused+relevel+attitude+conflict+skeptic+mapcert+refuse+confirm80`, with persistent tilt, heading and height error states, conflict memory and doubt.
- **Renderer (`render.py`):** ray-cast nadir camera with optics blur, vignetting, auto-exposure and shot/read noise. It does not model motion blur, rolling shutter, lens distortion, cast shadows or camera-to-IMU time offset.
- **Realism already injected:** persistent attitude error (half constant, half wandering over 60 s), VIO drift, baro bias and noise, noisy biased onboard DEM, archive map 2 to 3 years older than the world image, and wrong matches stuck for 1 frame, 10, 30 and 60 s.
- **Locked exam:** 25 sites (12 dev, 13 test), 6 loops each, scorer and promotion rule locked by SHA-256 in `results/gauntlet/SCORER_LOCK.json`, checked by `test_lock.py`. Test is reported, never optimised on. 100 random sites are sealed.
- **Swarm wave 1 (stopped by the usage limit at 19:33 UTC):** 38 of up to 200 random sites have results pushed, 152 flights, loop seeds 1000 and up. Availability 41.5%, natural hazardous and misleading outputs 0, wrong fixes 0 of 24,073. Injected stuck matches still get through: 704 hazardous outputs at 30 s and 1,707 at 60 s.
- **Not pushed yet:** the multi-hypothesis filter and sequence-matching prototypes from tonight live only in that session’s working copy. S1 closed loop pushed its first chain (`s1/closed-loop`, `81254e2`), but its test can’t fail yet: the no-fix control also held 15 m, and PX4 stayed 4 to 6 m from our filter. The swarm also hung after the first site on at least two shards, which is why only 38 of 200 sites finished (from the test-run review in your project folder).

## Six realism changes and where they go

Four of the six can run in tomorrow’s swarm; hardware in the loop and real-log replay need your desk or real logs. Each change gets its own per-flight draw from a logged seed, so any failure can be replayed exactly.

| Change | What it models | Where in the code | Re-render? | Swarm at 11 AM |
| --- | --- | --- | --- | --- |
| R1 Camera randomization | Exposure 1 to 20 ms, motion and vibration blur, sensor gain, haze, gamma, JPEG, relit sun angle, cloud shadows, rolling shutter, residual lens distortion | New `realism.py` spec; `render.apply_sensor` for image effects; `render_frame` takes per-row and sub-exposure poses | Yes | Yes |
| R2 Timing lag, shake and rough flight | Camera-to-IMU offset 0 to 60 ms per flight, 2 to 5 ms jitter, slow clock drift; 0.1 to 0.5 deg vibration; Dryden gusts and sharper turn entries | Lag as geometry via `rederive_flights.py`; gusts in `trajectory.py`; blur through R1 | Lag no, gusts yes | Yes |
| R3 Make the map lie | Oldest archive year, off-season map, painted-in buildings and roads, flooded areas, harvested or ploughed fields, burn scars | Edits applied to the WORLD image (what the camera sees) in a new `world_edits.py`, called where `sites.py` loads a site; the onboard map stays the real archive | Yes | Yes |
| R4 Featureless ground | Water, playa, sand sea, uniform crops, fog banks mid-flight | Site picks from the wave pool by terrain class; fog as an R1 haze segment | Yes | Yes |
| R5 Hardware in the loop | PX4 on a real Pixhawk-class board, simulator on a PC | Stage S4 in the README; PX4 HITL over USB or UART | n/a | No, needs the board on your desk |
| R6 Real flight logs | Real IMU noise, vibration spectra and timing from flights | PX4 system-wide or EKF2 replay; fit R2’s ranges from the logs | n/a | No, needs logs |

**R1, camera randomization.** This is domain randomization: vary the rendering so widely that the real camera looks like one more variation ([Tobin et al. 2017](https://arxiv.org/pdf/1703.06907)). There, texture variety mattered most and added noise mattered least. For a nadir camera at 10 m/s and 0.27 m per pixel, translational blur is small (0.15 px at 4 ms), but rotation is not: 50 deg/s for 20 ms at 100 m above ground smears about 6 px. So exposure and body rate are the draws that matter. Sun angle can be relit without new imagery by multiplying the texture by the ratio of two DEM hillshades (new sun over capture sun).

The newest real-flight study I found, [Knowing When You Do Not Know (2026)](https://arxiv.org/pdf/2612.00042), names motion blur as its main failure and heavy vibration as a real limit on the UAV-VisLoc flights. That is why R1 and R2 come first.

**R2, timing lag and shake.** Offsets of tens of milliseconds are typical, and ignoring one made a filter’s error several times worse in [Li and Mourikis 2014](https://intra.ece.ucr.edu/~mourikis/papers/Li2014IJRR_timing.pdf). In the swarm’s own flights the effect is small: at the 95th percentile the loops tilt at under 1 deg/s and turn at under 9 deg/s, so a 50 ms lag moves a fix 0.6 to 0.9 m, mostly speed times lag. It grows with rough motion: 50 ms during 30 deg/s of roll or pitch, as in a gust or a sharp turn entry, is a 1.5 deg tilt error, about 2.6 m at 100 m above ground and five times the 0.3 deg tilt spec. So R2 also adds rougher flight, with gusts from a [Dryden turbulence model](https://www.mathworks.com/help/aeroblks/drydenwindturbulencemodelcontinuous.html), which gives linear and angular gust rates from altitude and wind speed. The lag itself can be applied to stored flights as geometry, the way the persistent attitude error was; gusty flights must be re-rendered.

**R3, make the map lie.** Season and year gaps are a studied problem. Learned features trained on satellite pairs years apart aligned 80% of held-out pairs in [Aligning Across Large Gaps in Time](https://ar5iv.labs.arxiv.org/html/1803.08542), though SIFT stayed better on high-texture scenes. Edits go into the world image, never the map, so the system meets ground that changed after its map was taken. The swarm’s existing wrong-match measure (a fix more than 10 m from where a perfect match lands) is the score that matters here.

**R4, featureless ground.** The pass mark is honesty, not coverage: over water, playa or fog the system must accept no fix and give no hazardous output. Staying healthy for a while on dead reckoning is legitimate, so log how far it flies healthy without a fix, and how long it takes to recover once good ground returns.

**R5, hardware in the loop.** [PX4’s HITL page](https://docs.px4.io/v1.18/en/simulation/hitl) calls it community supported and says it may not work with current versions. Multicopters run only in jMAVSim or Gazebo Classic, and the board needs the `pwm_out_sim` module. It tests less of PX4’s sensor code than SITL does, but it measures real serial latency for our position input.

**R6, real flight logs.** [PX4 replay](https://docs.px4.io/v1.18/en/debug/system_wide_replay) reruns logged sensor data through SITL or EKF2 in real time only, with `SDLOG_MODE` set to 1 from boot. Its first use here is to fit R2’s ranges (offset, vibration spectrum) from real logs instead of guessing.

For real footage, [UAV-VisLoc](https://arxiv.org/pdf/2405.11936) has 6,742 drone images from 11 flights in China, each with a satellite map. Its paper states no licence, so check the repository’s terms before any commercial use.

## Software upgrades worth testing

The first two are cheap and fit the current filter; the learned matcher is a research track, not tomorrow’s work. Each one is a candidate `nav_system` or front-end change, so it still has to pass the locked exam and promotion rule before it becomes champion.

| Upgrade | Learns from | What changes | Cost | Ready for 11 AM? |
| --- | --- | --- | --- | --- |
| U1 Rate-aware fix noise | R2 | Inflate each fix’s sigma by body rate x offset uncertainty x height, plus speed x offset; optionally a time-offset state in the filter | Small, filter only | Yes, dev test after the R2 run |
| U2 Blur and haze gate | R1, R4 | Measure blur and contrast from the patch itself (Laplacian variance, LCN energy); widen sigma or refuse below a frozen floor | Small, `gates.py` | Yes, thresholds frozen on dev only |
| U3 Changed-ground vote | R3 | Split each patch into 3 x 3 tiles, match each, and keep the fix only if most tiles agree; drop tiles that disagree | Medium, front end | Prototype after the R3 run |
| U4 Two map years | R3 | Match against both archive years already fetched; disagreement widens the PL, as the map certificate does today | Medium | Later |
| U5 Multi-hypothesis filter | Stuck matches | Commit and test the prototype from tonight: at 45 s stuck it cut hazardous outputs from 1,053 to 94 on dev | Already built | Commit first, then run in the swarm beside the champion |
| U6 Learned matcher as a third opinion | R1, R3 | DISK or ALIKED features with LightGlue, only as a cross-check gated by our own matchers | Large, may want a GPU | No, research track |

**U1 has the strongest published basis.** Online time-offset estimation brought error close to the known-offset case in [Li and Mourikis 2014](https://intra.ece.ucr.edu/~mourikis/papers/Li2014IJRR_timing.pdf), and [VINS-Mono’s temporal calibration](https://arxiv.org/pdf/1808.00692) recovered 5 to 30 ms offsets to under 1 ms. The simplest version here needs no new state: treat the offset as unknown within a declared bound, as the attitude spec does.

**U6 licences.** [LightGlue](https://github.com/cvg/LightGlue) and its DISK weights are Apache-2.0 and ALIKED is BSD-3-Clause; SuperPoint’s weights carry a restrictive licence, so skip it for a product. Season-invariant learned descriptors are trained on satellite images from different dates only ([LSVL](https://arxiv.org/pdf/2212.03581), [season-invariant MCL](https://arxiv.org/pdf/2110.01967)), which you already fetch for every site. Their real-flight errors are 13 to 30 m, though, worse than your current fixes, so a learned matcher earns its place only on ground where yours refuse, like dunes and changed fields. A [recent comparison](https://www.ncbi.nlm.nih.gov/pmc/articles/PMC12653950/) found SuperPoint with SuperGlue the most consistent across altitude, but it tested one image and no season change.

The 2026 study above is a warning here: a learned matcher (RoMa) raised its match rate but ended 1,669 m off on one flight by matching unrelated imagery, against 22 m without it. So a learned matcher only ever cross-checks, and never decides alone.

## How to score without touching the exam

The realism runs are a stress report on new flights, kept apart from the locked exam. A change only becomes champion through the exam and promotion rule as they stand.

1. **Leave the exam alone.** No change to `results/gauntlet/`, the scorer, `compare_gauntlet.py`, `SCORER_LOCK.json` or the sealed sites. `test_lock.py` passes before and after every run.
2. **Fly only dev and wave sites.** Use the wave pool (`set == "wave"`), never test or sealed sites. New sites and new loops get a fresh loop-seed range that no earlier run used (wave 1 used 1000 to 6303). Paired re-flights keep their wave-1 loop seeds and draw realism from a separate realism seed. Record both in the spec file.
3. **Pair every flight.** Re-fly the 38 wave-1 sites with their own loop seeds and realism switched on. Wave 1 is then the clean twin of every new flight, so a difference comes from the realism change alone.
4. **One factor at a time, then all together.** Score R1, R2, R3 and R4 separately, then combined, so a failure points at a cause.
5. **Write the pass marks down first.** Commit `realism.py` with its ranges and the marks below before the first flight is scored, the same way thresholds were frozen on dev in earlier rounds.

| Measure | Pass mark |
| --- | --- |
| Natural hazardous outputs (error over 15 m while PL under 15 m) | 0 under every factor |
| Natural misleading outputs | 0, or each one explained |
| Fixes accepted over featureless ground or fog (R4) | 0, with 0 hazardous outputs |
| Wrong fixes past the front end (over 10 m from a perfect match) | Reported per factor; wave 1 had 0 of 24,073 |
| Distance flown healthy without a fix, and time to recover (R4) | Reported, no mark yet |
| Availability and 95% error | Reported against the clean twin, no mark |
| Injected stuck-match hazards | Reported, champion beside the multi-hypothesis candidate |

The worst flights under each factor become the next targets, as the self-improvement loop already does.

## Ready-to-paste brief for your GNSS session

Paste this into your “GNSS-denied drone board design” session at 11 AM IST on Dec 23, and attach research-bundle.md from your project folder with it if you can. Nothing has been sent; edit anything first. The repo was public on Dec 22, so the brief stops to ask you before research goes into it.

```text
SWARM WAVE 2: REALISM STRESS RUN. Start at 11 AM IST on Dec 23 (05:30 UTC).

GOAL
Find out how the champion and the multi-hypothesis candidate behave when the
simulator stops being kind: camera effects, camera-to-IMU timing lag and shake,
ground that changed after the map was taken, and ground with nothing to match.
This is a stress report on new flights. It is not the exam.

HARD LIMITS (unchanged)
- Do not change results/gauntlet/, the scorer, compare_gauntlet.py,
  SCORER_LOCK.json, the exam flights or the sealed sites. test_lock.py must
  pass before and after.
- Fly only dev sites and wave-pool sites (set == "wave"). Never test or sealed.
- Push only to swarm/wave2-* branches and a realism/ branch.
- Report a failure as a failure. No champion change except through the locked
  promotion rule. Anything that would change the exam or the rule comes to me.
- HITL and real-log replay are not part of this run.

STEP 0, THIS SESSION, BEFORE ANY SHARD
a. FIRST, before anything else: commit and push the unpushed work in the
   gd-mht worktree (multi-hypothesis filter, estimator_mht.py) and the gd-seq
   worktree (sequence matching), each to its own branch with its results.
   It exists only on this machine. Wave-1 flights a shard finished after its
   last push are on that shard's machine only; don't spend usage on them.
a2. RESEARCH INTO THE REPO (I said yes to this on Dec 22).
   The repo was public on Dec 22. Check whether it still is. If it is, stop
   and ask me whether to make it private first, because these files describe
   our weak spots and plans. Then put every research file into research/ and
   push:
   - If I attached research-bundle.md, split it into research/<name> at each
     line that starts with '=== FILE:'.
   - Read any of these Claude Docs that the bundle lacks, or that changed
     after the bundle's date, with your artifact tool, and save each as
     markdown in research/:
     sim realism plan: https://claude.ai/artifact/Pc8fVQvS6BRuRSVGWec9kF
     learned matchers: https://claude.ai/artifact/8v2HfEDTHBL6ucUovdPVJc
     odometry between fixes: https://claude.ai/artifact/Ujzso3NqmASfnQdm5kLDh5
     cooperative localization: https://claude.ai/artifact/Uwf4kFZvoPiB2Y8vASnLwR
     public benchmarks: https://claude.ai/artifact/B6eui4fvXr37uufTmPhDDW
     test-run review: https://claude.ai/artifact/AYsb5wMQnFdQUFAMr4m688
     integrity standards: https://claude.ai/artifact/2kFwsj3o6yrU4yEv2VicdH
     plus the GNSS research log and code review Docs, if I paste their links.
   - If you can't read a link, list it in your report; don't guess its text.
   - Create gnss-denied/CLAUDE.md with a Research section: one line per file,
     and the rule that every session reads research/ first and adds new
     findings there (never into the exam).
   From then on, every report, research result and experiment result from
   this session and its shards also goes into research/.
b. Write sim/s0/realism.py: a RealismSpec drawn per flight from (seed, k),
   every draw saved in the flight's .npz so any flight can be replayed.
   R1 camera: exposure 1-20 ms (log-uniform), blur from translation AND body
      rate over the exposure; vibration 0.1-0.5 deg at 80-200 Hz inside the
      exposure; read-noise gain 1-4x; haze transmission 0.6-1.0; gamma
      0.8-1.25; exposure bias +-0.5 EV; JPEG quality 60-95; sun relit by the
      ratio of two DEM hillshades (azimuth +-60 deg, elevation 20-70 deg);
      low-frequency cloud-shadow mask 0-40% cover; rolling shutter 10-30 us
      per line; residual distortion k1 +-0.01.
   R2 timing: camera-to-IMU offset 0-60 ms per flight, jitter sigma 2-5 ms
      per frame, drift up to 1 ms per minute. Apply as geometry to stored
      flights, the way attitude.py and rederive_flights.py do. No re-render.
   R2b rougher flight: wind gusts from a Dryden turbulence model (linear and
      angular gust rates from height and wind speed) and sharper turn
      entries in trajectory.py. Note that wave-1 loops tilt at under 1 deg/s
      at the 95th percentile, so the lag only matters once flight is rough.
      These flights need re-rendering.
   R3 map lies, WORLD side only (the onboard map stays the real archive):
      oldest archive year as the map where one exists; 0-6 painted buildings
      10-40 m with shadows; 0-2 new roads; a flooded area of 0-15% of the
      window; 1-3 fields re-textured as harvested or ploughed.
   R4 featureless: wave-pool sites in water, playa, sand-sea and uniform-crop
      classes, plus one fog segment (transmission 0.05-0.2) of 20-60 s
      mid-flight.
c. New sites and loops (R4) get a loop-seed range no earlier run used (wave 1
   used 1000-6303). Paired re-flights keep their wave-1 loop seeds and draw
   realism from a separate realism seed. Write both in the spec. Commit realism.py and
   results/swarm/wave2/PASS_MARKS.md BEFORE any flight is scored:
   - natural hazardous outputs: 0 under every factor
   - natural misleading outputs: 0, or each one explained
   - R4 featureless and fog frames: 0 fixes accepted and 0 hazardous
     outputs (staying healthy for a while on dead reckoning is allowed;
     log how far)
   - reported, no mark: wrong fixes past the front end (over 10 m from a
     perfect match), time to recover after good ground returns,
     availability and 95% error against the clean twin, injected stuck-match
     hazards
d. Tests: realism off reproduces a wave-1 flight byte-identical; R2 at zero
   offset reproduces the champion's locked dev score.
e. Fix the swarm.py hang: in wave 1 it stalled after the first site with
   every worker idle (seen on shards 0 and 2), which is why only 38 of 200
   sites finished. Run one process per site (or a fresh pool per site), add
   a test that flies 3 tiny sites in a row, and push after every site.

PHASE A, THIS SESSION, NO SHARDS (minutes of CPU)
Apply R2 to the 152 stored wave-1 flights and to the dev gauntlet flights.
Score the champion with and without U1, rate-aware fix noise: add
(|body rate| x 60 ms x height above ground)^2 + (|speed| x 60 ms)^2 to each
fix's variance, 60 ms being the declared offset bound. U1 on the exam goes
through the locked rule as usual.

PHASE B, 4 SHARDS (not 8)
- Shards 0-1: R1 plus R2b on the 38 finished wave-1 sites, using the first 2
  of each site's wave-1 loop seeds, so wave 1 is the clean twin of every
  flight. Score R1 alone, R2b alone and both, from the logged draws.
- Shard 2: R3 on 12 of those 38 sites, farmland and built-up edges first.
- Shard 3: R4 on up to 8 featureless wave-pool sites, plus the fog segments.
Every shard flies the champion and the multi-hypothesis candidate on the same
flights. The candidate has a known hole: it listens to weak matches, so weak
wrong runs get through (578 to 750 hazards at 60 s on dev). Fly those weak
wrong runs too, and don't call it safer until that hole is closed.
Each shard runs the fixed swarm.py one site per process, pushes after every
site, starts it in the background and checks it no more
than every 20 minutes, with short replies. If usage nears the limit, stop
cleanly and push partial results.

PHASE C, THIS SESSION, AFTER THE SHARDS
One table per factor against the clean twin, the 5 worst flights per factor
with their cause, and the next upgrades to try on dev: U2 blur and haze gate
(thresholds frozen on dev), U3 changed-ground tile vote (3 x 3 tiles, keep a
fix only if most agree).

SELF-IMPROVEMENT LOOP, AFTER PHASE C (up to 3 rounds)
Each round:
1. Take the 5 worst flights per factor. For each, write the cause in one
   line with the logged evidence (realism draws, match scores, filter state).
2. Propose at most 2 fixes for the most common cause. Build each in an
   isolated copy and test it on dev and wave flights only, against the
   clean twin.
3. Keep a fix only if it meets PASS_MARKS.md under every factor and makes no
   factor worse. Then run it through the locked exam and promotion rule as
   usual; the rule decides, not the loop.
4. Turn every new failure into a dev-only regression case (site, loop seed
   and realism draws) in results/swarm/regressions/, so every later round
   and every later system must pass it. Never add it to the exam.
5. Review the round's report before it reaches me: re-check every number
   against the logged results, open the source of any outside claim rather
   than trusting a search snippet, mark what is still unexplained.
6. Write one paragraph: what this round learned and what the next round
   should test.
Stop after 3 rounds, when a round finds nothing new, or at 70% usage,
whichever comes first. The pass marks, the exam, the rule and the sealed
sites never change inside the loop; any change to them comes to me.

S1 CLOSED LOOP (not part of the swarm)
S1's result does not count yet: the no-fix control also held 15 m, and PX4
stayed 4-6 m from our filter's position, so PX4 is rejecting or
under-weighting our fixes. Before S1 resumes: read the EKF2 innovation log of
one pilot flight; set EKF2_AGP0_NOISE to our own sigma and EKF2_AGP0_DELAY to
the measured processing delay (R2's timing work measures the same kind of
delay); then make the no-fix control fail with realistic VIO drift (3% scale,
2 deg heading) over the full 5 minutes. Do this after Phase C, or in the next
usage window.

PERSISTENT MODE (keep going until the problem is solved)
- Keep one research log in the repo: research/LOG.md. It holds the
  open questions, current hypotheses, experiments queued with their
  confirm and rule-out results, and every result so far with its commit.
- Start every round, and every new session or usage window, by reading the
  log. End every round by updating it and choosing the next experiment from
  its queue, highest expected safety gain first.
- When usage reaches 70%, stop launching work, push everything, and write in
  the log exactly where to resume. After the limit resets, resume from the
  log when I say go.
- The goal stays fixed: S1's locked limits (15 m alert limit, integrity
  below 1e-4, 5-minute hold). A round that cannot move toward it says so.
- The same limits hold in every round: exam, scorer, rule and sealed sites
  untouched, failures reported as failures, decisions on them come to me.

USAGE
Last night 8 shards plus S1 and two research agents used the rest of the
5-hour window in about 45 minutes. This run uses 4 shards and no extra
research agents. Keep S1 paused during the run unless I say otherwise.
Report usage when starting and at each check-in, and launch nothing new
past 70%.
```

**What it may use.** Last night’s run went from 38% of the 5-hour limit to 100% in about 45 minutes with 8 shards, the closed-loop session and two research agents all on at once. This brief halves the shards and pauses the rest, so expect the swarm itself to use half to most of one 5-hour window. The self-improvement rounds come on top and may need the next window; the brief stops at 70%. That is an estimate from last night, not a measurement.

## Next experiments after the 11 AM swarm

These five are queued in order of safety gain; each says what result would confirm it or rule it out. The brief’s persistent mode keeps them in a research log, so each round picks up the next one. The test-run review in your project folder queues five more, on the multi-position filter’s weak-match hole, PX4 fusion in S1 and the swarm hang.

1. **Timing lag only hurts in rough flight.** Fly gusty loops with 50 ms lag and with none. Confirmed if the lag adds any hazardous or misleading output, or raises 95% error by more than 1 m; then keep U1 only if it removes that. Ruled out if 95% error moves less than 0.5 m with no hazards.
2. **Blur is the main real failure, as the 2026 study found.** Sweep exposure from 1 to 20 ms with realistic body rates. Confirmed if availability falls more than 5 points or any wrong fix appears at 10 ms or more; then freeze a U2 blur gate on dev. Ruled out if nothing changes up to 20 ms.
3. **Changed ground makes wrong fixes, not just refusals.** Run R3’s world edits. Confirmed if any fix more than 10 m from a perfect match passes the front end; then U3’s tile vote must bring that to 0 for at most 1 point of availability. Ruled out if wrong fixes stay at 0 and the system only refuses more.
4. **The multi-hypothesis filter closes the stuck-match hole under realism too.** Fly it beside the champion on the same flights with 30 and 60 s stuck matches. Confirmed if injected hazards fall by half or more with 0 natural hazards and at most 1 point of availability lost; then take it to the locked exam. Ruled out if any natural hazard appears or the gain disappears under realism.
5. **The system stays honest over water and fog.** Run R4. Confirmed safe if no fix is accepted over featureless ground or fog. If even one is, fixing the noise-floor and contrast gates comes before every other experiment.

## Sources

- [Tobin et al. 2017, Domain Randomization for Transferring Deep Neural Networks from Simulation to the Real World](https://arxiv.org/pdf/1703.06907)
- [Li and Mourikis 2014, Online temporal calibration for camera-IMU systems](https://intra.ece.ucr.edu/~mourikis/papers/Li2014IJRR_timing.pdf)
- [Qin and Shen 2018, Online Temporal Calibration for Monocular Visual-Inertial Systems](https://arxiv.org/pdf/1808.00692)
- [Knowing When You Do Not Know: Sequential Map-Anchored Visual Localization for GNSS-Denied UAV Flight (2026)](https://arxiv.org/pdf/2612.00042)
- [UAV-VisLoc: A Large-scale Dataset for UAV Visual Localization](https://arxiv.org/pdf/2405.11936)
- [Aligning Across Large Gaps in Time](https://ar5iv.labs.arxiv.org/html/1803.08542)
- [LSVL: Large-scale season-invariant visual localization for UAVs](https://arxiv.org/pdf/2212.03581)
- [Season-invariant GNSS-denied visual localization for UAVs](https://arxiv.org/pdf/2110.01967)
- [Image Matching for UAV Geolocation: Classical and Deep Learning Approaches](https://www.ncbi.nlm.nih.gov/pmc/articles/PMC12653950/)
- [LightGlue repository and licences](https://github.com/cvg/LightGlue)
- [MathWorks, Dryden Wind Turbulence Model](https://www.mathworks.com/help/aeroblks/drydenwindturbulencemodelcontinuous.html)
- [PX4 v1.18, Hardware in the Loop Simulation](https://docs.px4.io/v1.18/en/simulation/hitl)
- [PX4 v1.18, System-wide Replay](https://docs.px4.io/v1.18/en/debug/system_wide_replay)
- Project code: `shadybrook/ckd4real`, branch `gnss-denied` at `8bbeeb8`, `s1/closed-loop` at `81254e2`, and `swarm/wave1-0` to `swarm/wave1-7`

## Review rounds

Three review rounds ran on the first draft, the most the loop allows; each one found something.

| Round | What it checked | What changed |
| --- | --- | --- |
| 1 | Every claim against its opened source, plus the swarm’s own flights for motion rates; searched for newer work | Timing claim corrected: wave-1 loops tilt at under 1 deg/s, so a 50 ms lag costs 0.6 to 0.9 m there, not 2.6 m. Added rough flight with Dryden gusts to R2. Added the 2026 sequential study (blur is its main failure; a learned matcher went 1,669 m wrong) and the UAV-VisLoc dataset |
| 2 | Pass marks against how the filter really behaves | R4 mark changed from 100% unhealthy to 0 fixes accepted and 0 hazards, since coasting healthy on dead reckoning is legitimate. Added the self-improvement loop and the usage caveat to the brief |
| 3 | Brief against the doc: shard plan, seeds, pass marks, limits | Seed rule fixed: it asked for fresh seeds and for reusing wave-1 seeds at once. Paired re-flights now keep wave-1 seeds with a separate realism seed; only new sites get fresh seeds |

**Still open:** the usage estimate is scaled from last night, not measured. The 90% cut in stuck-match hazards is one dev stress test of a prototype that is not committed yet. Real tilt rates and camera lag for your build are unknown until you have flight logs.

**Added after review, at your request:** the brief’s persistent mode, which keeps a research log so the work carries on across rounds and usage windows, and the Next experiments queue above.
