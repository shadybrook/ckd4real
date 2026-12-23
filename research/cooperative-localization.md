# Cooperative localization for GNSS-denied drone groups

Research notes for the GNSS-denied navigation software. Written overnight, Dec 22 to 23, 2026, with three rounds of self-review (see the end). Status: research and design sketch only. Nothing here has been coded or run. The same text is saved as gnss/cooperative-localization-research.md in the project folder.

## The short answer

Drones can share position fixes safely, but only under four rules. A drone that receives help must fuse it in a way that stays honest about unknown correlations (covariance intersection or split covariance intersection, not a plain Kalman update). Information should only flow from a more certain drone to a less certain one. A borrowed fix must never make the receiver report a tighter protection level than the sender had. And a borrowed fix should enter your multi-hypothesis filter as one more hypothesis that has to earn its place, rather than overwrite the drone’s own estimate.

The strongest fit for your software is a “first-hand only” design. Each drone shares its own map-matching fixes (not its fused estimate) plus a relative measurement to the neighbour, tagged with where each fix came from. This avoids double counting by construction and keeps a bad fix from travelling more than one hop.

## 1. What the field has done

### 1.1 Classic cooperative localization (robots that see each other)

- **Roumeliotis and Bekey, “Distributed Multi-Robot Localization”** (IEEE Trans. Robotics and Automation, 2002). One Kalman filter over the whole team, rewritten so each robot runs a smaller filter and they exchange data. Exact, but it needs regular all-to-all communication to keep the cross-correlations right. [abstract](https://www-users.cse.umn.edu/~stergios/papers/abstracts/abstract_TRA01.html)
- **Luft, Schubert, Roumeliotis and Burgard, “Recursive Decentralized Collaborative Localization for Sparsely Communicating Robots”** (RSS 2016). Each robot keeps factors of its cross-correlations with every other robot and only talks to the robot it measured. Cheap (one link per measurement) and accurate on the UTIAS dataset, but the authors say the approximation is not provably consistent in general. [paper page](https://www.academia.edu/79150298/Recursive_Decentralized_Collaborative_Localization_for_Sparsely_Communicating_Robots)

Takeaway: exact methods need bookkeeping or bandwidth you won’t have on a radio link between drones. Cheap methods that ignore correlation get overconfident. That is the “double counting” or “data incest” problem.

### 1.2 Fusing without knowing correlations: covariance intersection and relatives

- **Covariance intersection (CI)**, Julier and Uhlmann, “A non-divergent estimation algorithm in the presence of unknown correlations” (IEEE conference proceedings, 1997, vol. 4, pp. 2369–2373; usually cited as the American Control Conference), building on Uhlmann’s 1995 Oxford thesis. Fuse two estimates A and B with a weight w in \[0,1\]: P⁻¹ = w·Pa⁻¹ + (1−w)·Pb⁻¹, x = P(w·Pa⁻¹·xa + (1−w)·Pb⁻¹·xb). The result stays consistent whatever the true correlation is. The price is that it is conservative. [overview](https://en.wikipedia.org/wiki/Covariance_intersection)
- **Inverse covariance intersection (ICI)**, Noack, Sijs and Hanebeck (Automatica 2017; follow-up “New Insights and Properties”, Fusion 2017). Subtracts a bound on the shared information instead of shrinking both. Always at least as tight as CI for the same weight, and still consistent when the shared part is common prior information. [paper](https://isas.iar.kit.edu/pdf/Fusion17_Noack.pdf)
- **Split covariance intersection (SCI)**. Splits each covariance into a part known to be independent (for example fresh measurement noise) and a part that may be correlated. Only the correlated part gets the CI treatment, so it is less conservative than CI. Cros, Amblard, Prieur and Da Rocha (2023) proved it gives the tightest possible safe bound in that setting, and that tuning reduces to one weight between 0 and 1. [paper](https://arxiv.org/pdf/2307.14741)
- **Cros, Amblard, Prieur and Da Rocha, “Fusion of Distance Measurements between Agents with Unknown Correlations”** (2023). Uses SCI for inter-drone distances. The key result for you: when correlations are unknown, *at most one* of the two agents can improve its estimate from a shared distance, and only the one that is less certain along the line between them. This is a mathematical version of “the one with a good lock helps the lost one”, and it says help should never flow back the other way. [paper](https://arxiv.org/pdf/2306.05875)
- **Chang, Chen and Mehta (UCLA), “Resilient and Consistent Multirobot Cooperative Localization with Covariance Intersection”** (arXiv 2021, extended from a 2020 conference paper). Uses ordinary EKF updates for each robot’s own sensing and relative measurements, and CI only when robots exchange estimates. Stays consistent, keeps working when links drop (flat error up to 90% per-link failure in their tests), and stays close to the centralized filter on UTIAS. It handles lost messages, not faulty robots. Code: [git.uclalemur.com/kjchen/tro2020](https://git.uclalemur.com/kjchen/tro2020/tree/master/v3). [paper](https://arxiv.org/pdf/2108.08789)
- **Khosravi, Ventura and Basiri (IST Lisbon), comparison of five cooperative localization methods** (IEEE, 2026). In Gazebo with two robots, the plain joint filters had the lowest error but were badly overconfident (consistency score around 30 to 40 against a bound near 2). CI was the most balanced, with near-ideal consistency for about 31% more error and the highest compute cost. Small study (five runs per condition), but it matches what the theory predicts. [paper](https://arxiv.org/html/2603.09886)
- **Channel filter**, as analysed by Makarenko, Brooks, Kaupp, Durrant-Whyte and Dellaert, “Decentralised Data Fusion: A Graphical Model Approach” (Information Fusion 2009). Each link remembers what it has already passed, which makes fusion exact with no double counting, but only if the communication graph is a tree (and, for moving targets, only at full communication rate). Worth knowing as the exact option if you ever fly a fixed leader-and-followers pattern. [paper](https://dellaert.github.io/files/Makarenko09fusion.pdf)
- **Tian, Hao, He and Yao, “Consistent Distributed Cooperative Localization: A Coordinate Transformation Approach”** (arXiv 2023, revised later). Shows another source of overconfidence: heading looks observable when it isn’t. Relevant if you ever share heading, less so for position-only sharing. [paper](https://arxiv.org/pdf/2303.01205)

### 1.3 Closest match to your setup

- **Hou, Xue, Chen, Xu, Jiang and Niu, “Consistent-Innovation-Aided Distributed Cooperative Localization for Multi-UAV Navigation in GNSS-Denied Environments”** (Remote Sensing, July 2026). Drones fuse UWB ranges between each other with their own scene-matching, altitude and magnetic sub-filters in a federated filter. Each drone keeps only its own state and uses a conservative approximation instead of tracking cross-correlations. They report 27% lower position error than flying alone, about the same accuracy as the exact method with about 91% less radio traffic, and bounded error at 20% packet loss. This is the nearest published design to yours (map matching plus ranging), so it is the first paper to read in full. No code found. [paper](https://www.mdpi.com/2072-4292/18/14/2286)
- **Panzariu, “Cooperative Drift Mitigation for UAV Swarms in GNSS-Denied Environments”** (TU Delft bachelor’s thesis, June 2026). A simple Python simulation of distributed graph optimization. Its honest negative results are useful: sharing helped with poor sensors (2.5 m vs 5.8 m error) but slightly hurt with good sensors and on straight paths, and most of the gain came going from 2 to 4 drones. [thesis](https://repository.tudelft.nl/file/File_a92d9453-ad47-4b24-a1f5-c9a0f17712db)

### 1.4 Relative measurements between drones

- **UWB ranging.** Survey by Shule, Martínez Almansa, Peña Queralta, Zou and Westerlund (2020): tens of centimetres or better, about 60 m line-of-sight for common modules, two-way ranging avoids clock sync, and non-line-of-sight bias is the main failure. [survey](https://arxiv.org/pdf/2004.08174)
- **Omni-swarm**, Xu et al. (HKUST, IEEE T-RO 2022). Fisheye stereo, visual-inertial odometry, UWB and visual detection of other drones, fused in a graph. About 6 to 7 cm relative error indoors and 1.9 m global drift over a 235 m outdoor run. Its outlier handling is a good template: drop UWB above 37° elevation (airframe blocks it), reject ranges more than 0.3 m off the current estimate, and use pairwise consistency maximization (PCM) plus a Huber loss in the back end. Turning outlier rejection off made results two to four times worse. Code and data: [github.com/HKUST-Aerial-Robotics/Omni-swarm](https://github.com/HKUST-Aerial-Robotics/Omni-swarm). [paper](https://arxiv.org/abs/2103.04131)
- **Decentralized visual-inertial-UWB relative estimation**, Xu et al. (HKUST, about 2020). Earlier, simpler version: about 7 cm relative error with two drones. [paper](https://arxiv.org/pdf/2003.05138)
- **D²SLAM**, Xu, Liu, Chen and Shen (HKUST, 2022–2024). Splits “near field” (precise relative states of nearby drones) from “far field” (global consistency). Useful framing for you: neighbours mostly need relative accuracy, the group needs a shared absolute frame. [paper](https://arxiv.org/abs/2211.01538)
- **UVDAR**, Walter, Saska et al. (CTU Prague MRS group). Blinking ultraviolet LEDs and UV-filtered fisheye cameras give bearing and distance to neighbours, with drone IDs from the blink pattern. Open source (BSD-3, ROS 1). [github.com/ctu-mrs/uvdar](https://github.com/ctu-mrs/uvdar)
- **Lei et al., “Relative Localization of UAV Swarms in GNSS-Denied Conditions”** (about 2025). Ranges from the radio link itself (no extra ranging hardware), clustering and MDS for large swarms. Simulation only. [paper](https://arxiv.org/pdf/2509.04412)

### 1.5 Collaborative SLAM (sharing maps rather than fixes)

- **Swarm-SLAM**, Lajoie and Beltrame (IEEE RA-L 2023). Decentralized, sparse communication, prioritizes which inter-robot loop closures to compute. Open source: [github.com/MISTLab/Swarm-SLAM](https://github.com/MISTLab/Swarm-SLAM). [paper](https://arxiv.org/abs/2301.06230)

You already have an absolute reference (archive imagery), so full collaborative SLAM is more than you need. Its outlier tools (PCM, robust losses) are the reusable part.

### 1.6 Keeping a bad fix from spreading

- **Wu, Ma and Zhang, “Decentralized Cooperative Localization with Fault Detection and Isolation in Robot Teams”** (Sensors, 2018). Each robot measures how much an update moves its belief (KL divergence before and after). A big jump flags a fault. Per-measurement residuals then form a signature that points to the faulty robot. They added a check that compares two robots’ views of a third robot. Without fault isolation, impulse faults made the team diverge. [paper](https://www.ncbi.nlm.nih.gov/pmc/articles/PMC6209876/)
- **Vijay, Pant, Cho, Guo, Goppert and Hwang (Purdue), “Range-based Multi-Robot Integrity Monitoring Against Cyberattacks and Faults: An Anchor-Free Approach”** (2024, submitted to IEEE). Uses inter-drone ranges to find which drones’ positions are wrong, by finding the sparsest set of position errors that explains the range mismatches. Distributed (ADMM), no trusted anchors. Tested on 20 simulated drones with 6 spoofed, and on 4 real Crazyflies plus 3 PX4 SITL drones, where it flagged both spoofed drones. No code released. [paper](https://arxiv.org/html/2408.11155v1)
- **Tasooji and Parasuraman (University of Georgia), “Distributed Fault-Tolerant Multi-Robot Cooperative Localization in Adversarial Environments”** (arXiv 2025). Drops any neighbour measurement whose innovation exceeds a threshold, then fuses the rest with a distributed cubature Kalman filter. Tested with 17 robots on the Robotarium. It doesn’t use CI or report detection rates, so it shows the simple gate, not proof that the gate is enough. [paper](https://arxiv.org/html/2507.06750)
- **Dev, Madhwal, Shevelo, Osinenko and Yanovich (Skoltech), “SwarmRaft”** (arXiv 2025). Each drone’s reported position is checked against its neighbours’ ranges, and drones vote it out if the mismatch is too big. Flagged drones are re-located from trusted neighbours, or fall back to inertial navigation if too few remain. It needs at least 2f + 1 drones to tolerate f bad ones, which is a useful sizing rule for rule 4 below. Python simulation only. [paper](https://arxiv.org/html/2508.00622v2)
- **Nayak and Barth (UC Riverside), “The Role of Integrity Monitoring in Connected and Automated Vehicles”** (2025). Survey of car-to-car work. Its main finding matters for you: protection levels for cooperative positioning are almost unstudied. Nobody has a standard for how a shared fix should change a receiver’s protection level. [paper](https://arxiv.org/html/2502.04874v2)

## 2. How this could fit your software

What I’m assuming about your current system, from the GNSS-denied Claude Code session: each drone runs visual map matching against archive imagery, feeds a multi-hypothesis integrity filter (MHT) that reports a position, a sigma and a protection level, holds back fixes whenever it isn’t healthy, masks terrain that changes between archive years, and passes the result to PX4 v1.18 EKF2 in dead-reckoning mode with odometry on. Your test metrics are hazardously misleading information (HMI: error above the protection level while healthy, which must stay at 0) and misleading information (MI).

### 2.1 What each drone broadcasts

Share first-hand evidence, not fused beliefs.

1. **Own map-matching fixes**, only those the sender’s own filter accepted: position, covariance, match score and margin, archive tile and year, the ground-stability mask result, and a unique fix ID (drone ID plus counter).
2. **Sender’s health summary**: healthy or not, current protection level, whether the MHT has one dominant hypothesis or several live ones.
3. **Odometry increment since that fix**, so the receiver can carry it forward to the current time with honest uncertainty growth.

Relative measurements (UWB range, camera or UV bearing to the neighbour) are made by the receiver or the pair and tagged with both drone IDs.

Why first-hand only: if B only ever fuses A’s own satellite fixes, and never A’s fused estimate, B can never receive its own information back through A. Two extra rules close the remaining gaps: a drone never rebroadcasts a borrowed fix (so if A later gets lost and borrows from B, it can’t get its own fix back), and a receiver ignores a fix ID it has already used. With those, double counting can’t happen and a bad fix travels at most one hop. If you later want relaying, carry a provenance list (the fix IDs behind an estimate) and use CI or SCI whenever two lists may overlap.

### 2.2 How the receiver turns it into a “borrowed fix”

For lost drone B and helper A:

- Borrowed position for B = A’s fix carried forward by A’s odometry + the relative vector from A to B.
- Range alone gives only a distance, which is a ring. You need bearing (camera or UVDAR), or ranges from two or more helpers, or several ranges over time while both drones move, to pin down the direction.
- Borrowed covariance = A’s fix covariance + A’s odometry growth + relative measurement noise + a timing term.
- Fuse it with split covariance intersection. The relative measurement noise is the independent part. A’s fix covariance is the possibly correlated part, because A and B may have matched the same archive tile and B may have used A’s fixes before.
- Only fuse along directions where A is more certain than B (Cros et al.). In practice: skip the update when A’s sigma along the A–B line isn’t clearly smaller than B’s.
- Shared archive error is the correlation SCI can’t remove. If the archive imagery itself is shifted at a site (your per-site archive-year checks showed large shifts at some sites, such as ozarks), every drone matching that imagery is wrong the same way, and sharing can’t fix it. Count that as part of the correlated term, and prefer helpers whose fixes came from a different archive year or tile.

### 2.3 Health and protection level rules

These keep the “never confidently wrong” promise.

1. **Sender gate.** A broadcasts a fix as helper-grade only when A is healthy, its protection level is below a set limit, its MHT has one dominant hypothesis, and the fix’s terrain passed the ground-stability check.
2. **Hypothesis, not overwrite.** B adds the borrowed fix to its MHT as a new hypothesis (or as evidence for an existing one) and runs the same tests it uses for its own fixes. A borrowed fix can raise B’s confidence only by surviving like any other fix.
3. **Protection level floor.** B’s protection level from a borrowed fix can’t be smaller than A’s protection level plus a bound on the relative measurement and timing error. Help can make a lost drone usable, but never tighter than its helper.
4. **Two independent sources to go healthy.** (SwarmRaft’s sizing rule applies: tolerating one bad helper needs at least three drones that can check each other.) If borrowed fixes are B’s only absolute evidence, B needs either two helpers whose fixes came from different archive tiles, or one helper plus a later own fix that agrees, before B reports healthy. With one helper only, B can use the fix for navigation but keeps a “borrowed, unconfirmed” flag. This guards against a common-mode failure: two drones over the same shifting dunes, matching the same wrong tile.
5. **Cross-check the helper.** When B has ranges to two or more neighbours, check each neighbour’s broadcast position against them. A neighbour whose fixes keep disagreeing with the ranges is marked untrusted for a cooldown period, in the spirit of Wu et al. and Vijay et al.
6. **Belief-jump check.** If a borrowed fix moves B’s estimate by more than a set number of sigmas, treat it as suspect, even if it passes the gate. Large covariance on a lost drone makes ordinary innovation gates weak, so this extra check matters most exactly when B is most lost.
7. **Range outliers.** Copy Omni-swarm’s simple rules: drop UWB ranges at steep elevation angles, reject ranges far from the prediction, and treat non-line-of-sight bias as the expected failure, not noise.

### 2.4 Where it lives relative to PX4

Keep it all inside your filter. PX4 EKF2 should keep seeing one stream of external position from your software, in the dead-reckoning setup you already require, so none of the PX4 safety findings change. The radio link between drones can carry small messages (a fix is well under 100 bytes), sent a few times a second.

## 3. A simple simulation test

Stage 1 runs in your existing software-only harness, before touching PX4.

**Setup**

- Three or four virtual drones on paths 30 to 80 m apart, flown over the same ground at the same time, so they can range to each other.
- Pick routes that straddle good and poor ground. For example, use your sites where your own fixes are often available (west\_texas, garden\_city) next to ones where they almost never are (black\_rock\_playa, louisiana\_marsh). If your sites can’t be placed side by side, a simple stand-in is to switch off one drone’s matcher for a stretch of the flight.
- Simulated UWB: about 0.1 m noise, 5% of ranges with a positive non-line-of-sight bias of 1 to 5 m, no ranges beyond 100 m or above 37° elevation.
- Optional bearing: about 1° noise when the neighbour is in view.
- Messages: random delay up to 200 ms and 20% loss.

**Configurations to compare**

1. No sharing (today’s baseline).
2. Naive sharing: plain Kalman update with the borrowed fix. Expected to look good on error and fail on consistency, which shows why the rules exist.
3. CI or SCI fusion without the health rules.
4. Full design: SCI plus rules 1 to 7.

**Faults to inject** (reuse your existing injection types)

- Helper A’s fix stuck 40 m off for 10, 30 and 60 s.
- A slow drift on A’s fixes.
- Both A and B matching the same wrong archive tile (common mode).
- A UWB range biased by 5 m for 20 s.
- A forced ping-pong loop where A and B exchange estimates every cycle (only meaningful for configurations 2 and 3, since configuration 4 never shares fused estimates).

**What to measure**

- HMI frames on every drone, including drones that only received a bad fix. Pass mark: 0, same as today.
- MI frames on the receiving drone caused by the helper’s fault. Pass mark: far fewer than in configuration 2.
- Healthy availability of the lost drone, the main benefit.
- Consistency (NEES) against the usual chi-square bounds, to catch overconfidence even when no HMI happens.
- Largest error divided by protection level, as you already report.

**Pass criteria for stage 1:** HMI stays at 0 in every run, consistency stays within bounds at least 95% of the time, the lost drone’s healthy availability rises clearly over the baseline, and no injected helper fault makes a receiver report healthy while wrong.

**Stage 2** moves to PX4 multi-vehicle SITL with Gazebo, which starts each vehicle with its own instance number, for example `PX4_GZ_STANDALONE=1 PX4_SYS_AUTOSTART=4001 PX4_GZ_MODEL_POSE="0,1" PX4_SIM_MODEL=gz_x500 ./build/px4_sitl_default/bin/px4 -i 2`. [PX4 docs](https://docs.px4.io/v1.18/ko/sim_gazebo_gz/multi_vehicle_simulation) (the page fetched was the Korean-language v1.18 copy; the English one should match). The closed-loop target can stay as today: within 15 m for 5 minutes with GNSS off, now for the lost drone too.

## 4. Open questions

- Does sharing help at all on your good sites? The TU Delft thesis found it slightly hurt when sensors were already good, so the gate in section 2.2 may need to switch sharing off there.
- What ranging hardware would the real drones carry? UWB is cheapest and best studied. A camera-based bearing needs the neighbour in view.
- How far apart will drones fly? Most UWB results assume tens of metres.
- Can the drones share a time base well enough? Timing error turns directly into position error at flight speed.
- Is a common-mode archive error (two drones fooled by the same tile) common on your poor sites? Your existing per-site data could answer this before any coding.
- Nobody has published a standard for protection levels in cooperative positioning, so rule 3 is my proposal, not an established method.

## 5. Next experiments

Ranked by how much each would tell you for the least work. Each one says what would confirm or rule it out, so the next round can pick up from here.

1. **Check how often your drones would be fooled together.** Using your existing per-site match logs, take pairs of simulated drones 30 to 80 m apart and count how often both have a wrong match from the same archive tile at the same time. No new code beyond a script over existing logs. Confirms the design if common-mode wrong matches are rare (well under 1% of frames on your poor sites), so rule 4 can stay as written. Changes it if they’re common on dunes or other unstable ground: then borrowed fixes must come only from helpers on stable ground, or not at all on those sites.
2. **Software-only test with two drones and a perfect relative vector.** Configurations 1, 2 and 4 from section 3, with the relative vector given exactly. This isolates the fusion and health rules from ranging problems. Confirms if naive fusion shows HMI or overconfidence while the full design keeps HMI at 0 and raises the lost drone’s healthy availability. Rules it out if the full design gives little or no availability gain (the rules are too strict) or any HMI appears (the rules leak). Either way it points to which rule to change.
3. **Add realistic UWB, range only.** Same test with range instead of a full vector, including the non-line-of-sight bias. Confirms if a range plus motion over a few seconds is enough to recover the direction and still help. Rules it out if range alone almost never passes the gates: then plan on a bearing sensor (camera detection or UV markers, as in UVDAR) or require two helpers.
4. **Read Hou et al. (2026) in full and compare its conservative innovation approximation with SCI.** Pure reading. Confirms SCI if their approximation is looser or has no consistency proof. Changes the plan if theirs is provably safe and cheaper: then try it in experiment 2 as configuration 5.
5. **Fault-spread test.** Add the stuck-fix, drift and common-mode faults from section 3 to the two-drone test, then to three drones. Confirms if no injected helper fault ever makes a receiver report healthy while wrong, and the cross-check (rule 5) flags the bad helper within a few seconds once three drones are flying. Rules it out if a fault slips through: record which rule it got past, tighten that rule, and rerun.

## Review rounds

I read the first draft as a critical reviewer three times. Each round checked claims against the sources themselves (not search snippets), looked for stronger or newer work, and noted weak spots.

- **Round 1.** Rechecked every citation against its source. Fixed three dates (Chang et al. is arXiv 2021, Tian et al. is arXiv 2023, and the CI paper’s venue is now given with page numbers). Confirmed the split covariance intersection description and added its optimality result. Searched for newer fault-tolerance work and added two 2025 papers (Tasooji and Parasuraman; SwarmRaft). Found a gap in the design: a lost drone could later pass a borrowed fix back to its original helper, so I added the “never rebroadcast” and “ignore repeated fix IDs” rules.
- **Round 2.** Looked for exact alternatives to CI and added the channel filter, with its limit (tree-shaped links only). Spotted a correlation the draft ignored: errors in the archive imagery itself are shared by every drone matching it, so I added that to section 2.2 and to rule 4.
- **Round 3.** Searched for work closest to your setup and found Hou et al. (2026), which combines scene matching with UWB sharing between drones. It’s now the first paper to read in full. Also added the TU Delft thesis, whose finding that sharing can hurt with good sensors became a new open question. A fourth round wasn’t needed, since round 3 found little beyond those two.

What I couldn’t check: I didn’t open the UCLA code repository or the Omni-swarm and Swarm-SLAM GitHub pages themselves, only the papers that link them. Venues for a few preprints are taken from their DOIs, not stated on the page.
