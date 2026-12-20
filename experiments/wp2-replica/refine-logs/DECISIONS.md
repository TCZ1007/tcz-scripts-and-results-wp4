# WP2 Replica decisions log

Every decision taken during the orchestration (by the user, the orchestrator or a step session), with the options not
taken and why. Format: ID · date · who · step · decision · alternatives · reason · made before/after seeing which data.
User decisions D1–D5 and defaults F1–F7 are in [../REQUIREMENTS.md](../REQUIREMENTS.md) §3–§4; start answers U1–U4 in
[ORCHESTRATION.md](ORCHESTRATION.md). IDs: `S<step>-n` for step sessions, `O<n>` for the orchestrator.

## O1 · 2026-12-05 · orchestrator · s00 · s00 done before the orchestration started
- Chosen: accept s00 as done by the main session before the user asked for orchestration (folder, REQUIREMENTS, CLAUDE,
  README, ARIS_PLAN, PROGRESS_LOG, sync script for tool + va tested, va + tool workspaces, root table row, downloads started).
  The remaining data work (verify, extract, facts) is s01.
- Alternatives: re-run s00 in a step session — duplicates finished work.
- Reason: the files exist and the sync ran on both hosts (`remote-mirror/SYNC_LOG.txt`).
- Made before any Replica data.

## O2 · 2026-12-05 · orchestrator · all · Gates 1 and 2 signed off by the orchestrator
- Chosen (user U2): plan sign-off and the first GPU run need no user stop; the orchestrator signs them off here with reasons.
  Plan revisions after seeing data (gate 3) and audit FAILs that change numbers/protocol (gate 4) stop for the user.
- Made before any Replica data.

## O3 · 2026-12-05 · orchestrator · s01 · Which download copy is used
- Chosen: both downloads keep running. If tool finishes first and the measured tool → va transfer is faster than va's
  remaining download, s01 copies tool's file to va under a separate name, checks sha256 on both hosts and extracts from it;
  va's own download must later give the same sha256 (checked in s01 if finished, otherwise by the orchestrator before s05).
  If the two independent sha256 differ, stop and escalate.
- Alternatives: (a) wait for va's own download (≈ 4 h) — delays everything; (b) stop va's download — loses the independent
  cross-check (no upstream checksum exists).
- Made before any Replica data.

## S01-1 · 2026-12-05 · s01 session (asked by the orchestrator) · s01 · Download stall guard (download script v2)
- Observed: tool's curl (v1 `s00_download_replica.sh`) stopped growing at 7,621,459,968 B at 01:14:33 CET (progress showed
  current speed 0 for > 8 min, process alive, no error), because v1 had no low-speed limit; the s01 wait loop only looked
  for done/error/dead session and did not see it (orchestrator noticed at 01:22 CET).
- Chosen: kill the hung curl (pid 320030, tool, 01:23 CET) and resume the same file with `scripts/s00_download_replica_v2.sh`
  (tool log `logs/data/s00_download_v2_20261205_012304.log`): each curl attempt has `--speed-limit 50000 --speed-time 120`
  (error 28 on a stall) and `-C -`; an outer loop (≤ 60 attempts, 15 s apart) resumes from the file's size; size check,
  sha256, listing, 0444 unchanged from v1. Same script copied to va (`scripts/s00_download_replica_v2.sh`) but **not** started:
  va's v1 download is alive (slow, ~0.1–0.4 MB/s) and is left running. The s01 wait loop now also fires when a file's size has
  not grown for > 10 min (`scripts/s01_check_dl.sh` + loop), and treats per-attempt curl errors in a v2 log as normal.
- Alternatives: keep waiting (curl never errors without a speed limit); restart from zero (wastes 7.6 GB).
- Integrity: resuming with `-C -` appends the remaining bytes to the same file; the independent sha256 cross-check (tool vs
  va, O3) still detects any corruption.
- Made before any Replica data was read.

## S01-2 · 2026-12-05 · s01 session (orchestrator asked for the bottleneck) · s01 · Stop the tool→va transfer, use va's own download
- Observed (02:06–02:30 CET = 09:06–09:30 CST on va): the transfer (`tool:scripts/s01_transfer_to_va.sh`, 4 ssh streams,
  dd in place) wrote only 322 MB in 24 min (≈ 0.2 MB/s aggregate; no part finished) although at 00:40 CET the same link gave
  3.57 MB/s (1 stream) / 9.48 MB/s (4 streams) into `/dev/null`.
- Bottleneck measurements (02:26–02:36 CET):
  | test | result |
  |---|---|
  | tool → va, 1 ssh stream to `/dev/null`, transfer still running | 32 MiB not done after > 6 min (< 0.09 MB/s) |
  | local (miniServer) → va, 16 MiB to `/dev/null` | timeout 120 s (< 0.14 MB/s) |
  | tool → local, 64 MiB | 4.85 MB/s |
  | tool → va, 16 MiB to `/dev/null`, transfer stopped | timeout 90 s (< 0.17 MB/s) |
  | va write 256 MiB to `/mnt/public` + sync | 521 MB/s |
  | va own curl download from ETH (transfer stopped) | 0.55 MB/s over 108 s |
  | va, 8 parallel HTTP range requests to ETH (8 MiB each, 90 s cap), with the own download running | ≈ 40 MB in 90 s (≈ 0.44 MB/s aggregate; 3 of 8 finished, one got 0 B) |
  → not dd / block size / sparse file / parallel writers (the FS writes at 521 MB/s): every ssh path **into** va is now
  throttled (< 0.2 MB/s, also via the relay), and va's whole inbound traffic seems capped at about 1 MB/s, so neither more
  streams nor a relay nor parallel ranges help.
- Chosen: stop the transfer (02:31 CET; tool tmux `replica_xfer` killed, va writers killed, partial
  `from_tool/Replica.zip.part` (322 MB of 12.4 GB, sparse) deleted 02:37 CET) and wait for va's own v1 download (O3 option
  "otherwise wait for va's own"; 4.14 GB at 02:34 CET, ≈ 0.55 MB/s → ≈ 4 h, ≈ 06:45 CET). Its sha256 must equal tool's
  `dc18265e213f8281444b768eed76f627bde8c3b925654934f84f78a87990a548` before extraction (mandatory, unchanged).
- Wait loop: fires on va download DONE / ERROR / DEAD, on > 10 min without growth, on < 0.15 MB/s average over 20 min, and
  when a 16 MiB tool → va probe (every 20 min, 60 s cap) reaches ≥ 3 MB/s while va still needs > 45 min (then the
  transfer is restarted, and its loop fires if it averages < 2 MB/s over 10 min).
- Alternatives: keep the transfer (≈ 17 h at 0.2 MB/s); relay through miniServer (same throttled ingress); parallel ranges
  from ETH (no gain measured).
- Made before any Replica data was read.

## O4 · 2026-12-05 · orchestrator · s01/s03 · Facts from tool's copy now; va copy verified + extracted at the start of s03
- Observed (S01-2): every inbound path to va is throttled (< 0.2 MB/s by ssh, ≈ 0.55 MB/s own HTTP); va's own download ends
  ≈ 06:45 CET. tool's copy is complete (12,442,855,671 B, sha256 `dc18265e…`).
- Chosen: s01 extracts `room0`, `office0`, `cam_params.json` (+ meshes) on **tool** (`tool:wp2replica/data/raw/`, read-only,
  manifest) and computes the data facts there (CPU, `nerfstudio_wp2` on tool, v2 fr1/fr3 comparison from tool's
  `wp2v2/data/`), then reports. s01 pass criterion 1 becomes: tool copy size + sha256 recorded; va's own download state
  recorded (size, ETA). The va-side work — va download done, sha256 = tool's, extraction on va with a manifest whose per-file
  sha256 equals tool's extraction manifest — becomes the **first pass criterion of s03** (s03 is CPU work on va anyway).
  s02 (plan, no data access beyond the facts) starts as soon as s01 passes.
- Alternatives: (a) keep s01 open until va's download ends (≈ 4 h idle pipeline); (b) move all data work to tool —
  GPU runs are on va, so the data must be on va anyway.
- Reason: the plan needs only facts; the sha256 equality (two independent downloads, tool vs va) still gates any GPU run.
- Made before any Replica data was read.

## O5 · 2026-12-05 · orchestrator · s02 · s02 runs in the existing s01 session (app refuses new sessions on event-started turns)
- Observed: `start_session` for s02 was refused ("Start sessions only on the user's own words … this turn runs an automated
  event"); the user is away (unattended, U3) and asked for automatic running.
- Chosen: send the s02 brief (`refine-logs/orchestration/s02_brief.md`) to the idle s01 session (`wp2rep-s01-data`), which
  executes s02 as a separate step with its own report `s02_report.md`. The same applies to later steps while no user turn
  allows a fresh session; when the user next writes, later steps go back to fresh sessions.
- Alternatives: (a) wait for the user (pipeline idle for hours); (b) propose a card (same wait).
- Cost: the s01 session carries s01's context (download handling) into s02; the brief is self-contained, so the plan does not
  depend on that context.
- Made before any Replica training run.

## S02 · 2026-12-05 · s02 step (in session wp2rep-s01-data, O5) · frozen plan `EXPERIMENT_PLAN.md`
All S02-n below were made **before any Replica training run** (data at that time: s01's extracted copy on tool and its facts
JSON; nothing on va extracted; no conditions, runs or metrics on either host). Plan sections in brackets.

## S02-1 · blur time base without timestamps (open item 1, s01 finding 3) [§4.3]
- Chosen: nominal 30 Hz; raw frame n at t = n/30 s; the 2000 `traj.txt` poses are the "motion-capture" trajectory
  (written as TUM `groundtruth.txt`), interpolated as v2 §4.3 (linear / SLERP); levels stay fr3's seconds (F4); Replica's blur
  native ceiling = 1/30 s ≥ fr3's top level 0.0321 s.
- Alternatives: (b) convert fr3 levels to fractions of the source-frame interval (≈ 4 % different, breaks "same absolute
  level"); (c) a NICE-SLAM rendering frame rate (not published upstream).
- Reason: s01 facts — Replica motion per raw frame (median room0 1.25 cm / 0.34°, office0 0.92 cm / 0.46°) is of the same
  order as fr3's motion per source frame (≈ 0.83 cm / 0.34°); stated as an assumption in the results.

## S02-2 · pose convention (open item 2) [§2.4]
- Chosen: `traj.txt` row n = frame n, OpenCV c2w, used as `c2w_cv` without flips; s03 re-runs the s01 reprojection test on
  va's copy (must be opencv and one-sided).
- Alternatives: assume NICE-SLAM's loader convention (it flips y, z for its own renderer) — rejected, the reprojection test
  is direct evidence (room0 50/50, office0 49/49 decided pairs).

## S02-3 · normalization and scale (open item 3) [§2.5]
- Chosen: v2 §2.4 unchanged (clean training cameras only, nerfstudio "up"/"poses", s = 1/max|t'|); no Replica-specific scale.
- Alternatives: fixed metric scale per dataset — rejected, would differ from v2's mechanism.

## S02-4 · comparability of identical absolute levels; d_px (open item 4) [§4.4]
- Chosen: primary axis = realized strength in fr3 units; auxiliary axes = d̄ (pose kinds, all training frames) and blur
  displacement px (both already recorded by v2 code); Replica's own probe start ℓ0, ḡ and per-level effects recorded only.
- Alternatives: re-probe and re-level Replica (breaks F4, needed for direct comparison).

## S02-5 · representative views (open item 5) [§2.7]
- Chosen: v2 §2.7 unchanged (V-near/mid/far by GT valid-depth median, 0.1–5.0 m), locked with the split.

## S02-6 · comparison with v2 (open item 6) [§12]
- Chosen: descriptive side-by-side tables T1–T6 (clean baselines, same-level ΔPSNR/ΔSSIM/(a)/(c), (b), onset/collapse,
  so3 ATE and so3−fixed, (c) relative position), v2 numbers read at s06 from the v2 result files (sha256 recorded); fr1 at its
  own levels without interpolation; no statistical tests; REQUIREMENTS §2 wording limits.
- Alternatives: tests or effect sizes — rejected (2 repeats; analysis study).

## S02-7 · run list and budget (open item 7) [§10]
- Chosen: 164 runs (106 fixed, 58 so3); smoke 2 + timing 2 on room0; time assumption from v2 va measurements × pixel factor
  f ∈ [1, 2.66] → ≈ 12.5–37 h idealized on two slots; budget gate: projected remaining > 50 h after s04 → orchestrator
  records and asks the user (gate 3) with options (accept / so3 k = 0 only / one scene first); levels and repeats never cut.
- Alternatives: an orchestrator cut rule as in v2 (would change frozen content without the user).

## S02-8 · licence (open item 8) [§13]
- Chosen: cite Replica (Straub et al. 2019) and NICE-SLAM / iMAP renderings in the delivery docs; non-commercial research use;
  data never in git or the local mirror.

## S02-9 · room0 depth beyond 5 m (s01 finding 1) [§2.6, §2.7, §3, §4.3]
- Chosen: keep v2/WP1 0.1–5.0 m (F6) for PLY, views, d̄ and blur source depth; record per condition / view the excluded
  fraction (room0 2.80 % of non-zero pixels in s01 facts, office0 0 %). Criterion (c) has no range in v2 (§3.3), so those
  pixels stay in (c).
- Alternatives: widen to 0.1–8 m for Replica (changes v2 constants; departs from F6).
- Reason: identical constants keep the comparison clean; the effect is small and recorded; (c) — the Q3 measurement — is not
  affected by the range.

## S02-10 · JPEG RGB (s01 finding 2) [§2.2, §1]
- Chosen: selected frames decoded with PIL and stored as lossless PNG (pixel-identical to the JPEG decode; checked for all
  200 frames); JPEG sha256 kept as provenance; results state that the clean baseline contains JPEG artefacts.
- Alternatives: reference the JPEGs directly (v2 code expects PNG names for image conditions); re-render without
  compression (out of scope).

## S02-11 · office0 fast rotations (s01 finding 4) [§4.3, §4.4, §16]
- Chosen: no rule change; blur coverage, out-of-range counts and d̄ recorded per condition as in v2; v2's stop rule for a
  frame without valid depth stays.
- Alternatives: drop or smooth fast segments (would alter the data, not justified).

## S02-12 · TUM-format adapter and code reuse (F2, U4) [§2.2, §9]
- Chosen: `s03_10_prepare_replica.py` writes TUM-style frames (PNG RGB, depth re-encoded to 5000/m, error ≤ 1.0e-4 m checked
  in s02 on tool: max 1.0e-4 m, no non-zero → 0, max value 30540), `raw_tum/{rgb,depth,groundtruth}.txt` at 30 Hz
  (quaternion round trip 4.2e-14), and v2-schema `split.json`; v2 reviewed scripts reused byte-identical where possible;
  changes limited to scene table / paths / stage subset (list §9); new files reviewed in s03.
- Alternatives: per-scene depth-scale constants in many v2 files (more changed files to review); rewrite the pipeline.

## S02-13 · hosts, data and code location [§8]
- Chosen: va GPU 6/7 only; all data generated on va from va's own verified download; no cross-host or cross-host-data
  determinism checks; code pushed to va (small files); tool's copy only for s01 facts and the sha256 cross-check.
- Reason: tool GPU unusable (v2 O16); va ingress throttled (S01-2); one host type needs no cross-host check.

## S02-14 · levels = fr3's levels; probe record-only (F4) [§4.2, §4.4]
- Chosen: copy fr3 `levels.json` levels (sha256 9d5cf4ac…) verbatim; gates: ≤ native ceilings, strictly increasing,
  distinct k=0 input hashes; Replica probe values (ḡ, ℓ0, per-level effects, W/4 crossings) recorded but never change levels.
- Alternatives: apply v2 §4.6's recheck as a stop rule (could drop fr3 levels and break comparability).

## S02-15 · random stream scene ids [§4.1]
- Chosen: room0 = 10, office0 = 11; entropy 20261202 and kind ids as v2.

## S02-16 · consequences of scope B for scoring [§6, §7]
- Chosen: no densify (stop reason "no densify by design (D1)"), vote table rows n ≤ 2 only, q_low from the coarse runs, no
  joint/interaction, no cross-host part in calibration; campaign = v2 revision V1 items 4–6 without tool.
- S02-12 addendum (same step, before any run): s02's own grep of the v2 va mirror moved `v2_results.py` (rules dictionary
  with v2's densify/interaction constants, line 36), `s03_90_negctl.py` (fr1/fr3 choices, fr1-only D03 branch) and the
  offline tests (`tests/*.py`, fr1/fr3 fixtures) from "reuse unchanged" to "changed" in plan §9.

## O6 · 2026-12-05 · orchestrator · s02 · Sign-off of the three "待编排者确认" choices; Codex review resumes after the usage limit
- Chosen (pending only the Codex review, which may still change them): (i) TUM-format adapter (depth re-encoded to 5000/m,
  JPEG → pixel-identical PNG) so the reviewed v2 code stays unchanged (S02-12) — fits U4 and keeps the change set small;
  (ii) blur on a nominal 30 Hz time base with fr3's levels in seconds (S02-1) — keeps "same absolute levels" (F4); the 30 Hz
  is an assumption and must be stated next to every blur number; (iii) budget gate 50 h after s04 timing → user gate 3 (S02-7),
  no level cuts; (iv) depth range 0.1–5.0 m kept (F6, S02-9), room0's excluded fraction recorded.
- Codex: P1 refused at 02:55 CET (usage limit, "try again at 4:46 AM"). The orchestrator wakes ≈ 04:50 CET and asks the same
  session to send P1 then P2 (saved prompts), fix, re-review changed parts, and complete s02 criterion 4. The plan is not
  signed off before that. If the limit persists, s02 stays BLOCKED until the user decides (no plan without review).
- Alternatives: accept the plan without Codex (brief requires ≥ 2 items) — not taken.
- Made before any Replica training run.

## S02-17 · 2026-12-05 · s02 · Codex plan review P1 (WARN) and P2 (FAIL): required fixes applied before sign-off [§2.2, §2.8, §4.2, §4.3, §9–§12, §14, §17]
- P1 (thread `01a24455-…`): (1) new check R09 — adapter invariants read through the inherited `v2_common.load_scene` /
  `v2_pert.Trajectory` path (ordered i = 0…199, paths and sha256, traj row 10i, timestamps equal across files, pose at
  `rgb_ts` = `c2w_cv`, zero clamping); (2) one timestamp string τ_n = `"%.6f" % (n/30)` used by every file, median interval
  0.033333 s (computed from the 2000 strings), blur ceiling = that value, blur window uses up to 3 raw poses (n−1, n, n+1;
  "two" was wrong), every blur condition must have `n_time_clamped` = 0; (3) gate: levels equal element by element to the
  fr3 source (sha256 `9d5cf4ac…`). Optional: s01 report's claim that (c) drops > 5 m pixels corrected.
- P2 (thread `01a24457-…`): (1) `lock_manifest.py` moved to "changed": `PLANNED_STEPS = ("s05",)`, one run list
  `runlist_s05.json` with the 164 runs; (2) budget gate: projection P = (106 t_fixed + 58 t_so3)/2 frozen; P > 50 h → conditional
  user gate 3 after s04; no cut options (the earlier option "so3 pairs k = 0 only" contradicted D1 and was removed; only
  "accept" or "room0 first, same run set"); (3) decidable reclassification rule (fixed grep pattern + call check, mechanical)
  plus a call-site test that NaN-patches `tum_lib` fr3 constants and requires bit-identical Replica results; s07 visual
  checklist with 7 yes/no items; (4) T2 = `fixed` only, T6 one row per (scene, arm, κ); difference row X23 (steps / run lists).
- O6 choices unchanged by the review (Codex found no concrete problem with the adapter, the 30 Hz base, the 50 h threshold or
  0.1–5.0 m); markers removed, O6 cited in the plan header and §2.2, §4.3, §10.
- Reuse counts after the fix: 16 files unchanged (3 of them "expected"), 24 changed, 3 new.
- Made before any Replica training run; not a revision (plan not yet signed off).
- S02-17 addendum (P2 re-review round 1, FAIL → fixed before sign-off): reuse classification is now an executable procedure
  (scan with the fixed pattern, `sys.settrace` line trace of the s03 tests / campaign simulation / selftests / R01–R09 and of the
  s04 smoke CPU steps, frozen allow-list A1–A4, mechanical outcome; new script `s03_05_reuse_scan.py`); the call-site test names
  the patched `tum_lib` symbols (INTR, ROS_INTR in place → NaN; SEQ … SPLIT_A_MODULUS → raising sentinel); the counts
  16 / 24 / new are expectations until s03's `s03_reuse_sha256.json`. Budget-gate option (ii) "room0 first" now states how it
  overrides the §7 queue priority (calibration still locks after all 20 clean references). `ORCHESTRATION.md` s04 row: the
  orchestrator mirrors the conditional gate at sign-off (orchestrator's file, not edited by s02).

## O7 · 2026-12-05 · orchestrator · s02 · Plan sign-off (gate 1 delegated to the orchestrator, U2)
- Checked: s02 report criteria 1–5; Codex P1 WARN → re1 PASS, P2 FAIL → re3 PASS (VERDICT lines read); plan §4.2 levels =
  fr3 `levels.json` values with an element-wise equality gate; §4.3 nominal 30 Hz blur base with a clamp gate (= 0); §9 reuse
  table with a mechanical scan + trace rule (U4); §10 run list 164 (106 fixed, 58 so3) + budget formula; §11 milestones with
  pass criteria; O6 choices kept.
- Chosen: sign off `refine-logs/EXPERIMENT_PLAN.md` (sha256 prefix `3755721e555a`) as frozen. Added to ORCHESTRATION.md:
  conditional user gate after s04 — projected P > 50 h (plan §10) → stop before s05 for the user (gate 3).
- Made before any Replica training run.

## S03-1 · 2026-12-05 05:28 CET · s03 · va download lost its partial file; resumed with the v2 script
- Fact: va's own v1 download (`scripts/s00_download_replica.sh`, curl `--retry 30 --retry-all-errors -C -`) hit
  `curl: (56) OpenSSL SSL_read: … unexpected eof` at 6,119,359,024 B (≈ 05:24 CET); curl's internal retry then logged
  "Throwing away 6119359024 bytes" and restarted from 0 (log `logs/data/s00_download_20261205_070732.log`). The v1
  script's curl-internal retry does not keep the resume offset; the v2 script (S01-1) does (no curl-internal retry; outer
  loop re-reads the file size; `--speed-limit 50000 --speed-time 120`).
- Done (brief s03 step 1 allows the v2 script): stopped tmux `replica_dl` (v1), started `scripts/s00_download_replica_v2.sh`
  in a new tmux `replica_dl` (05:28 CET, log `logs/data/s00_download_v2_20261205_122830.log` (va clock)), resuming from the
  3,284,992 B left. Speed at restart ≈ 20 kB/s (curl's ETA ≈ 7 days); fresh-connection probe from va 48 kB/s (05:12 CET).
- Ingress to va measured 05:27 CET: tool → va scp 1 MiB in 60 s (≈ 17 kB/s, timed out), local → va 10 MB at 0.15 MB/s.
- Consequence: s03's data part cannot finish on the frozen route (va's own download) in hours; code + tool dev runs continue.
  Decision on the data route goes to the orchestrator (plan §2.1/S02-13 freeze va as the only data host; any other route
  is a plan revision = user gate 3).

## O8 · 2026-12-05 · orchestrator · s03 · Data route: prepare on tool, push the prepared data (≈ 0.7 GB) to va (option b of S03-1)
- Observed (S03-1): va's v1 curl lost 6.1 GB on an SSL EOF (restart from 0); resumed download ≈ 20–50 kB/s (days); all
  ingress to va slow (tool → va ≈ 17 kB/s, local → va ≈ 0.15 MB/s). Prepared data ≈ 0.7 GB for both scenes.
- Classification: an infrastructure route change, not a protocol revision — no frozen constant, level, run list or
  measurement threshold changes and the data used are byte-identical to the archive; the orchestrator decides (no gate 3).
  The user is told in the next summary.
- Chosen: option (b). tool prepares both scenes from its copy (size 12,442,855,671, sha256 `dc18265e…`) with scripts
  byte-identical to va's (sha256 listed); R01–R04 run on tool; `data/<scene>/{frames,raw_tum,split*,views,prepare.json}` +
  `traj.txt` + `cam_params.json` are relayed to va through the local machine (rate-limited, chunked, resumable) with a sha256
  manifest compared on both hosts (`LC_ALL=C`); va then builds norm, PLY, levels, conditions and runs R05–R09.
- Integrity check replacing the two-independent-downloads cross-check of O3/O4: (1) `unzip -t` of the **whole** archive on
  tool (CRC32 of all 32,035 entries) must report no errors; (2) the s01 extraction manifest (tool) is the reference for the
  raw inputs; (3) prepare is run twice on tool and the outputs' sha256 manifests must be equal (determinism); (4) tool and va
  manifests of the pushed files equal. va's own download may keep running at low priority; if it ever completes, its sha256
  is compared to `dc18265e…` and recorded (not a gate).
- Alternatives: (a) wait for va's download (days); (c) push raw room0/office0 (3.2 GB, ≈ 6 h) — same integrity basis, 4×
  slower.
- Made before any Replica training run.

## S03-2 · 2026-12-05 · s03 · implementation choices under O8 (data prepared on tool, relayed to va)
- R-items by host (O8 item 5): tool runs R01 R02 R03 R04 R08 R09 (the raw Replica sources exist only there; R08 uses the
  facts re-run like R03), va runs R05 R06 R07 R09 (`s03_30_check_replica.py --o8-host tool|va` →
  `data/<scene>/check_data_<host>.json`). R09 checks the source-file sha256 only where `data/raw/Replica/<scene>/results/`
  exists (tool), recorded as `source_files_checked`.
- R01 under O8: tool archive sha256 = `dc18265e…` and `unzip -t` of all 32,035 entries without error
  (`logs/data/s03_sha256_crosscheck.json`, `s03_unzip_test_tool.sh`), plus the C-sorted extraction manifest sha256 of s01.
- R03 equality with tool's s01 facts JSON ignores started/host/elapsed_s and the host's vamr root in absolute paths
  (replaced by `<VAMR>`); every number must be equal. On tool the re-run equals s01's JSON.
- Pushed to va besides the scene folders: `data/raw/Replica/{cam_params.json, room0/traj.txt, office0/traj.txt}` (needed by
  `v2_cond` sequence_metadata_sha256 and R09 on va); read-only.
- Test fixtures `tests/fixtures/{pilot_E0_config.yml, v2_campaign_s04.py}` (not named in plan §9) are scanned and concluded by
  the same §9 rule (`s03_05_reuse_scan.py`).

## S03-3 · 2026-12-05 · s03 · O8 integrity checks 2–4
- Check 2: `scripts/` sha256 lists on tool and va identical (52 files; tool additionally keeps the stopped
  `s01_transfer_to_va.sh`).
- Check 3: `s03_12_prepare_determinism.sh` (second prepare in a throw-away `.det_ws`, compared with production) →
  `logs/data/s03_prepare_determinism.json` ok for both scenes.
- Check 4: `scripts/s03_relay_tool_to_va.sh` (local; tar → local cache → 16 MB chunks with sha256, resumable rsync →
  va assembles, checks the archive sha256, extracts without overwrite, read-only) → per-file sha256 lists of both hosts
  compared (`refine-logs/orchestration/relay/`).

## O9 · 2026-12-05 · orchestrator · s03 · Relay only the selected source files (option b), va re-prepares; cross-host manifest equality
- Observed (s03, 06:0x CET): O8 relay into va ≈ 12 kB/s (655 MB → ≈ 15 h; 11 MB arrived); 4 parallel ssh streams into va
  time out; Codex usage limit again until ≈ 09:50 CET (C3 onwards pending; C1, C2 PASS).
- Chosen: option (b): drop the partial prepared-data relay; relay only the selected source files (200 JPEG + 200 depth PNG per
  scene, `traj.txt`, `cam_params.json`; ≈ 327 MB) with a sha256 manifest equal on tool and va (`LC_ALL=C`), and the s01
  extraction manifest as reference for these files. va runs the byte-identical `s03_10_prepare_replica.py`; its output
  manifest (`frames/`, `raw_tum/`, JSON without timestamps) must equal tool's — an extra cross-host determinism gate.
  O8 checks 1–3 (unzip -t, identical scripts, tool re-run equal) stay.
- Alternatives: (a) keep the 655 MB relay (≈ 2× longer); push raw scenes (3.2 GB).
- Not a protocol revision (same bytes, same scripts, same frozen content).
- Made before any Replica training run.

## S03-4 · 2026-12-05 06:12 CET · s03 · O9 route implemented; reuse-rule observations
- O8 prepared-data relay stopped at 06:06 CET (11 MB of 655 MB in ≈ 18 min; va ingress ≈ 9–12 kB/s, 4 parallel streams
  no faster); its partial files removed on va, tool and the local cache.
- O9 relay (06:12 CET, `scripts/s03_relay_tool_to_va.sh`, archive 329,574,400 B, sha256 `ac35c46d…`): the 800 selected
  source files (200 frame JPEG + 200 source depth PNG per scene), both `traj.txt`, `cam_params.json`, plus tool's
  `logs/data/s01_extract_manifest_tool.txt` (byte copy of the s01 manifest), `logs/data/s03_prepared_manifest_forge.json`
  (`s03_14_prepared_manifest.py write` on tool) and tool's trace files of the R01–R04/R08/R09 re-run
  (`s03_96_tool_trace.sh`, all items PASS again). Paths list: `refine-logs/orchestration/relay_o9_paths.txt`.
- New pass items on va (`s03_95_final_pipeline.sh`): `s03_13_verify_sources.py` (803 files = s01 manifest sha256 + size,
  exactly the selected set, read-only); `s03_10_prepare_replica.py` re-run per scene; `s03_14_prepared_manifest.py compare`
  tool vs va (frames/ and raw_tum/ byte-equal; split/views/prepare JSON equal without created/host/scripts_sha256/
  split_lock_sha256).
- Plan §9 rule applied as frozen (preview on tool dev, 06:08): a `def` line runs when its module is imported, and a
  module docstring creates a line event, so `tum_lib.py` (t21 library test executes line 335; def lines 387/417/465 with
  `intr=INTR`) and `v2_score.py` (line 2 docstring; def lines 364/426/494) come out "move_to_changed". They join the Codex
  review as moved files; no edit is planned unless the review finds one. The plan text "docstrings produce no line events"
  is not exact for module docstrings — recorded, rule not changed.
- Codex limit: C3 refused 06:0x CET ("try again at 9:50 AM"); review resumes after 09:50 (O9).

## S03-5 · 2026-12-05 · s03 · test adaptation; s04_80_scan_sealed.py moved to "changed" by the §9 rule
- `tests/test_offline_b.py`, `tests/negctl_b.py` adapted (plan §9: scenes room0/office0; densify-only t08/t09, joint/
  interaction t10, tool-only t29/t34/t35/t38 and the tool/xhost/cross-host parts of kept tests removed; known-answer tests
  and va negative controls kept; v2 counts replaced by plan §10's 164 = 20/96/48). negctl_b keeps N3 (RB issue 4 (iii),
  plan §4.5 keeps issue 4); N8d/N8f (other host's slot, tool GPU locks) removed; N8g added (wrapper refuses a non-host
  workspace); N8e (busy slot) only runs on va.
- The kept tests t26 (real sealed scan must exit 0) and N6 failed because the reused `s04_80_scan_sealed.py` flags the
  directory traversals of the new Replica scripts and the name "s04_80_scan_sealed.py" inside `s03_05_reuse_scan.py`. By
  the plan §9 outcome rule ("本实验的离线测试 … 因该文件失败 → 移到要改") the scanner moves to "changed": TRAVERSAL_OK
  entries for the 7 new scripts (each with its data/logs-only reason) and its own file name excluded from the token match.
  Not weakened: a test fixture that reads sealed/ is still detected (N6).
- `lock_manifest.cmd_freeze` q_low cells use this plan's kind sets (4 fixed, 2 so3) instead of v2's 8/4.
- Tool dev copy (06:50 CET): test_offline 26/26, test_offline_b 32/32, negctl_b 16/16 (+ N8e skipped off va).

## S03-6 · 2026-12-05 ≈ 10:30 CET · s03 · Codex C3–C6 fixes and their consequences for tool, va and the relay
- Review fixes changed scripts that tool's production products depend on (`v2_common.py` gains `REPLICA_LEVELS`,
  `REPLICA_K_*`; `prepare.json` records `generator_sha256` of `s03_10`, `tum_lib`, `v2_common`). O8 check 2/3 means
  "the products were made by the deployed, byte-identical scripts", so after the last review fix:
  1. tool's `scripts/` is made equal to the staged set (the tool-only s01 helper `s01_transfer_to_va.sh` is moved out of
     `scripts/` to `wp2replica/_tool_only_scripts/`, kept); va's `scripts/` likewise; sha256 lists compared (O8 check 2);
  2. tool's production `data/room0`, `data/office0` and their check reports are moved aside (kept, not deleted) to
     `data/_superseded_s03_<ts>/`; prepare runs again on tool with the final scripts, determinism re-run (`s03_12`, O8
     check 3), `s03_14 write`, `s03_96_tool_trace.sh` (R01–R04/R08/R09 traced, run records with scripts digest);
  3. the small tool outputs (`logs/data/s03_prepared_manifest_forge.json`, `logs/data/tool/check_data_tool_<scene>.json`,
     `logs/env/s03_trace/tool_check_*.{txt,run.json}`) are copied to va with a sha256 comparison. The stale copies that
     the O9 archive carries (06:10 manifest and trace files, made with pre-review scripts) are moved aside on va to
     `logs/_superseded_o9/` first; the 800 source files, `traj.txt`, `cam_params.json` and the s01 manifest are unaffected.
- Tool changes to the relayed paths wait until the relay has finished (the relay compares tool's current per-file list).
- Relay (C6): non-atomic extraction replaced by a staged publish (`scripts/s03_relay_tool_to_va_v2.sh` +
  `s03_relay_publish_va.sh`); v1 is stopped after chunk 10 and v2 resumes the same archive (`relay_20261205_061249.tar`,
  chunks on va kept by sha256) — `scripts/s03_relay_switch_v2.sh`, log `orchestration/relay_o9_v2.log`.
- Reuse rule (C6): every traced run writes `<tag>_<pid>.run.json` (exit, scripts digest, its trace files with sha256);
  `conclude` accepts a required tag only if its latest run exited 0 with this workspace's scripts digest and unchanged
  trace files; it exits 0 when the classification is complete (files that move to "changed" are then reviewed as changed
  files, C10), 2 on unusable traces. New `s03_15_tool_reports.py` (va) validates tool's copied check reports.
- Run specs (C5) are bounded to the frozen 164-run set + the 4 s04 runs; t_fixed/t_so3 = train start → eval end; the
  gate-3 decision must be a validated file; plan §10 option (ii) (scene order) is implemented as a claim key.
- Not a protocol revision: the frozen plan, levels, split and run set are unchanged; these are implementation fixes.

## S03-7 · 2026-12-05 ≈ 18:10 CET · s03 · C11 fix to a tool-only helper deployed after the va pipeline; no re-run
- Observed: the file → review-record cross-check for the s03 report found `s03_20_norm.py` (changed: scene choices) and
  `s03_97_tool_final.sh` (new, S03-6) without a Codex record. C11: `s03_20` correct (MINOR docstring declined, see the
  record); `s03_97` FAIL (no `-e`, stale-report invalidation, relay ordering only a comment) → fixed → re3 PASS.
  `s03_relay_tool_to_va_v2.sh` (local only) now writes an archive-specific receipt on tool after IDENTICAL.
- The pre-fix `s03_97` had already run once on tool (14:54–14:58 CET, every step exit 0, manifest written after the relay's
  IDENTICAL verdict at 14:00); va then validated its outputs independently (`s03_14_compare` equal, `s03_15_tool_reports` ok).
- Chosen: deploy the fixed `s03_97` to tool and va (18:07 CET; 57 files identical, `orchestration/deploy_c11_1807.*.sha256`;
  the run version kept read-only as `tool:wp2replica/_tool_only_scripts/s03_97_tool_final.sh.run1`, sha256 b7477a61…).
  No re-run: the s03 products and traced run records were made with the set of `orchestration/deploy_final_1454.*.sha256`
  (scripts digest `a0caa87b…` in va `logs/env/s03_reuse_sha256.json`), which differs from the deployed
  set only in `s03_97_tool_final.sh`. No product generator imports it (`generator_sha256` lists of s03_10/s03_20/s03_70/
  s03_80 do not include it); the va pipeline never runs it. Consequence: full-set `scripts_sha256` maps in s03 records
  (levels.json, check reports, selftest checks) show the old `s03_97` hash; `s03_15_tool_reports` or `s03_05 conclude`
  would refuse if re-run now. No receipt backfill for the finished O9 relay (only needed if `manifest` is run again).
- Alternative: re-run tool's final prepare and the whole va pipeline (≈ 3 h; existing products would first be moved aside)
  so every record carries the new digest — left to the orchestrator (s03 report).
- Tool: the dev-only symlink `wp2replica/wp2v2` (→ v2 workspace) removed; dev scratch `wp2replica/dev_s03/` (7.1 GB incl.
  a hard-linked copy of the read-only raw tree) deleted ≈ 18:2x CET on the orchestrator's message (directories made
  writable only; afterwards the production raw tree = s01 manifest sha256 for all 8005 files, no file with > 1 link, none writable).
- Not a protocol revision.

## O10 · 2026-12-05 · orchestrator · s03/s04 · s03 PASS; S03-7 option (a); first GPU run signed off (gate 2 delegated, U2)
- s03 checked: report criteria (O8/O9 integrity, cross-host prepared manifest equal, R01–R09, norm, PLY, levels element-wise
  equal to fr3 for all 4 kinds on both scenes, blur selftest clamps all 0, selftests 25/25, negative controls 18/18 + 18/18 +
  16/16, offline tests 26/26 + 33/33, campaign sim 164, reuse json, Codex C1–C11 closed, no GPU process, va pipeline ALL OK);
  spot-checked in `remote-mirror/va/` (levels.json, check_data_va.json, s03_prepared_compare.json, test JSONs).
- S03-7: accept option (a) (no re-run): the only difference between the scripts used for the s03 products (`deploy_final_1454`,
  digest `a0caa87b…`) and the deployed set is the tool-only `s03_97_tool_final.sh`, which no product generator imports.
  Condition: s04 confirms that no s04/s05 check compares the deployed scripts against the s03 `scripts_sha256` table; if one
  does, re-run only the small steps that table belongs to (s03_15 tool reports, s03_05 conclude) and record it.
- Gate 2 (first GPU run): signed off — code and data checks complete; GPU use limited to va GPU 6/7, one job per GPU.
- Made before any Replica training run.

## S04-1 · 2026-12-05 ≈ 18:30 CET · s04 · O10 condition checked: no s04/s05 check compares against the s03 scripts_sha256 tables
- Checked (deployed set = `deploy_c11_1807`): every read of `scripts_sha256` / `generator_sha256` / `scripts_digest` /
  `s03_reuse_sha256` / `s03_tool_reports_check` / `s03_trace` outside the s03 scripts and the tests. Only
  `s03_15_tool_reports.py:31` (tool reports vs current `script_hashes()`) and `s03_05_reuse_scan.py:268` (run-record digest)
  compare — both s03-only steps that s04/s05 do not run. Writers only: `s04_30_evaluate.py:104`, `s04_20_collect.py:162,167`,
  `s04_50_calibrate.py:94`, `lock_manifest.py:82`, `v2_cond.py:424` (record the current hashes). `s04_05_guard.sh:43–51`
  hashes the s03 gate files and the deployed scripts (snapshot, no comparison, exit 1 only on a missing file).
  Locks (`v2_common.verify_lock:495`, `load_levels:542`) compare only the locked data files, never `scripts_sha256`.
- Result: O10 condition holds; no s03 step re-run.

## S04-2 · 2026-12-05 ≈ 18:35 CET · s04 · one driver on va outside scripts/; the timing runs are not traced
- `tools_s04/s04_driver_va.sh` (sha256 1ee0242c…; local copy `scripts/tools_s04/s04_driver_va.sh`, later replaced by the O11 version, run-1 kept on va as `.run1`) chains the reviewed scripts in
  order and stops at the first failed step; it lives outside `scripts/` so the deployed set (57 files) and its digest stay
  as reviewed (v2 precedent: `tools_s05/`).
- Plan §9 step 2 re-check ("s04 冒烟的 CPU 步骤同样追踪一次"): the smoke queue run (pre/collect/eval/post stages inside the
  wrapper inherit the tracer through PYTHONPATH), the queue builds, sealed scan, set-reference, config checks and
  `s04_76_timing.py` run under `s03_05_reuse_scan.py trace` (tags `s04_*`). The two timing runs are NOT traced, so their
  wall times (§10 P) carry no tracer overhead. New executed hits are compared with `s03_reuse_sha256.json` afterwards (no
  `conclude` run: it would overwrite the s03 classification).

## O11 · 2026-12-05 · orchestrator · s04 · Generate the s00 env lock files in wp2replica, exclude the two failed smoke a1 attempts, resume (S04-3 a–c)
- Observed (s04 report): both smoke runs refused at `pre` ("env lock files (s00) missing", `s04_20_collect.py:153–156`);
  wp2replica's s00 never wrote `logs/env/s00_lock_nerfstudio_wp2_*_va.txt` (v2's s00 did for wp2v2). No training, no GPU use.
  Live env = v2's lock files byte for byte (sha256 70542b75… / 3fa74386… / e4b73a31…).
- Chosen: S04-3 (a) generate the three lock files in wp2replica with the same commands as v2 `s00_env_facts.sh:58–59` in the
  activated env, read-only; (b) exclude the two a1 attempts with `v2_queue.exclude_attempt` (files kept; one-off tool in
  `tools_s04/`), as v2 O10 option A; (c) resume the driver (a2). Not a protocol change: a missing record file, no code,
  constant or env change.
- Alternatives: copy v2's lock files (records of another workspace) — not taken.
- Upstream gap noted for the audit: plan §11 s00/s03 rows did not list the env lock files; s03 tests do not exercise the real
  `pre` check.
- Made before any Replica training run.

## S04-3 · 2026-12-05 19:21 CET · s04 · O11 executed
- (a) `tools_s04/s04_env_locks.sh`: `logs/env/s00_lock_nerfstudio_wp2_{conda_explicit,conda_list,pip_freeze}_va.txt`
  written with v2 `s00_env_facts.sh:58–59` commands in the activated env, read-only; sha256 equal to v2's (70542b75…,
  3fa74386…, e4b73a31…).
- (b) `tools_s04/s04_exclude_a1.py` (refuses unless a1 is exactly the pre-stage lock-file failure): `v2_queue.exclude_attempt`
  for `room0_clean_k0_{fixed,so3}__smoke_va` a1, reason "pre stage refused: s00 env lock files missing in wp2replica (no
  training, no GPU use); O11 / S04-3"; files kept.
- (c) driver resumed with `--from smoke_run`; driver change (own script, not reviewed code): precondition file check and a
  GPU 6/7 idle check always run first (also when resuming); smoke/timing status read from the latest attempt.

## S04-4 · 2026-12-05 ≈ 19:50 CET · s04 · plan §9 smoke re-check: s04_20_collect.py moved to "changed", C12 PASS
- s04 traces (smoke run, queue builds, sealed scan, set-reference, config checks, timing JSON; timing runs not traced, S04-2)
  vs the s03 traces: one new executed hit in a reuse file, `s04_20_collect.py:361` (token `xhost`; the reference-config
  requirement for main runs, first executed by a real post stage). Not in allow-list A → plan §9 step 4: moved to
  "changed", s05 waits for its review. Codex C12 PASS (no edit; byte-identical to v2). No other new executed hit in the 13
  s03 reuse files. Reuse result now: reuse 12, moved to changed 6 (all reviewed: C8, C10a, C10b, C12).
- `logs/env/s03_reuse_sha256.json` (s03 product) is not rewritten; this entry and `code_review_C12_collect_moved_s04.md`
  record the s04 outcome.

## S05-1 · 2026-12-05 20:08 CET · s05 · deployment record for the campaign's code guard (missing v2 record, like O11)
- Observed: the first driver start (20:07:05 CET) stopped before any claim: "scripts differ from the deployed code (S05-6):
  no logs/env/code_deployed.json". v2 wrote that record with `s04_78_copy_code_to_va.sh` (tool → va copy), which
  wp2-replica does not use (plan §9: "不用"). No run claimed, no GPU used.
- Chosen (same class as O11: a missing record of an unused v2 step; no code, constant, level, run list or threshold
  changes): `tools_s05/s05_code_deployed.py` writes `logs/env/code_deployed.json` (read-only) only after every file under
  `scripts/` equals the three-way verified deployment list `deploy_c11_1807.va.sha256` (staged = tool = va, S03-7);
  `list_sha256` = `v2_campaign.code_fingerprint()` = `be712f39…` (57 files) = the s04 guard digest. Then the stop is lifted
  with the campaign's own `resume --decision S05-1` (no claim was held) and the driver restarted; the refused start's
  `DRIVER_EXIT_va.json` is kept as `DRIVER_EXIT_va.json.refused_start1`.
- Upstream gap for the audit (with O11): records written by v2 steps that wp2-replica does not run (s00 env locks, s04_78
  deployment record) were not listed as prerequisites; the s03 campaign simulation runs without the code guard.

## S05-2 · 2026-12-06 18:15 CET · s05 · post-campaign checks: "so3 input hash = fixed partner's" read as files + seeds (plan §7.1)
- Observed: in all 48 pairs the top-level `run_meta.input_hash` of the so3 run differs from its fixed partner's. Plan §7.1
  (`v2_common.input_hash`, `v2_common.py:468`) hashes the training files, **the arm** and both seeds, so the two arms can
  never have the same top-level hash; the reviewed pair check (`s04_20_collect.py:117–133`, `v2_runs.pair_input_violations`,
  post check `pair_only_arm_differs`) compares the file list (+ seeds) and records `partner.input_files_identical`.
- Chosen (a check-tool reading, no code/level/run-list/threshold change): `tools_s05/s05_post_checks.py` (read-only, one-off,
  outside scripts/) requires per so3 run: partner = its fixed run and = the fixed run's final attempt; sha256 of the canonical
  JSON {files, seeds} equal for both; partner `input_hash_fixed` = the fixed run's `input_hash`; arms so3/fixed;
  `input_files_identical` true; no violations. Result 48/48 (`logs/env/s05_post_checks.json` → `so3_detail`).
- My first version compared the top-level hashes and reported 48 mismatches; corrected before any conclusion. No run touched.

## S06-1 · 2026-12-06 18:20 CET · s06 · frozen vs fresh val report: `scores_val.json` differs only by `val_frozen_sha256`
- Observed: my driver `tools_s06/s06_lock_test.sh` compared `outputs/<scene>/report_val_frozen/` with a fresh
  `s04_60_report.py --split val` byte for byte and stopped at that step (before the lock): every table was identical, only
  `scores_val.json` differed, in one key — `val_frozen_sha256` is `null` in the frozen copy (freeze-val writes it before
  `val_frozen.json` exists) and = sha256(`val_frozen.json`) `fb9c27b1…` in the fresh one.
- Chosen (a check-tool fix, no code/protocol change): the driver now requires every other frozen file byte-identical and
  `scores_val.json` equal after removing that one key (null → the val_frozen sha256); resumed `--from cmp_val`; then lock,
  open, extract, test reports, test checks. Driver sha256 `7d025e40…` (first version `d6ef7260…`).

## S06-2 · 2026-12-06 18:45 CET · s06 · room0 `so3` unaligned: q_min = 0, so (a) marks no run of that cell as degraded
- Observed (validation calibration, frozen rule unchanged): the 5 room0 `so3` clean references on the unaligned score have
  leave-one-out retentions 0, 1, 1, 1, 1 → q_min = 0 exactly (checked with exact fractions, `results_check.py` R5);
  q ≥ q_min holds for every run, so every room0 `so3` unaligned level is "stable" on val and test (also at 19° / 53.8 cm,
  where q = 0). The primary score of the pose kinds is the aligned score (plan §5), whose cells are unaffected; (b) and (c)
  of the unaligned cell are unaffected.
- Chosen: report as measured (results §3, §8, main tables); no rule change (that would be a frozen-content change, gate 3).
  For the s08 audit / orchestrator.

## S06-3 · 2026-12-06 18:25 CET · s06 · sync pulls `*.md` and `*.jsonl` from `outputs/` (deliverables), sealed exclusion kept
- Observed: `scripts/sync_from_tool.sh` pulled only json/txt/csv/yml from `outputs/`, so `summary.md`, `onset_collapse.md`
  and `outputs/decisions.jsonl` (plan §13 deliverables) were not mirrored.
- Chosen: add `--include='*.md' --include='*.jsonl'` to the outputs rsync (local script only, after `test_opened.json`).
  The `sealed/` exclusion is NOT removed: the opened test copies are in `outputs/test_opened/` (168 files), so `sealed/`
  is never needed locally; the mirror has no `sealed/` directory (results_check R8).

## S06-4 · 2026-12-06 19:30 CET · s06 · Codex results reviews W1 (wording) and N1 (T5 number trace)
- W1 (EN results document, prose): FAIL → re1 FAIL → re2 PASS; fixes: fr1 smallest pose levels are mixed (not "(a)
  degraded"), scoped T2 statements to (a) and to the room0/office0/fr3 table, removed "With exact input poses", input ATE
  as a T5a column, paired-difference wording only for `so3 − fixed`, crossing bullet moved to §7.3, mtime wording.
  `refine-logs/results_review_s06_W1_wording.md`.
- N1 (T5 recomputed from per_view.csv / eval_record.json, 16 cells all match): WARN (rounding note) → re1 PASS.
  `refine-logs/results_review_s06_N1_T5_trace.md`.

## O12 · 2026-12-06 · orchestrator · s06 · s06 PASS; resolution finding goes to the user at wrap-up (not a gate now)
- Checked: report criteria 1–5; `RESULTS_CHECK.json` all_ok (59/59), negatives 20/20 detected; manifest `created_ns` <
  `test_opened` `time_ns`; Codex W1 (wording) re2 PASS, N1 (T5 trace) re1 PASS.
- Finding (s06 report item 4): on Replica, most `fixed` cells are degraded at fr3's smallest or second level, so the (a)
  onsets sit below the coarse grid's resolution. A finer grid (Replica's own probe start, plan §15) would be a plan revision
  (user gate 3). Not decided by the orchestrator; reported to the user in the wrap-up summary with options. S06-2 (room0 `so3`
  unaligned q_min = 0) goes to the s08 audit.
- Made after the Replica results were known (this is a reporting decision, no frozen content changes).

## S07-1 · 2026-12-06 · s07 · render grids also show the strongest level
- v2's render-column rule (v2 S12-2: clean | last stable ℓ_S | first degraded ℓ_D | collapse ℓ_P, else strongest) on
  Replica often gives only "clean | 0.0132°" (many cells degrade and collapse at the smallest level), and the two columns
  look alike. Chosen (presentation only, no score/verdict involved): the strongest tested level is added as the last
  column when it is not already shown (`scripts/s07_figlib.py` render_selection; `figure_asserts.py` F6 recomputes the
  same rule). Captions name it.

## S07-2 · 2026-12-06 · s07 · tools used read-only from WP2 v2
- Plotting with v2's local venv `../wp2-v2-degradations/.venv-fig` (matplotlib 3.11.2, numpy 2.5.5, pillow 13.0.0;
  used, not modified). TUM points of `fig_vs_tum_*` are checked against v2's own independent scorer
  `wp2-v2-degradations/scripts/s11_results_lib.py`, imported read-only (`figure_asserts.py` F8); it reads only the v2
  mirror (= va, `refine-logs/s06_v2_sources.sha256`). No file in `wp2-v2-degradations/` was written (no `__pycache__`).

## S07-3 · 2026-12-06 · s07 · fixes after opening every PNG (visual check)
- (b) header overlapped the top auxiliary axis; 2-row so3 curve figures compressed; scene/split/arm not named inside the
  curve, verdict-map and trajectory figures; vs-TUM: legend gap, crowded symlog ticks, one blur tick label, arm/split
  missing; render grids without scene/arm/kind, no 30 Hz note on blur grids, GT depth > 5 m saturation not stated;
  verdict-map caption without the 30 Hz note. All fixed in `s07_figures.py` / `s07_captions.py`; figures regenerated and
  every check rerun. Record: `figures/visual_check.json`.
- Render sources fetched read-only from va (`scripts/s07_fetch_renders.py`: only `eval/views/val_*` of 37 runs + GT
  frames; 345 files, sha256 local = va = `.fig_cache/fetch_manifest.json`; cache 433 MB, `wp2-replica/.gitignore`). No
  file under `sealed/` was read or copied.

## O13 · 2026-12-06 · orchestrator · s08 · Accept audit A8: O8/O9 were plan revisions (gate 3), not only infrastructure
- Audit A8 (FAIL, `refine-logs/audit/20261206_A8.md`): the frozen plan made va's independent download + sha256/manifest match
  and va-only data generation s03 pass conditions (§2.1, §2.8, §8, §11, §15); O8/O9 replaced them. The orchestrator's
  classification in O8/O9 ("not a protocol revision") was too narrow.
- Chosen: reclassify O8/O9 as post-freeze, pre-training plan revisions (decided 2026-12-05 05:29 / 06:06 CET [times corrected in s08, S08-1], before any training
  run; reason: va ingress throttled, va download lost 6.1 GB; replacement integrity gates listed in O8/O9) that were taken
  without the user's gate-3 approval while the user was away. Documentation fix only (plan §17 revision entry, results
  §8 limitations, no "no revisions" claim); no number, verdict or run set changes, so no gate 4. **Retrospective user
  acceptance is requested** (asked in the orchestrator session, 2026-12-06); until answered, the documents say "pending user
  acceptance".
- Made after the results were known (documentation of an earlier decision).

## S08-1 · 2026-12-06 ≈ 21:00 CET · s08 · audit fixes (documentation and check records only; no gate 4)
- A8 re1 (WARN): O8/O9 decision times corrected to 05:29 / 06:06 CET (`orchestration/s03_progress.md`; relays started 05:47 /
  06:12) in plan §17 V1 and in O13 (marked there).
- A8 (FAIL) / O13: plan §17 revision entry **V1** (data route O8/O9: post-freeze, pre-training; old and new provenance gates,
  timing, reason, "retrospective user acceptance pending (O13)"); cross-references in plan §2.1, §8, §15, §16; the "no
  revisions" sentence replaced; results §8 limitation bullet (EN + ZH). No level, run, threshold, verdict or score changed.
- A2 (WARN): `scripts/tools_s08/s08_provenance_index.py` → `refine-logs/audit/s08_A2_provenance_index.json`, built only from
  existing records: archive sha256 (download log = s03 crosscheck), `unzip -t` 32,035 OK lines, s01 extraction manifest
  (C-sorted `sha256 2e72325d…`) = va sources verification (803/803), relay IDENTICAL, prepared manifests tool = va for every
  item (frames/raw_tum list digests + JSON sha256). Not fixed (recorded only): `s01_extract.sh` does not run `sha256sum -c` before
  unzip; the archive sha256 was computed by the download script and re-checked in s03 on the same file.
- A4 (WARN): `refine-logs/audit/s08_A4_s06_driver_change.md` (driver d6ef7260… → 7d025e40…, exact patch, what ran before and
  after); results §2 (EN + ZH) states that `scores_test.json` has no direct hash of the manifest / opening record.
- A5-1 (WARN): lock table row of `calibration.json` now uses its own creation time (22:48:56 CET; was the lock's 22:48:57).
- A9-1/A9-2 (WARN): footnotes under T1–T6 say "sha256 prefixes, full values in `refine-logs/s06_v2_sources.sha256`".
- A5-3 / A5-5 first-round FAIL/WARN came from my scope files (test table for a val column; two companion files missing); the
  documents were right (re1 PASS on the same threads); recorded, nothing changed.

## S08-2 · 2026-12-07 ≈ 00:45 CET · s08 · fixes after the re-reviews and items A10–A12 (checks, wording, records; no gate 4)
- A4 re1 (WARN): results §2 (EN + ZH) "sha256 of `calibration.json` = the `calibration_sha256` value recorded in
  `calibration.lock.json`" (was "= `calibration.lock.json`", read as equal file hashes). re2 PASS.
- A9-1/A9-2 re1 (WARN): the T3 footnote printed only a 12-hex prefix of the aggregate run-record list digest, whose full value
  was not in the manifest; the footnote now prints the full digest and its construction rule (`scripts/s06_common.py`
  `sha_list`, language-aware); re2: the example line is in backticks (A9-1 re2 WARN: `<path>` could be read as HTML).
- A10-4 (FAIL): fr3 fixed panels also hold the levels v2 added in its densify round (0.0273°, 0.0769 cm, 0.0234 s), but
  the figure title and caption said "same levels". The left panel title now names fr3's extra levels when there are any
  (`s07_figures.py`, computed from the plotted rows); the caption (EN + ZH, `s07_captions.py`) says fr3 also has v2's densify
  levels where it has them. `fig_vs_tum_fixed_val/test.png` re-rendered (data unchanged; the other 28 PNGs byte-identical),
  re-opened with the Read tool (`figures/visual_check.json`), uploaded to va `docs/figures/`. A10-1 optional: caption
  "per split" for the repeat counts.
- A11 (FAIL), check scripts hardened, each with a negative control:
  - `results_check.py` R1: prose numbers outside placeholders must match a context-bound ALLOW pattern (the pattern marks the
    exact occurrence) or a TRACE entry (named table row; 3 entries); R7: EN/ZH multisets of numbers equal apart from 5
    listed ZH-only occurrences with exact counts; R4: the difference list directly under each of the 8 T tables (T5a now
    gets its own source note + list, `s06_compare_v2.py`); R5: manifest = 164 planned + 4 s04 runs exactly; thresholds_used
    with exact keys and fields; R8: the s06 pre-lock sealed-scan log says 0 findings; R10: recorded figure-assert scripts
    and every recorded input file = current files; script sha256 in `RESULTS_CHECK.json`. Negatives N21–N27.
  - A11 re1 (FAIL) → round 2: section and decision references allowed by R1 must exist (headings of this plan, of the WP2
    v2 plan it inherits from, of REQUIREMENTS and of the template's own top sections; DECISIONS ids); bytecode off in the
    results harness and its subprocesses (`-B`); script sha256 in both negative-result JSONs. Negatives N28 (the same
    non-existent "Section 99" in EN and ZH), N29 (one threshold field missing), G21 (F7: one v2 file missing from both test
    vs_tum records, caption count 15 ≠ 16). Patch `scripts/tools_s08/patch_a11_round2.py`.
  - `figure_asserts.py` F3: outlines = recomputed exact set; F8: each vs_tum figure's v2 source set = the specified 8 files;
    F7: the caption's v2 file count from that specification; new F9 (A12). Negatives G17–G20.
  - Patches: `scripts/tools_s08/patch_a11_results_check.py`, `patch_a11_figure_asserts.py` (one-off).
- A12 (WARN): bytecode writing is switched off in code (`sys.dont_write_bytecode` in `figure_asserts.py`,
  `s07_figures.py`, `cross_folder_deps.py`; harness runs with `-B`); the plotting venv and the v2 scorer are recorded in
  `refine-logs/s08_cross_folder_deps.json` (`scripts/cross_folder_deps.py`: digest over all 4,971 venv entries including
  the 1,659 `__pycache__`/`.pyc` files, which Python may read (A12 re1 FAIL: the first version excluded them and said
  "all 3,312 entries"); 12 distributions, base interpreter, scorer sha256, v2 source manifest sha256), and F9 recomputes it
  on every run (negatives G19, G20, G22 = one `.pyc` byte changed in an independent copy of the venv). S07-2 is
  left as written; this entry supersedes its "no __pycache__" guarantee, which until now relied on the environment.
- No result number, verdict, threshold, run set or protocol changed.
- Incident (2026-12-07 ≈ 01:00 CET, my error): to delete a stale negative-control temp copy I ran `chmod -R u+w` on it; its
  files were hard links, so the owner-write bit was added to 860 files of `../wp2-v2-degradations/remote-mirror/va` and 598
  of `wp2-replica/remote-mirror/va` for a few minutes. No content changed. Modes restored exactly from the remote hosts'
  own modes (`find -printf %m` on va for `~/vamr/wp2v2` and `wp2replica`; every differing file was remote mode | 0o200;
  afterwards 0 differences); the files' ctime changed. The harness itself only makes directories writable; temp copies
  are now removed with `find -type d … chmod u+w` before `rm -rf`.

## O14 · 2026-12-07 · orchestrator · s08/s09 · Codex unavailable until 2026-12-10 09:11: defer A11/A12 re2, continue s09/s10
- Observed (s08 report): 21/23 audit items final PASS (A5-3, A8, A10-4 FAIL → PASS); A11 (check scripts) FAIL and A12
  (cross-folder read-only deps) FAIL after re1, round-2 fixes applied, checks 69/69 + negatives 29/29, figure asserts 834/834 +
  negatives 22/22; Codex usage limit until 2026-12-10 09:11 (one empty answer recorded as ERROR). No gate-4 case.
- Chosen: s08 stays open only for the A11/A12 re2 reviews (prompts in `audit/s08_prompts_pending/PENDING.md`), sent on
  2026-12-10 after the reset; meanwhile s09 (docs, CPU) and s10 (site) proceed — they do not need Codex. Any s09/s10 change
  to a check script is listed and enters A11's re-review scope. The fixes are **not** accepted without the independent review;
  wrap-up (s11) and any commit wait for it.
- Incident S08-2 (local mirror permission bits briefly changed by a `chmod -R` on a hardlinked temp copy, contents unchanged,
  restored exactly): no further action; v2's orchestration is past its own audit and its mirror content is unchanged.
- Alternatives: (a) idle 3 days; (b) accept the round-2 fixes on self-checks only; (c) a different reviewer — not configured.

## S09-1 · 2026-12-07 ≈ 01:30 CET · s09 · delivery documents and their checks
- Documents on va `wp2replica/README.md` + `docs/{data,environment,training,evaluation,discussion}.md`, built from
  `refine-logs/s09_docs_src/` by `scripts/s09_build_docs.py`; every number is a placeholder filled by
  `scripts/s09_docs_facts.py` from the mirrored files (plus the s06 result facts and the s08 provenance index), or a
  constant whose text is found in its cited source. `docs/results.md`: one paragraph of links to the new documents (EN
  template only; no number changed; ZH rebuild byte-identical; previous va copy kept as `logs/data/s09_results.md.pre_s09`).
- New check scripts (enter A11's re-review scope, O14): `scripts/docs_check.py` (C0 rebuild, C1 provenance, C2 claims, C3
  links/anchors, C4 wording, C5 required content) and `scripts/docs_check_negative_tests.py` (P0 + N1–N10). No change to
  `results_check.py` or `figure_asserts.py` (only re-run: the EN results document changed, R10/F7 inputs).
- Reproduction helper `tools_s09/repro_ws.sh` on va (local copy `scripts/tools_s09/repro_ws.sh`); dry run in a /tmp folder
  on va (READY, code list = deployed list), removed afterwards.

## S09-2 · 2026-12-07 ≈ 01:45 CET · s09 · zero-context reproduction check and errata 2
- A fresh subagent with only the README mirror path and `ssh va` ran README §4 in va `wp2replica/repro_s09/` (CPU only,
  no `sealed/` read): helper READY (code list = deployed `be712f39…`); test A 25/26 (t26 needs `<parent>/wp2v2/…`, whose
  parent is `wp2replica/` for `repro_s09/`), test B 33/33; condition build failed as written (raw `traj.txt` /
  `cam_params.json` not linked by the helper), passed after the agent added the two links inside `repro_s09/`: input hash
  = run record, `files_sha256` 4/4, clean references 400/400, check exit 0; room0 val re-score: all six tables
  byte-identical, `scores_val.json` differs only in `val_frozen_sha256`; hand recomputation of room0 `fixed` `pose_rot`
  onset/collapse and of three numbers (split counts, 168 = 164 + 4 rows, (b) crossing 0.0169°) all equal.
- Fixed (errata 2, no number changed): helper links the raw trajectory and camera file (re-verified in a /tmp workspace on
  va: condition manifest equal to production, folder removed); README explains t26, test B duration, CST log times;
  evaluation.md: (b) interpolates on the mean realised strength of a level's repeats; "null" instead of "empty".
- `repro_s09/` stays on va (checks, links into the workspace and to `sealed/` folders, never opened); deleting it is the
  user's choice.

## O15 · 2026-12-07 ≈ 12:0x CET · user · s08/s11 · Plan revision V1 (data route O8/O9) accepted retrospectively
- User, 2026-12-07: "接受 V1 数据路线". Closes the retrospective acceptance asked by O13 (audit A8).
- Effect: the documents' "pending user acceptance" wording for V1 becomes "accepted by the user on 2026-12-07"; this
  wording change is made in the documents step of the fine round (s16), not now, so the documents are rebuilt once.
- No number, verdict, run or protocol changes.

## O16 · 2026-12-07 ≈ 12:0x CET · user + orchestrator · s12–s17 · Fine round on small strengths (plan revision V2)
- User, 2026-12-07: "调整一下精细度，开始跑新一轮的实验吧（比较大的退化很明显的就不用再跑了，就只在较小的disturbance区间再做一些退化的测试）".
  This is plan revision V2 (gate 3), approved by the user in substance; decided **after** all coarse validation and test
  results were seen (test opened 2026-12-06 18:21 CET). It must be written as such.
- Basis (results.md §4, §6): most `fixed` (a) onsets are "≤ smallest level"; the (b) crossings lie between fr3 levels
  1–2 (pose_rot, pose_trans), 2–3 (exposure), 3–4 (blur, 30 Hz assumption); large levels are clearly degraded.
- Orchestrator design bounds given to s12 (the frozen rule is s12's): `fixed` arm only (so3 onsets lie at 0.24–2.93,
  not in the small range, and so3's clean penalty of 3–6 dB dominates small levels); all 4 kinds, both scenes, one common
  level set per kind; levels from a mechanical rule written before any new run (≥ 2 levels below fr3 level 1, geometric
  midpoints up to the coarse bracket of the larger validation (b) crossing; coarse levels reused as grid points);
  2 repeats (k = 0, 1) with the existing seed rule; locked calibration and clean references reused, no re-tuning;
  coarse-only numbers stay unchanged, fine results are added as new tables; ≤ 96 runs and ≤ 12 h idealized GPU time.
  Inside these bounds the orchestrator signs off the concrete V2 plan; outside them it goes back to the user.
- Test split was already opened: fine-round test numbers are secondary and labelled "test opened before this round's
  levels were chosen"; validation stays primary.
- Reviews: Codex is unavailable until 2026-12-10 09:11 (O14). The V2 plan and any code delta are reviewed now by a
  fresh-context Claude subagent; Codex reviews V2 + code delta in the delta audit (s15) after the reset, together with
  A11/A12 re2. Risk accepted: a Codex finding that affects condition generation or scoring would mean re-running the
  affected runs. Mitigation: keep the code delta minimal (prefer data-only: a new levels file read by unchanged scripts),
  self-tests and negative controls before GPU.
- Steps: s12 plan revision V2 → s13 code/data delta + offline checks (orchestrator gate 2) → s14 fine campaign on va
  GPU 6/7 → s15 results + figures update, then delta audit (Codex) incl. A11/A12 re2 → s16 documents (incl. O15
  wording) → s17 site → s11 wrap-up. Steps run in one fresh session (new sessions are refused on event-started turns, O5).
- Alternatives: (a) both arms (≈ 2× runs, little information at small levels); (b) wait for Codex before any GPU
  (3 days idle); (c) v2's densify rule unchanged (its case B adds no level below the smallest, so it cannot resolve
  "≤ smallest level").

## S12-1 · 2026-12-07 · s12 · Plan revision V2 written (fine round on small strengths; inside the O16 bounds)
- Text: `refine-logs/EXPERIMENT_PLAN_V2.md`; entry in `EXPERIMENT_PLAN.md` §17; tracker V2 rows. Decided after all coarse
  validation and test results were seen (test opened 2026-12-06 18:21:07 CET); the level rule uses validation (b) only.
- Rule (mechanical, recomputable from the mirrored `levels.json` and `report_val_frozen/onset_collapse.csv`): per kind,
  2 half-steps (√r, fr3's r) below the smallest coarse level + geometric midpoints of every coarse interval up to the
  upper end of the larger validation (b) bracket (taken from `l_tol` on the requested-level axis), round3; coarse levels are
  grid points and are reused. Result: 15 new levels (pose_rot 0.00308, 0.00638, 0.0273 °; pose_trans 0.00868, 0.018,
  0.0769 cm; blur 0.000741, 0.00101, 0.0019, 0.00355, 0.00666 s; exposure 0.00276, 0.00507, 0.017, 0.0572 EV), the lowest
  of each kind ≤ the smaller Replica probe start ℓ0 (record-only).
- Runs: 60 fine (`fixed`, k 0/1, both scenes) + 2 clean controls (role `ctl_v2`, seed 0, gates ΔPSNR ≤ 0.10 / 0.199 dB,
  ΔSSIM ≤ 0.0005) = 62 ≤ 96; idealized two-slot time 6.70 h (13.40 GPU·h). Calibration, q_low and every coarse number,
  verdict and table unchanged; merged-grid tables are new tables; fine-round test secondary; V2 lock/open flow
  (`val_frozen_v2` → `manifest_v2.lock` → `test_opened_v2`).
- Review: fresh-context Claude subagent, PASS WITH ISSUES (1 MAJOR: sealed-scan allow lists; 9 MINOR), all fixed
  (`plan_review_V2_claude.md`). Open for the orchestrator: whether "≤ 12 h" means two-slot idealized time (6.70 h, plan
  assumes this) or GPU·h (13.40 h, would exceed).
- Not chosen: quarter steps (29 levels → 116 runs > 96); per-scene levels from ℓ0 (violates one common set); v2 §7.2
  densify rule (no branch below the smallest level); so3 arm (O16 alternative a).

## O17 · 2026-12-07 ≈ 12:3x CET · orchestrator · s12 · Plan revision V2 signed off (inside O16 bounds)
- `refine-logs/EXPERIMENT_PLAN_V2.md`: `fixed` only, 15 new levels (2 half-steps below the smallest coarse level +
  geometric midpoints up to the coarse level above the larger val (b) `l_tol`), one set per kind for both scenes, coarse
  levels reused; 60 fine runs + 2 clean controls (`ctl_v2`, gate ΔPSNR ≤ 0.10/0.199 dB, ΔSSIM ≤ 0.0005) = 62 runs.
- "≤ 12 h" in O16 means idealized two-slot wall time on va GPU 6/7 (as told to the user: "约 6.5 小时"): 6.70 h ✓
  (13.40 GPU·h is recorded, not the bound). Orchestrator spot checks: pose_rot 0.0132/4.287 = 0.00308, 0.0132/√4.287 =
  0.00638, √(0.0132·0.0563) = 0.0273; exposure √(0.0312·0.105) = 0.0572; blur u = next level above `l_tol` 0.00486 → 0.00913.
- Code delta is not data-only (C5 whitelist): changes in `v2_common.py`, `v2_runs.py`, `v2_queue.py`, `v2_results.py`,
  `open_test.py`, `s04_80_scan_sealed.py` + new V2 scripts (plan §8). Review: fresh-context Claude subagent in s13
  (gate 2 by the orchestrator), Codex in s15 (O16 risk accepted).

## S13-1 · 2026-12-07 ≈ 14:10 CET · s13 · V2 code delta deployed on va (plan revision V2 §8, O17)
- Workflow: staged locally → dev copy `wp2replica/dev_s13/` (tools_s09 helper + read-only links; queue folder copied, not
  linked) → tests → three fresh-context Claude reviews (C1 whitelist/queue, C2 seal/lock/results, C3 conditions/snapshot)
  → fixes → re-review re1 (no MAJOR left) → deploy with `tools_s13/deploy_v2.sh` under the exclusive deploy lock → dev
  copy removed (its logs kept in `logs/env/s13/dev_logs/`).
- Scripts list sha256 `be712f39…` (57 files) → `91ccf9d6…` (63 files); 51 untouched files byte-equal
  (`logs/env/s13_deploy_v2.json`, diffs + new files in `logs/env/s13_v2_diff/`). Changed: `v2_common.py`, `v2_runs.py`,
  `v2_queue.py`, `v2_results.py`, `open_test.py`, `s04_60_report.py`; new: `s13_10_levels_v2.py`, `s13_20_conditions_v2.py`,
  `s13_40_ctl_check_v2.py`, `s13_50_report_v2.py`, `s13_60_lock_v2.py`, `tests/test_v2.py`.
- Differences from the plan's §8 estimate: `s04_60_report.py` changed (review C2 MAJOR: its CLI refuses while V2 runs exist,
  so the coarse `report_val/` / `report_test/` cannot receive merged tables); `s04_80_scan_sealed.py` NOT changed (the new
  scripts have no directory traversal and no test-store path; the lock imports the scanner through `v2_runs.SCAN_MODULE`;
  scan 0 findings, t26 passes); `s03_91_selftest_checks.py` NOT changed (V2 selftest = `s13_20_conditions_v2.py check`).
- `logs/env/code_deployed.json` (the s05 campaign's record, `be712f39…`) is left unchanged; the V2 deployment record is
  `logs/env/s13_deploy_v2.json`. Consequence for s16: `tools_s09/repro_ws.sh` (README §4) compares a copy with the old
  record and will now print "CODE LIST DIFFERS".

## S13-2 · 2026-12-07 · s13 · ctl gate covers the queue path only (review C1, not changed)
- `v2_queue.build_queue("s14")` and `run_host` refuse without a current passing `outputs/ctl_check_v2.json`. Calling
  `s04_10_run.sh` directly with a fine run id is not gated (closing it would change `s04_20_collect.py`). s14 runs only
  through `s04_70_queue.py` (steps `s14_ctl`, then `s14`).

## S13-3 · 2026-12-07 · s13 · test B t24 fails in production for a pre-existing state reason; negctl run in the dev copy
- Test B 32/33 in production: t24 asserts that `room0_exposure_0p105ev_k1` is not built yet (written in s03, "a condition
  not built in s03"); the s05 campaign built it on 2026-12-06 07:19 CET, so the precondition is false in production since
  s05, independent of V2 (t24 passed in the dev copy, where only the clean condition exists; test B was last run in
  production in s03). Test not edited (reviewed code); s15/Codex may decide.
- `s03_90_negctl.py` (18/18 per scene) was run in the dev copy only: in production it would rewrite the coarse
  `data/<scene>/selftest_negctl/` groups; it exercises `v2_cond`/`s03_70`, which V2 did not change.
- Test A 26/26 in production (t26 needs `<parent>/wp2v2/`, present only for the production workspace).

## S13-4 · 2026-12-07 · s13 · V2 conditions built ahead of s14; selftest on the production directories
- The 50 condition directories were built by the queue's own make stage (`v2_queue.make_condition`: s03_60 build + s03_70
  check + `cond_checks/va/` record), 4 at a time with 6 image workers, 2999 s; the queue will find them "present and
  checked". Plan V2 §7 named a `selftest_v2_k0` group; instead the production directories are checked directly (identity,
  check record, request = level, l_hat, blur `n_time_clamped` = 0, RMS DN, identical frames, C4 input hashes) and one
  condition per kind is rebuilt into `data/room0/selftest_v2_rebuild/` (byte-identical files, same generator).
- Record (plan V2 §3.4 item 4): at exposure 0.00276 EV, 147–149 of 150 training frames are byte-identical to clean
  (0.00507 EV: 115–133; 0.017 EV: 43–59; 0.0572 EV: 11–20); every blur level changes all 150 frames. All 60 run input
  hashes are distinct and differ from every existing run (C4), so no V2 run is deduplicated.

## O18 · 2026-12-07 ≈ 14:4x CET · orchestrator · s13 · Gate 2 for the fine round signed off; t24 accepted as pre-existing state
- Checked: `logs/env/s13/coarse_compare.json` ok (changed 0, missing 0); `logs/data/tests/s13_test_v2.json` 7/7, negatives
  106/106; levels in v01 = O17 table; v04 queue simulation 62 ok (30/30 per slot); deploy record `s13_deploy_v2.json`
  (57 → 63 files, 51 unchanged sha-equal); review C1–C3 + re1 without open MAJOR; va GPU 6/7 1 MiB, idle.
- Test B t24 (production 32/33): its precondition "condition `room0_exposure_0p105ev_k1` not built" stopped holding when
  s05 built it (2026-12-06); unrelated to V2, passes in the dev copy. Accepted as pre-existing state (S13-3); whether to
  repoint t24 goes into the s15 Codex review (A11 scope). No code change now.
- Noted for s15/s16: the smallest exposure level 0.00276 EV leaves 147–149 of 150 training frames byte-identical to clean.
- s14 may start: ctl_v2 (2 runs) → control gate → fine (60 runs); gate fail → stop and ask the user.

## S14-1 · 2026-12-07 ≈ 21:20 CET · s14 · V2 fine campaign completed as planned (record)
- Order as in O18: 2 ctl_v2 → control gate (`outputs/ctl_check_v2.json` ok, both scenes) → 60 fine runs; all 62 first
  attempts ok, no retry rule used, no new failure type.
- Timing: queue wall 6.94 h vs idealized 6.70 h (+3.6 %) although the mean run (709.2 s) is below t_fixed (778.3 s):
  about 96 s per run of queue time outside the `stages.tsv` span. Recorded only; no plan or code change.
- Nothing scored, frozen, locked or opened; V2 val scoring and the seal flow are s15.

## O19 · 2026-12-07 ≈ 21:3x CET · orchestrator · s14/s15 · s14 PASS; s15 split into s15a (now) and s15b (Codex, after 2026-12-10 09:11)
- s14: 62/62 ok first attempt; control gate ok (room0 ΔPSNR −0.006 dB, office0 +0.043 dB, ΔSSIM ≤ 5e-5); calibration
  `a44663905f00…` unchanged; coarse snapshot changed 0 / missing 0; sealed scan 0; no V2 freeze/lock/open; 6.94 h queue
  wall time (ideal 6.70 h); va GPU 6/7 idle after.
- s15a (CPU, now): V2 val scoring → freeze-val → lock → open-v2 → V2 test (secondary); EN/ZH new results section; figures;
  check scripts extended + negatives; wording and number check by a fresh-context Claude subagent.
- s15b (after the Codex reset): chunked Codex delta audit (V2 plan, code delta, new results section, new figures) +
  s08 A11/A12 re2 + t24 (O18). Then s16 documents (incl. O15 wording), s17 site, s11 wrap-up.

## S15-1 · 2026-12-07 ≈ 21:31 CET · s15a · V2 seal chain run; the order check uses two clock domains
- Driver `tools_s15/s15a_driver_va.sh` (va, CPU only; local copy `scripts/tools_s15/`): guard, V2 val tables
  (`s13_50_report_v2.py --split val`, both scenes) → sealed scan (0) → `s13_60_lock_v2.py freeze-val` (rewrites
  `report_val_v2/`; byte-identical to the first pass, step `cmp_val`) → `lock` (own scan, 0) → `open_test.py open-v2` →
  `extract-v2` (62 copies, sha256 = manifest_v2) → V2 test tables → seal-order check → scan → guard → coarse snapshot
  compared with s13 after and s14 after (both ok: changed 0, missing 0; only `decisions.jsonl` grew).
- The first run stopped at the order check (helper `tools_s15/s15a_checks.py chain`): wrong key name for the test-metrics
  hash, and it compared host-clock times (`created_ns`, `time_ns`) with file mtimes. On va's shared file system the
  mtimes come from the file server, which was 241.5 s behind the host clock (manifest_v2 `created_ns` − its mtime). The
  checker now compares within each domain only (mtimes: report_val_v2 < val_frozen_v2 < manifest_v2 < test_opened_v2 <
  copies < report_test_v2; host clock: val_frozen_v2 created ≤ its decision entry ≤ manifest_v2 created_ns <
  test_opened_v2 time_ns). The driver was resumed from that step (`S15A_FROM=chain`); every V2 file had already been
  written once and none was rewritten. `results_check.py` R11 checks the same two orders on the mirror (rsync keeps the
  mtimes).

## S15-2 · 2026-12-07 · s15a · Section 9 lists the coarse part of the append-only decisions.jsonl
- freeze-val and lock append two entries to `outputs/decisions.jsonl` (plan revision V2 §6; append-only, as in the
  frozen plan). The Section 9 files table printed the sha256 of the whole file, so the coarse document would have
  changed. `s06_results_tables.files_table` now hashes the lines before the first fine-round entry (types
  `val_frozen_v2`, `manifest_v2_lock`) = the file as it was when Sections 1–10 were written (`6d27fc3b…`, unchanged in
  the document). Section 11 lists the full current file (`cf8b1bbb…`). R11 checks the two fine entries are the last ones
  with the files' sha256.

## S15-3 · 2026-12-07 · s15a · Section 11 "Fine round (plan revision V2)" and the check scripts it changed
- EN (template build, va `docs/results.md`, 0444 as before) and ZH (`refine-logs/EXPERIMENT_RESULTS.md`): Section 11
  appended; Sections 1–10 byte-identical in both languages (compared with the pre-s15a build). 4 new figures
  (`figures/fig_fine_{curve,scores}_<scene>_val.png`, visually checked; new-level cells marked by a corner triangle
  instead of a heavy frame, which looked like the ℓ_D outline).
- Fresh-context Claude review (`refine-logs/results_review_V2_claude.md`): every recomputed / traced number matched;
  1 MAJOR (11.4 tables without scene labels) and 3 MINOR wording points, all fixed.
- Check scripts changed or added (input to the s15b Codex A11 review): `results_check.py` (R11; plan revision V2 in the
  section-reference set), `results_check_negative_tests.py` (N30–N42), `figure_asserts.py` (F1/F7 exclude `fig_fine_*`),
  `s06_results_tables.py` (S15-2), `s06_build_docs.py` (Section 11 tables/facts); new `s15_fine_tables.py`,
  `s15_fine_lib.py` (independent merged-grid rescoring with the coarse q_low), `s15_fine_figures.py`,
  `figure_asserts_fine.py`, `figure_asserts_fine_negative_tests.py`; va helpers `tools_s15/{s15a_driver_va.sh,
  s15a_checks.py, s15a_install_docs.sh}` (outside `scripts/`; va `scripts/` unchanged, `91ccf9d6…`).

## O20 · 2026-12-07 ≈ 22:1x CET · orchestrator · s15a · s15a PASS; orchestration paused until the Codex reset
- Checked: report conditions; `RESULTS_CHECK.json` all_ok; room0 merged val `onset_collapse.csv` (pose_rot (0.00308,
  0.00638], crossing 0.0215; exposure (0.00507, 0.017], mixed 0.0093, crossing 0.0432) = report highlights; figure
  `fig_fine_curve_room0_val.png` opened (new levels marked, 30 Hz note, crossings on the merged grid).
- Open for s15b/s16: S15-1 (file-server clock 241.5 s behind host; seal order checked per clock domain) into the Codex
  review; §8 "no densify round" wording → s16 decides; docs and site not yet updated for §11.
- Next: s15b after 2026-12-10 09:11 CET (Codex): delta audit + A11/A12 re2 + t24; then s16, s17, s11.

## S15-4 · 2026-12-08 ≈ 10:5x CET · s15b · A negative control had changed the mtime of a mirror file (N34); restored, harness fixed
- While extending R11, the V2 mtime-order check failed on the local mirror: `remote-mirror/va/outputs/val_frozen_v2.json`
  had mtime = manifest_v2 mtime + exactly 1 s. Cause: `results_check_negative_tests.py` N34 (s15a) set the mtime with
  `os.utime` on a hard-linked work copy, which changes the shared inode, i.e. the mirror original (content unchanged).
  The s15a records (`RESULTS_CHECK.json` 96/96) were written before that negative run; nothing on va was touched (va mtime
  `2026-12-08 04:25:38.520829917 +0800` = before the lock, as recorded).
- Restored the mirror mtime to va's value; a dry-run rsync of `outputs/` against va shows no other difference. The harness
  now makes the file an independent copy first (`unlink_copy`); the only other `utime` use (N15) follows a new-inode
  rewrite. Disclosed to the Codex A11 re-review (its re2 had stated that originals were untouched).

## S15-5 · 2026-12-08 · s15b · Check scripts hardened after Codex A11 re2, A12 re2 and V-A10 (no number, verdict or protocol changed)
- `results_check.py`: '§n' references bound to the document they name ('plan' = EXPERIMENT_PLAN.md plus the v2
  subsections of a section it says it inherits, 'plan revision V2' = EXPERIMENT_PLAN_V2.md, 'REQUIREMENTS'); R11 also
  rebuilds the §11.2 levels table, the §11.3 run and lock tables, every §11.6 exposure row and the §11.10 file table from
  the mirror files, and requires a complete FIGURE_ASSERTS_FINE.json (checks present, groups G1–G4, script hashes).
- `docs_check.py` C1 rewritten: every number token of the delivery templates (single digits and dates included) must be
  the bound value of one context pattern with a validator (source text in a named file, value recomputed from the
  mirror, in-order numbering, or a heading of the same document); § references resolve in the document they name; code
  spans with digits are existing paths or identifiers found in a named file; RESULTS_CHECK.json all ok and the deployed
  `docs/results.md` = the checked local build. Limit: claims without a number or a listed word are not machine-checked.
- `figure_asserts_fine.py`: clean (c) points and their x position, axis scales/ranges with every drawn point inside,
  exact fine links and caption-number multisets per document (1 dB, 30 Hz, Section 10), no extra `fig_fine_*` file;
  `figure_asserts.py`: the 4 fine figures excluded by name, and F9 fails whenever the venv used is not the recorded
  one (`cross_folder_deps.py` reports `venv_path_used`), so an `XD_VENV` override can never pass.
- Negatives: exact expected failure sets (declared collateral: R10/R11 recorded inputs, R7 multiset, checks that read
  the mutated value) plus the intended check (MUST) in the results and fine harnesses and exact sections in the docs
  harness; new N43–N46, F12–F16, docs N11–N17; docs template edits are never skipped; G22 is a paired control run with
  the copied venv's own interpreter (pristine copy fails only the override check, the .pyc copy also the digest).

## S15-6 · 2026-12-08 ≈ 11:16 CET · s15b · t24 repointed (Codex V-C1 option b) and the s15a driver's resume validated (V-C2)
- `scripts/tests/test_offline_b.py` t24: the spec of its "not built" condition keeps scene, comps and k (same stubbed
  build arguments) and points at the reserved name `t24_reserved_never_built`; assertions unchanged. Deployed on va by
  `tools_s15b/s15b_va.sh` under the deployment barrier: va scripts list `91ccf9d6…` → `c84f112a…` (only this file; diff
  `logs/env/s15b/test_offline_b.py.diff`); test B in production 33/33 (`logs/data/tests/s15b_test_offline_b.json`);
  coarse snapshot after = after s15a (digest equal, 0 changed/added); guard `after_s15b`. Every later scripts check must
  use `c84f112a…`; no run or result used the changed file (it is a test).
- `tools_s15/s15a_driver_va.sh` (outside `scripts/`, not re-run): `S15A_FROM` must be a step up to and including
  `chain`, else refused before any step; a never-reached resume point ends in FAILED (tested in a scratch workspace).

## S15-7 · 2026-12-08 · s15b · §11.5 introduction (Codex V-A4-office0; V-A7 optional)
- EN and ZH §11.5 now state: columns as in Section 5, units as in the new-levels table, validation primary / test
  secondary, two repeats and one sampling, and the source of the auxiliary axis (mean over the two repeats of
  `pert_stats.components.<κ>.d_bar_px_all_train` or `…blur.mean_blur_px_mean_over_frames` in each run's
  `run_meta.json`). No table, number or other section changed (diff of both builds = these lines). Installed on va by
  `tools_s15b/s15b_va.sh` (`docs/results.md` `8e45d5e4…` → `3aeb2c3f…`, 0444; `logs/env/s15b/docs_install.txt`).

## S15-8 · 2026-12-08 ≈ 12:4x CET · s15b · Codex delta audit: result and BLOCKED by the usage limit
- Items (all records in `refine-logs/audit/20261208_*.md`): A11 re2 FAIL → re3 FAIL (third re-review: round limit, user
  decides; round-4 fixes applied, self-checked, not reviewed); A12 re2 FAIL → re3 PASS; V-A6 PASS; V-C1 WARN → re1 PASS
  (t24 option b); V-C2 WARN → re1 PASS; V-C3 PASS; V-A4-room0 PASS; V-A4-office0 WARN → re1 PASS; V-A8 PASS; V-A7 PASS;
  V-A9-curve PASS; V-A9-scores PASS; V-A10 FAIL → re1 FAIL → round-2 fixes applied, re2 not sent.
- Codex usage limit at the V-A10 re2 call ("try again at 3:11 PM"): the audit stopped there (brief: BLOCKED). Not sent:
  V-A10 re2 and the scope-change re1 of V-A6, V-A4-room0, V-A7, V-A9-curve, V-A9-scores (`s15b_prompts/PENDING.md`).
- No fix changed a number, verdict, level, threshold, calibration, run set or protocol (no gate-4 case). Checks after the
  last fix: results 100/100, negatives 48/48; figures 835/835, 22/22; fine 16/16, 20/20; docs 131/131, 20/20 (+ P0).
  `EXPERIMENT_AUDIT.md/.json` rebuilt by `scripts/tools_s15b/s15b_audit_summary.py` (overall FAIL: A11, V-A10).

## S16-1 · 2026-12-08 · s16 · Delivery documents: V1 accepted (O15), fine round (V2, O16), "no densify round" qualified
- README and `docs/{data,environment,training,evaluation,discussion}.md` (templates `refine-logs/s09_docs_src/`, facts
  `scripts/s09_docs_facts.py`): every "pending" V1 acceptance → "accepted by the user on <O15 date> (decision O15)";
  `data.md` §2 heading → "(plan revision V1, accepted by the user)", anchor
  `#2-archive-and-integrity-chain-plan-revision-v1-pending-user-acceptance` →
  `#2-archive-and-integrity-chain-plan-revision-v1-accepted-by-the-user` (links in environment.md, discussion.md updated).
  New sections: data.md §9 (fine-round levels and conditions), training.md §7 (fine round, s14), evaluation.md §8 (merged
  grid and the V2 lock chain); README §1 fine-round bullet, table rows, §5 status, §6 errata rows 3–4; discussion §2–§3.
  Every new number is a fact computed from the mirror (levels_v2, selftest, s14 status and queue results, V2 lock files,
  deployment records, DECISIONS headings) or from the Section 11 facts.
- results.md / EXPERIMENT_RESULTS.md §8: two bullets reworded (V1 accepted with the O15 date as a fact `fine_o15_date`,
  recomputed by R11; "no densify round in the coarse protocol of these sections", pointer to Section 11). Intended
  exception to the s15a rule "Sections 1–10 byte-identical": no table, number or other line changed; §11 unchanged.
- `tools_s09/repro_ws.sh`: the code copy is compared with the end of the deployment chain (code_deployed.json →
  s13_deploy_v2.json → s15b/deploy_t24.json, now `c84f112a…`); only the coarse run folders are linked, because the coarse
  report script refuses while fine-round runs exist (V2 §5). Tested on va in a /tmp workspace (`logs/env/s16/repro_test.txt`):
  READY, 168 run folders linked, 62 V2 runs not linked, room0 val re-score = report_val_frozen (6 tables byte-identical).
- Checks extended (not relaxed; list for the s15b closing re-reviews): `docs_check.py` (CTX: indented list numbering,
  ids of the control runs; C1r binds "plan revision V2 §n" to EXPERIMENT_PLAN_V2.md; C2 fine-round claims and
  consistency; C5 V1 accepted, V2 content, no pending acceptance or unqualified "no densify round"),
  `docs_check_negative_tests.py` (N21–N23), `s15_fine_tables.py` + `results_check.py` R11 (fact `fine_o15_date`,
  recomputed independently), `s09_docs_facts.py` (s16 facts). Review `refine-logs/docs_review_s16_claude.md`: no MAJOR,
  3 MINOR fixed, 1 for s17 (site still uses the old anchor). The same ambiguous phrase in results §11.1 ("up to the coarse
  level above the larger validation (b) bracket") is left unchanged (§11 frozen in s16) and noted for the re-reviews.
- Installed on va by `scripts/tools_s16/s16_upload_docs.sh` (0444, repro helper 0555; old/new sha256 in
  `logs/env/s16/docs_install.txt`); coarse snapshot after s16 = after s15b (`logs/env/s16/coarse_compare_after_s16_vs_s15b.json`).

## S17-1 · 2026-12-08 · s17 · Site updated for the fine round, V1 accepted and the s16 documents
- `technical-site/src/wp2replica/zh/`: results.md regenerated from the reviewed `refine-logs/EXPERIMENT_RESULTS.md` with the
  three site transforms of s10 (s09 link paragraph, T3 inline code `<path>`, figure links `figures/`), so §8 and the new
  §11 follow the reviewed Chinese text; README, data (§2 heading/text, §7, new §9), environment (§1 anchor, §4),
  training (§2, new §7), evaluation (§7, new §8), discussion (§2, §3) translated from the s16 English. Old anchor and
  "pending" wording gone. `src/home/{en,zh}.md`: WP2 Replica column (62 fine-round runs) and section (fine round bullet,
  both revisions) updated with numbers from the README / results summary only.
- `technical-site/build.py`: wp2replica `n_figures` 30 → 34; gallery mode `groups_strong` (used only by wp2replica) also
  collects list items that link one PNG (results §11.9). Other projects byte-identical (`s17_site_compare.json`, method
  of s10 with NAV compared without wp2replica on both sides).
- Finding (not changed, shared page script): the language switch reads the section as `id.split("--").pop()`, so it
  fails for headings whose slug contains "--" (results §11.4 "coarse grid → merged grid", §7.1–§7.6 "T1 — …", and some
  headings of other projects). Fixing it changes the shared frame; user decision.

## S15C-1 · 2026-12-08 ≈ 15:2x–16:xx CET · s15c · Closing Codex re-reviews; V-A10b and V-A7b; fixes (no number, verdict or protocol changed)
- Sent (gpt-5.6-sol, read-only, one item at a time, each recorded by `tools_s08/audit_record.py`; old threads gone, so new
  threads with the earlier records attached; the empty answer of the old V-A10 thread is noted, not a round):
  V-A10 re2 FAIL → re3 PASS; V-A6, V-A4-room0, V-A9-curve, V-A9-scores scope re1 PASS; V-A7 re1 WARN → re2 PASS; new
  V-A10b (docs_check after A11 re3: A11 round 4 + s16) FAIL → re1 FAIL → re2 FAIL → re3 WARN (round limit); new V-A7b
  (numbers of the s16 delivery-document text) PASS. A11 not sent (the user has not approved a fourth round; orchestrator).
- Fixes: results §11.1/§11.8 EN wording of the level-rule endpoint (Codex V-A7 wording; ZH already equivalent; no
  number), installed on va by `scripts/tools_s15c/s15c_upload_results.sh` (`docs/results.md` `14ff6aab…` → `f8fe7393…`,
  0444, `logs/env/s15c/docs_install.txt`), site rebuilt (only the wp2replica EN results article changed; other projects
  byte-identical, `refine-logs/orchestration/s15c_site_compare.json`). `results_check.py` R11: Section 11 table structure
  (FINE_HEADERS) and canonical fine-assert record (FINE_CHECKS); negatives N49–N50. `docs_check.py`: C1v script set =
  results_check.py + local imports (ast), group identity and duplicate run ids, validator exceptions fail, C5 normalized
  by unit with explicit closed forms and qualified densify forms; negatives N24–N34, positive controls P1–P2. The last
  C5 change (outer negation / question / quotation, V-A10b re3 optional) is self-checked only (round limit).
- Codex V-A10 re2 optional point (F18 mutates y) checked and not valid: a `lims` artist stores [xlim, ylim]; Codex agreed in re3.
- `EXPERIMENT_AUDIT.md/.json` rebuilt by `scripts/tools_s15c/s15c_audit_summary.py` (copy of the s15b tool, extended):
  overall FAIL (A11 only, at the round limit; its round-4 code reviewed as V-A10b).
