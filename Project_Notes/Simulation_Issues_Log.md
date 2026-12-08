# Simulation Issues Log

> **TO REMOVE FROM GIT LATER (Cole, 2026-12-03).** A copy of this file was
> pushed to the publication repo (`Project_Notes/Simulation_Issues_Log.md`) as a
> temporary working copy. It is an internal working document, not a
> publication file: remove it from the repo before publication
> (`git rm --cached`, then add it to `.gitignore`). The master copy lives in
> `Sim4Life\9.2\Simulation_Issues_Log.md`.

Tracking log for scientific and code issues found in `SIM4LIFE_Guide_Notebook.ipynb` and the results in `Simulation_Results/Publication_Results_Final`.

Locations are given by the notebook's markdown headers (Section → Subsection).

**Status key:** 🔴 Unresolved · 🟡 In progress · 🟢 Resolved

Log started: 2026-11-17

---

## Summary

| # | Issue | Severity | Status |
|---|-------|----------|--------|
| 1 | DV-U Isotropic Test thresholds not current-normalized | High | 🟢 Resolved |
| 2 | Duplicate filter flags distinct fibers as duplicates | High | 🟢 Resolved |
| 3 | Batch anisotropy loop uses wrong simulation's E-field | High | 🟢 Resolved |
| 4 | Anisotropic conductivity tensor depends on electrode montage | High | 🔴 Unresolved |
| 5 | Peak vs. RMS (√2) inconsistency in current normalization | High | 🟡 Data + notebook converted to peak; renders/heatmaps pending |
| 6 | Peripheral fibers all initiate at node[0] (possible end-of-fiber artifact) | High | 🔴 Unresolved |
| 7 | Modeled roots (T7–L2) don't match target muscles (L5–S2) | Medium | 🔴 Unresolved |
| 8 | Experimental impedance correction may be unnecessary / adds √2 | Medium | 🔴 Unresolved |
| 9 | `clone_sim()` cannot run | Medium | 🟡 Function fixed; loop bug |
| 10 | Coarse 10 mm grid in leg region | Low | 🔴 Unresolved |
| 11 | `aniso =- False` typo | Low | 🟢 Resolved |
| 12 | Femoral motor filter misses lowercase `dorsal` | Low | 🔴 Unresolved |
| 13 | DO-C cord current inconsistent with thresholds | Low | 🔴 Unresolved |
| 14 | Low simulated impedances (no stratum corneum) | Low | 🔴 Unresolved |
| 15 | DM-C / DM-R soleus thresholds don't match Thatcher et al. | High | 🟡 Investigating |
| 16 | NEURON runs end at 6.01 ms, so recorded spikes only travel ~26 cm (not a fibre/sensor cut) | Low | 🟢 Explained |

---

## To-do (updated 2026-12-01)

The live task list, shared between Cole's two Claude accounts. Tick items here and add a Change log row when something changes. How-to details are in `CLAUDE.md` (§3 restart, §6.6 depol renders, §7.1 pages, §13 resume checklist).

**Now (Sim4Life was restarted 2026-12-01 13:37, fresh session)**

| # | Task | Status | Notes |
|---|---|---|---|
| T1 | Open JupyterLab inside Sim4Life + Analysis tab, then reload cells and `claude_tools\depol\depol_pipeline.py` | 🔴 | Needs Cole at the machine (CLAUDE.md §13 steps 1–4) |
| T2 | Re-render **DO-I** depol, Normal + Reversed | 🟢 12-01 (see change log; frozen folder still to delete) | First `prepare_projection_animation("DO-I - Depol Normal", rebuild_cache=True)` and check 100→200→500 mA by eye. Frozen Reversed frames moved to `DO-I - Reversed/Animations/depol_FROZEN_2026-11-26/` (delete after T2) |
| T3 | Render **DH-C** depol, Normal + Reversed | 🟢 12-02 | Front QC was marginal at setup (0.184 / 0.158 vs 0.15) |
| T4 | Build + send compact Polarity pages for DO-I and DH-C | 🟢 12-01/02 | `build_html_offline.py <cfg> --anim depol --polarity "<cfg> - Reversed" --compact` |
| T5 | Save the project between render pairs; log memory/handles before each | 🔴 | Restart Sim4Life after ~4 pairs (froze at 8.3 M handles / 103 GB) |

**Reversed simulations**

| # | Task | Status | Notes |
|---|---|---|---|
| T6 | Extract **DV-PI - Reversed** (CSV → spike sites → `node_rename` → spike table → spheres) | 🟢 2026-12-01 | CSV + spike table in `Publication_Results_Final/DV-PI - Reversed/`, 44 spheres (15 µm). Project not saved yet. No `electrode_combinations` entry needed (Cole: Reversed configs use the same electrodes) |
| T7 | Rerun **NEURON - DV-PU - Reversed** | 🟢 ran remotely (downloaded 12-02, `6df4a3d1`), extracted 12-03 (34 spheres) | Local run killed by the 11-27 restart. Suggest the remote server (DV-PI Rev took 3.6 h there). Needs Cole's launch/approval |
| T8 | Rerun **NEURON - DO-C - Reversed** | 🟢 downloaded 12-01, extracted 12-02 | Failed 11-25 (neuron group 16); never re-ran. Check in the GUI task list; if group 16 fails again, inspect that fibre |
| T9 | After T6–T8: depol layers + renders + pages for DV-PI, DV-PU, DO-C | 🟢 DV-PI + DO-C done 12-02, DV-PU 12-03: **all 9 depol pairs done**. Note: DV-PI depol layers are not in the saved project (built after a save, lost at the 12-03 restart); renders/pages unaffected, rebuild (~2 min) only if needed in Sim4Life | `setup_depol_pair(base)` then `render_depol_pair(base)`; add their pads to `ROLE_PADS` first |

**Pipeline / QC improvements**

| # | Task | Status | Notes |
|---|---|---|---|
| T10 | Add a 300-vs-500 mA (or sphere-free) frame check to the render QC | 🔴 | The 100-vs-500 check passed on frozen DO-I Reversed frames because spheres appeared |
| T11 | Run the hotspot coverage audit (`claude_tools\depol\q_hotspot_audit.py`) | ⚪ Optional | Offered 11-26, not run |
| T12 | Decide on depol MP4s and the master all-config page (Config dropdown + Polarity) | 🟢 master pages done 12-03 (`Animations/Master/`, full + compact); MP4s still not wanted | Cole: no MP4 for now. Compact pages are 24–29 MB each |
| T13 | Depol smoothing: consider σ ≈ 1 mm instead of 2.5 mm | ⚪ | 2.5 mm keeps ~46% of peak (≈ −7 dB dimmer) |
| T14 | Delete the old `DEDSSIGN::DV-I::...` test layers from the project | ⚪ | Hidden, unused |
| T15 | Confirm which DH-C `master` output is current | 🔴 | A later re-render failed (black nerves) |
| T17 | **Machine crashes (blue screens)** — 4 unexpected restarts 11-26…12-02, none before 11-26 (history from 11-03) | 🔴 | Stop codes 0x1A MEMORY_MANAGEMENT (11-26 13:39), none/hard reset (12-01 08:59), 0x0A IRQL (12-02 07:37), 0x116 VIDEO_TDR_FAILURE after nvlddmkm errors (12-02 17:05). Suspects: 4×32 GB Kingston Fury DDR4 at XMP 3200 on an ASUS board (BIOS 1402, 2023) — classic instability, exposed once Sim4Life used ~100 GB; and the NVIDIA RTX PRO 4000 Blackwell SFF driver 32.0.16.2114. Next (needs Cole/IT at the machine): memory test, try XMP off, BIOS + NVIDIA driver update; analyse `C:\Windows\MEMORY.DMP` (no debugger installed). Diagnosed read-only 2026-12-03 |
| T17 | **Revisit and check the threshold boxplots** now in the repo (`Figures/Threshold_Boxplots/`, from `Publication_Results_Final/Figures/`) | 🔴 | Cole 2026-12-03: added to git but must be revisited and checked (which data/configs/version they show, still current?) |
| T18 | Make the repo notebook's file paths relative (`Code/SIM4LIFE_Guide_Notebook.ipynb`) | 🔴 | Structure works with `Code/` as working folder (`modules.*`, `Functions.*`), but cells still hold absolute paths (`os.chdir(...9.0)`, results folders, `Functions` path in the startup cell) |
| T19 | Add the Jeduk model DOI to the repo README citation | 🔴 | Placeholder "TODO" in README.md |
| T20 | Archive the extracted **DV-PU - Reversed** (`6df4a3d1`) and **DO-C - Reversed** NEURON `_Output.h5` (~37 GB each) from C: to D: | ⚪ Optional | Both extracted (CSV, spike sites, spheres, renders done). Ask Cole before every D: interaction; copy → verify size + SHA-256 → ask → remove only the `_Output.h5` from C: (CLAUDE.md §3) |
| T21 | **Repo visibility: the GitHub repo is PUBLIC** (checked anonymously 2026-12-03) | 🔴 Soon (Cole) | Advice given: make it private now (Settings → Danger Zone), add collaborators; share results outside the lab via an OSF private project + view-only link (or a UBC OneDrive link). GitHub has no "unlisted / link-only" repos. Before going public again: (1) **`Sham_Trial_Data` is still in the git history** (untracked 12-03 only) → remove with `git filter-repo`/BFG + force-push + ask GitHub support to purge caches; check with the PI whether it counts as a data incident; (2) the `master` MP4s show the undisguised full-body Jeduk front view (IT'IS licence); (3) remove `Project_Notes/` (CLAUDE.md + this log) |
| T16 | (Later) Fixed-intensity NEURON runs with a longer simulation time (~15 ms) to follow spike propagation along whole fibres | ⚪ Later | Cole 2026-12-01: titration runs end at 6.01 ms, so spikes are only followed ~26 cm (Issue 16). Not now |

Older open items: Issues 4–8, 10, 12–14 above, Open questions, Cleanup Plan C1–C4.

---

## Simulation Run Tracker

Each configuration needs three simulations, run in this order:
1. **EMLF**: isotropic field, 100 V on the anodes, 0 V on the cathodes.
2. **EMLF – Anisotropic Conductivity**: the tensor mapped from the EMLF field and applied to white matter and nerve, then current-normalized (Voltage Multiplier).
3. **NEURON**: titration on the normalized anisotropic field. Output: `Titration - <config> <date>.csv` + `<config>_spike_locations.csv`.

Configurations below are taken from the `electrode_combinations` dict (**EMLF Setup → Defining Electrode Combinations**), plus **DM-C - Reversed** (added to the dict later, under **Graphing → Reading CSVs into DF's**).

| Config | Cathode(s) | Anode(s) | EMLF | EMLF – Aniso | NEURON | Evidence / notes |
|---|---|---|---|---|---|---|
| DV-U | midline | umbilicus L + R | 🟢 | 🟢 | 🟢 | Titration CSV 2026-09-17 + spike locations |
| DV-PU | paraspinal L + R | umbilicus L + R | 🟢 | 🟢 | 🟢 | Titration CSV 2026-09-17 + spike locations |
| DV-I | midline | iliac L + R | 🟢 | 🟢 | 🟢 | Titration CSV 2026-09-17 + spike locations |
| DV-PI | paraspinal L + R | iliac L + R | 🟢 | 🟢 | 🟢 | Titration CSV 2026-09-17 + spike locations |
| DM-C | midline | caudal midline | 🟢 | 🟢 | 🟢 | Titration CSV 2026-09-17 + spike locations |
| DM-R | midline | rostral midline | 🟢 | 🟢 | 🟢 | Titration CSV 2026-09-17 + spike locations |
| DO-I | 10 cm L + R | iliac L + R | 🟢 | 🟢 | 🟢 | Titration CSV 2026-09-17 + spike locations |
| DO-C | 10 cm L + R | caudal midline | 🟢 | 🟢 | 🟢 | Titration CSV 2026-09-17 + spike locations |
| DH-C | 10 cm L + R | `Cathode_midline` (acts as anode) | 🟢 | 🟢 | 🟢 | Titration CSV 2026-11-24 + spike locations (tracker updated 2026-11-26 from the output files) |
| DM-C - Reversed | DM-C with polarity reversed | | 🟢 | 🟢 | 🟢 | Titration CSV 2026-10-08 + spike locations. Added to tracker 2026-11-19 (confirmed complete by Cole) |

Status for the 8 completed configs comes from their NEURON outputs in `Publication_Results_Final` (a NEURON run needs both EMLF steps first). DH-C EMLF is marked complete because the anisotropic DH-C input file was built from its tensor.

**DH-C: steps remaining** (superseded 2026-11-26: the NEURON outputs D9–D10 exist in `Publication_Results_Final/DH-C/`, so D1–D10 are complete. The table below is kept for history.)

| Step | Where (notebook section) | Status |
|---|---|---|
| D1. Finish anisotropic EMLF solve (external iSolve rerun, 5 MPI processes, started 2026-11-17 after an out-of-memory crash) | Command line → `DH-C_rerun.log` | 🟡 Running |
| D2. Check that the solver converged in `DH-C_rerun.log` | — | 🔴 |
| D3. Import the `_Output.h5` (set `results_dir` to the `v10_reloaded_Jeduk.smash_Results` folder; import only `67d0fbff-...`) | Additional Code → Importing Simulation Results | 🔴 |
| D4. Add `"DH-C"` to `electrode_combinations_surfaces` (Cole: `["CIC-LR", "CIC-LL"]`) | EMLF Post-Processing → Define Integration Surfaces Per Config | 🟢 |
| D5. Flux evaluators → refresh in GUI → field normalization (Voltage Multiplier) | Current Calculation Function / Field Normalization → One Simulation | 🔴 |
| D6. Record the normalization factor in `Current Normalization Data.csv` | Recording Measured Currents | 🔴 |
| D7. Set up the NEURON sim (clone + source → "Voltage Multiplier - DH-C - Anisotropic Conductivity"). Note: `clone_sim()` can't run (Issue 9) | NEURON Setup → NEURON Simulation Setup → Cloning | 🔴 |
| D8. Run NEURON - DH-C | Running Simulations | 🔴 |
| D9. Extract titration CSV → `Publication_Results_Final/DH-C/` | Data Extraction and Analysis → Titration Sensor Extraction | 🔴 |
| D10. Export spike initiation locations | Site of Spike Initiation Analysis → Exporting Spike Initiation Locations | 🔴 |

### Reversed-polarity configurations (checked 2026-11-26)

A reversed config doesn't need new EMLF sims. It reuses the original config's anisotropic EM sim, through a negated multiplier "Voltage Multiplier - <config> - Reversed - Anisotropic Conductivity" (made by `clone_sim(..., reverse=True)`). Each one needs: **R1** the NEURON run "NEURON - <config> - Reversed", **R2** the titration CSV in `Publication_Results_Final/<config> - Reversed/`, and **R3** spike initiation locations (`save_spike_tables('<config> - Reversed')`).

Source: iSolve logs in `Electrode_Montage_Variations_Thatcher_v10_reloaded_Jeduk.smash_Results` (UUID-named; the sim name is in each `_Input.log`), plus the `Publication_Results_Final` folder list.

| Config | R1 NEURON run | R2 Titration CSV | R3 Spike locations | Result file (`<id>_Output.h5`) | Remaining |
|---|---|---|---|---|---|
| DM-C - Reversed | 🟢 10-06 | 🟢 2026-10-08 | 🟢 | `b06a051d` (no longer in folder; already extracted) | — Done |
| DV-I - Reversed | 🟢 11-24 (9 h 49 min) | 🟢 2026-11-26 | 🟢 | `a3e26c1c` (39.9 GB) | — Done (41 hotspot spheres, 15 µm) |
| DV-U - Reversed | 🟢 11-25 05:52 | 🟢 2026-11-26 | 🟢 2026-11-26 | `2cafb341` (39.9 GB) | — Done (33 hotspot spheres, 15 µm) |
| DM-R - Reversed | 🟢 11-25 06:11 | 🟢 2026-11-26 | 🟢 2026-11-26 | `a1b9c266` (39.9 GB) | — Done (18 hotspot spheres, 15 µm) |
| DO-I - Reversed | 🟢 11-24 22:09 | 🟢 2026-11-26 | 🟢 2026-11-26 | `8f9a0210` (39.9 GB) | — Done (45 hotspot spheres, 15 µm) |
| DH-C - Reversed | 🟢 11-24 22:23 | 🟢 2026-11-26 | 🟢 2026-11-26 | `e97ccf03` (39.9 GB) | — Done (14 hotspot spheres, 15 µm) |
| DO-C - Reversed | ❌ Failed 11-25 00:15 | 🔴 | 🔴 | `91f7b428` (only `_Output_failed.h5`) | Rerun R1, then R2 + R3. Input regenerated 11-26 17:41 but no run followed (checked 12-01) |
| DV-PU - Reversed | ❌ Killed 11-27 00:53 | 🔴 | 🔴 | `6df4a3d1` (no output) | Local run started 11-26 16:42, killed at ~444/1248 groups when Sim4Life was restarted (local runs die with Sim4Life). Rerun R1 (remote suggested), then R2 + R3 |
| DV-PI - Reversed | 🟢 11-26 (remote, 3 h 36 min) | 🟢 2026-12-01 | 🟢 2026-12-01 | `ce8c7501` (37.2 GB, downloaded 11-26 21:11) | — Done (44 hotspot spheres, 15 µm) |

**Remaining work, in short:** *(superseded 2026-12-01 by the To-do list at the top: item 1 is done, items 2–3 are T6–T8. Kept for history.)*
1. **Extract 5 finished runs:** DV-I, DV-U, DM-R, DO-I and DH-C Reversed. Each needs a titration CSV and spike locations. Each `Publication_Results_Final/<config> - Reversed/` folder must be created first, and each config needs an entry in `electrode_combinations` so the graphing cells pick it up (only DM-C - Reversed is there now).
2. **Rerun DO-C - Reversed.** Neuron group [16] failed: `Nerve_root_L3_nerve_femoral_left_07`, Motor MRG 10 µm, in `Femoral_Nerves_Motor_(L2-L4)_10um`. The solver gives no specific cause; the group's own log ends with a normal titration (factor 1.71875 at node[65]). The run stopped after 11 min, and all other groups were discarded. The other reversed runs took about 3 h 40 min to 4 h, so this was an early failure. Try a plain rerun first. If group 16 fails again, look at that fiber.
3. **Run DV-PU and DV-PI Reversed** (needed, per Cole 2026-11-26). Both are already set up: a live-project query (`document.AllSimulations` / `document.AllAlgorithms`, 2026-11-26) shows "NEURON - DV-PU - Reversed" and "NEURON - DV-PI - Reversed", plus their "Voltage Multiplier - … - Reversed - Anisotropic Conductivity" algorithms with factors negated. `HasResults()` is False for both. Each run should take about 4 h, going by the other reversed runs; then R2 + R3. Not checked through the API: whether each NEURON sim's Source Settings point to the *reversed* multiplier. The source's `Producer` only gives internal names (`Multiplier11999` / `Multiplier12537`), which didn't tell the two multipliers apart. Worth a quick look in the GUI before launching.
   - Also in the project: an old-style "Voltage Multiplier - DM-C Reversed - Anisotropic Conductivity" (no " - " before Reversed) next to the newer "… DM-C - Reversed - …". It's probably left over from the first DM-C Reversed setup.

**Disk note:** the 5 unextracted outputs take about 200 GB. Once R2 + R3 are extracted they could be archived (like DM-C - Reversed's), if the raw sensor data aren't needed for animations.

**Caution:** unresolved Issues 3–6 may require re-running some EMLF-aniso or NEURON sims (and the animations made from them). Update this table if they do.

**Not tracked:** **DO-C Quasi Static** was an experiment (titration CSV 2026-11-17). No further sims or animation needed.

---

## Animation Tracker

One animation per configuration, made with `run_visualization(config, 15, ...)` (**Visualization → Visualization Master Function**). Output goes to `Publication_Results_Final/<config>/Animations/master/`.

**Stages**
- **A0: Prerequisites.** NEURON titration CSV in `Publication_Results_Final/<config>/`, and an anisotropic EMLF sim `"<config> - Anisotropic Conductivity"` in the project.
- **A1: Hotspots.** Hotspot spheres from the titration CSV (`hotspots=True`).
- **A2: Projection.** dE/ds surface projection (`projection=True`).
- **A3: Stage check.** Pre-flight snapshots (`check=True`).
- **A4: Sample render.** Optional quick preview (`render=True, sample_fps=3, stitch=True`).
- **A5: Back render.** `POSTtocheckcamP`, 764 frames.
- **A6: Front render.** `ANTtocheckcamPANT`, 764 frames.
- **A7: MP4.** Side-by-side `<config>_master_POSTtocheckcamP_vs_ANTtocheckcamPANT.mp4` (`run_visualization(..., stitch=True, stitch_format="mp4")`).
- **A8: HTML.** Interactive current-slider page `<config>_master_POSTtocheckcamP_vs_ANTtocheckcamPANT_interactive.html` (`make_interactive_html(anim, [BACK_VIEW, FRONT_VIEW])`). Not made by `run_visualization`; call it separately.

**Done = A7 MP4 + A8 HTML** (GIFs not required).

**Depol polarity renders (animation `depol`, status 2026-12-01)**: depolarization-only projections, Normal + Reversed, electrode colours by role, `master` renders untouched. Done = 8 views (764 frames per view, 572 per sphere-free view) + polarity page + compact copy.

| Config | Normal | Reversed | QC 100 vs 500 mA (back / front) | Polarity page | Compact (sent) |
|---|---|---|---|---|---|
| DV-I | 🟢 | 🟢 | 1.1–1.3 / 0.56–0.60 | 🟢 165 MB | 🟢 29.4 MB |
| DM-R | 🟢 | 🟢 | 0.71–1.04 / 0.25–0.31 | 🟢 140 MB | 🟢 23.9 MB |
| DM-C | 🟢 | 🟢 | 0.95–1.15 / 0.37–0.42 | 🟢 146 MB | 🟢 24.7 MB |
| DV-U | 🟢 | 🟢 | 1.02–1.34 / 0.52–0.57 | 🟢 158 MB | 🟢 26.4 MB |
| DO-I | ❌ | ❌ frozen | Normal 0.057 (refused); Reversed frames frozen | 🔴 | 🔴 |
| DH-C | 🔴 | 🔴 | setup: front 0.184 / 0.158 (marginal) | 🔴 | 🔴 |
| DV-PU, DV-PI, DO-C | ⛔ | ⛔ | Need Reversed NEURON results first | | |

**Status update 2026-11-26** (from the MP4/HTML files in each `Animations/master/` folder; supersedes the 11-19 table below)

| Config | MP4 | HTML | Overall | Notes |
|---|---|---|---|---|
| DV-U | 🟢 11-24 19:35 | 🟢 11-24 19:40 (94.4 MB) | 🟢 Done | Re-rendered with the current pipeline (fixes the background mismatch) |
| DV-PU | 🟢 11-24 20:22 | 🟢 11-24 20:26 (103.8 MB) | 🟢 Done | HTML just under GitHub's 100 MiB limit |
| DV-I | 🟢 11-24 21:08 | 🟢 11-24 21:12 (110.9 MB) | 🟢 Done | HTML over GitHub's 100 MiB limit |
| DV-PI | 🟢 11-24 21:55 | 🟢 11-24 22:00 (110.5 MB) | 🟢 Done | HTML over GitHub limit |
| DM-C | 🟢 11-24 22:45 | 🟢 11-24 22:50 (95.7 MB) | 🟢 Done | |
| DM-R | 🟢 11-24 23:39 | 🟢 11-24 23:44 (88.9 MB) | 🟢 Done | |
| DO-I | 🟢 11-25 00:29 | 🟢 11-25 00:33 (110.5 MB) | 🟢 Done | HTML over GitHub limit |
| DO-C | 🟢 11-24 18:34 | 🟢 11-24 18:38 (98.4 MB) | 🟢 Done | |
| DH-C | 🟡 11-24 13:35 | 🟡 11-24 13:37 (41.1 MB) | 🔴 Redo | Re-render on 11-25 failed: back frames (00:37–00:47) show black nerves even at 500 mA; front not rendered. Projection data checked OK (263/263 trajectories), but the Sim4Life display stopped following the current (also seen for DO-I in that session; session at ~8.1 M handles / 73 GB). Restart Sim4Life without saving, verify colours follow current, then re-render. Don't stitch from the current back frames |
| DM-C - Reversed | 🔴 | 🔴 | 🔴 To do | No Animations folder |

**Status** (from the files in each config's results folder, checked 2026-11-19)

| Config | A0 | A1 | A2 | A3 | A4 | A5 Back | A6 Front | A7 MP4 | A8 HTML | Overall | Notes |
|---|---|---|---|---|---|---|---|---|---|---|---|
| DV-U | 🟢 | 🟢 | 🟢 | 🟢 | 🟢 | 🟢 764 (11-05) | 🟢 764 (11-05) | 🟢 rebuilt 11-19 | 🟢 rebuilt 11-19 | 🟢 Done | Frames pass QC (100→500 mA change: back 2.02, front 0.72). MP4 618 fr, 4104×2048, 24 fps; HTML 501 steps × 2. Files `DV-U_master_...` |
| DV-I | 🟢 | 🟢 | 🟢 | 🟢 | 🟢 | 🟢 764 (re-patched 11-19) | 🟢 764 | 🟢 11-19 | 🟢 11-19 | 🟢 Done | Back re-patch passed QC (2.00). Files `DV-I_master_...` |
| DO-C | 🟢 | 🟢 | 🟢 | 🟢 | ⚪ skipped | 🟢 764 | 🟢 764 | 🟢 11-18 | 🟢 11-18 | 🟢 Done | QC back 1.76, front 0.44. Files `DO-C_master_...` |
| DV-PU | 🟢 | 🟢 | 🟡 | ❌ | 🟡 sample GIF only | 🔴 764 but INVALID | 🔴 764 but INVALID | 🔴 | 🔴 | 🔴 Redo renders | Renders of 11-19 (22:43 back / 22:50 front) show **no dE/ds projection at all**: nerves drawn black, only hotspots change. QC 100→500 mA: back 0.09, front 0.02; 4/30 unique frames. Batch QC also failed (0.000). Fix the projection display, then re-render both views |
| DV-PI | 🟢 | ❓ | 🔴 | 🔴 | 🔴 | 🔴 | 🔴 | 🔴 | 🔴 | 🔴 To do | Batch 11-19: setup ran, then error "Could not find Analysis TreeItem DEDSPROJ::DV-PI - Anisotropic Conductivity::SURFACE::VIEWER" (projection not built or not visible in the tree). No Animations folder |
| DM-C | 🟢 | ❓ | 🔴 | 🔴 | 🔴 | 🔴 | 🔴 | 🔴 | 🔴 | 🔴 To do | Same TreeItem error as DV-PI (batch 11-19). No Animations folder |
| DM-C - Reversed | 🟢 | 🔴 | 🔴 | 🔴 | 🔴 | 🔴 | 🔴 | 🔴 | 🔴 | 🔴 To do | Batch 11-19 pre-flight failed (looked for "DM-C - Reversed - Anisotropic Conductivity"). **Fixed 2026-11-22:** reversed configs now take the EM sim / multiplier / projection from the original config ("DM-C - Anisotropic Conductivity"); NEURON sim, titration CSV, hotspots and output folder stay "DM-C - Reversed". Needs the DM-C projection working first |
| DM-R | 🟢 | ❓ | 🔴 | 🔴 | 🔴 | 🔴 | 🔴 | 🔴 | 🔴 | 🔴 To do | Same TreeItem error as DV-PI (batch 11-19). No Animations folder |
| DO-I | 🟢 | 🟢 | 🟡 | ❌ | 🔴 | 🔴 | 🔴 | 🔴 | 🔴 | 🔴 To do | Batch 11-19: hotspots + projection reported to exist, but QC failed (0.000, projection not responding). Only `_view_tests` present |
| DH-C | 🔴 | 🔴 | 🔴 | 🔴 | 🔴 | 🔴 | 🔴 | 🔴 | 🔴 | ⛔ Blocked | Needs DH-C NEURON results first (Simulation Run Tracker D1–D10) |

Key: 🟢 done · 🟡 exists but unverified · 🔴 not done · ❌ failed check · ⚪ skipped (optional) · ❓ unknown · ⛔ blocked

**Status check 2026-11-22:** **3 of 10 done** (DV-U, DV-I, DO-C). The other 6 renderable configs are blocked by one problem: in the current Sim4Life session the dE/ds projection either doesn't exist in the Analysis tree (DV-PI, DM-C, DM-R) or doesn't display or respond to current (DV-PU, DO-I; DV-U also failed the batch QC, although its earlier frames are fine). This is the same symptom as the first DV-I patch.

Before more renders:
1. In the GUI, check that `DEDSPROJ::<config> - Anisotropic Conductivity::SURFACE::VIEWER` exists and is visible, and that the nerves change colour when you move the current.
2. Re-run the batch only once a manual check at 100 vs 500 mA clearly shows brighter nerves.

Batch log: `_batch_logs/batch_2026-11-19_1604.txt` (run via `Functions/batch_render.py`).

**DV-I back-view patch (2026-11-19), setup:** caller added to **Visualization Master Function: Example Calls** (under "Patch one or two scenes"). Patching is per scene, so it re-renders all of `ramp_100_500` (101–500 mA, frames 316–715) and `hold_500mA` (716–763), 448 frames. Then re-stitch the MP4 and rebuild the HTML. The HTML cache re-encodes the patched frames automatically, because it checks file modification times.

**DV-I back-view patch QC: first attempt FAILED (below); second attempt PASSED (2026-11-19, re-patched about 21:13).** Second-attempt checks: 100→200 mA change 0.75, 100→500 mA change 2.00 (normal range), 30/30 unique frames in 101–130 mA, smooth seam at frames 315→316 (0.010). MP4 (618 frames, 4104×2048, 24 fps) and HTML (501 steps × 2 views, 400 back-view frames re-encoded) were rebuilt after the patch.

First-attempt details:
- The patch ran: back-view frames 316–763 were re-rendered (manifest complete, 764 rows, no missing files), the colour scale matches (−40 to 0 dB, ref 10000), and the MP4 (618 frames, 4104×2048, 24 fps, same as DV-U/DO-C) and HTML (501 current steps × 2 views) were rebuilt afterwards.
- **But the patched back frames don't respond to current.** Hotspot spheres appear as current rises, but the |dE/ds| projection colours stay at the 100 mA look all the way to 500 mA.
  - Image change from 100 → 500 mA: DV-I back (patched) **0.09**, compared with 1.76 (DO-C back), 2.02 (DV-U back) and 0.62 (DV-I front, unpatched).
  - Only 4 unique images among frames 101–130 mA (other renders: 30/30). The manifest still says projection_scale went 1 → 5.
  - The patch also ran about 4× faster than the original render (448 frames in about 2 min), consistent with the view not redrawing.
- Likely cause (not confirmed): stale cached projection objects in that session. Before re-patching, run `prepare_projection_animation("DV-I - Anisotropic Conductivity", rebuild_cache=True)` and the pre-check (now in the example-calls cell). Then confirm the nerve colours brighten 101 → 200 → 500 mA before patching, and rebuild the MP4 + HTML afterwards.
- The batch cell now has the same 100 vs 500 mA check before and after every render, so this can't silently happen during an unattended run.

**DV-U background colour mismatch (found 2026-11-19): re-render both views.**
- The 3D-view background differs between DV-U's back and front renders, and from the newer renders. Measured as the most common grey level (0–255) inside the close-up crop:

| Config | Back @ 0 mA | Back @ 500 mA | Front @ 0 mA | Front @ 500 mA |
|---|---|---|---|---|
| DV-U | 60 | 58 | 81 | **100** |
| DV-I | 78 | 78 | 78 | 78 |
| DO-C | 78 | 78 | 78 | 78 |

- DV-U's front view also gets lighter partway through (81 at the pause → 100 from the ramp on), so its background changed during the render. DV-U's back view is darker than the standard 78.
- DV-U was rendered in early November with an older script/scene state; DV-I and DO-C (current pipeline) match each other, so re-rendering DV-U with the current pipeline should fix it.
- To do: re-render DV-U back + front (`overwrite=True`), check that both backgrounds read 78 (or at least match each other) at 0 and 500 mA, then rebuild the MP4 and HTML. The cached HTML frames re-encode automatically.
- Suggested check for every new render: the background grey level should be the same in back and front, and constant through the ramp.

**Batch moved to `Functions/batch_render.py` (2026-11-19, later):** the notebook cell is now a `run_batch([...], rerender_if_older_than={"DV-U": "2026-11-19"})` call. List: DV-U (re-render), DV-PI, DM-C, DM-C - Reversed, DM-R, DO-I. DV-PU removed (being rendered by hand); DV-I complete. Adds: config-prefixed output names, the pre-render scene check (spheres, shroud, electrodes shown + selected, viewers, camera), background-match check between views (blocks stitching), and MP4/HTML rebuilt automatically when older than the renders.

**Batch cell (2026-11-19, original):** **Visualization Master Function → Batch: Remaining Animations (MP4 + HTML)** renders DV-PU, DV-PI, DM-C, DM-C - Reversed, DM-R and DO-I in that order. It has a 75 min time limit, an 85 min hard stop, and a manual stop (create a `STOP_BATCH` file in `Publication_Results_Final`). It writes a log to `Publication_Results_Final/_batch_logs/`. The DV-I patch is not included, because it needs the manual pre-check.

**Next:** run `run_visualization(config, 15, dry_run=True)` for each 🔴/❓ config to fill in A1–A2 before a full render. DO-C Quasi Static doesn't need an animation (experiment).

---

## Planned Task: Master HTML (all configs + polarity) — 🟣 Brainstorming

Added 2026-11-26. **Status: ideas only, nothing built or changed yet.**

**Goal:** one interactive page like the current per-config HTML, with:
- a **Config** dropdown (all configurations);
- a **Polarity** option (Normal / Reverse) for each config;
- a clearer way to show **current direction**. At present the trajectory and nerve projections look the same in both polarities (|dE/ds| is magnitude only); only fiber activation changes.

**Ideas for showing direction** (vector field mapping was considered but would make the visual too busy):
1. **Signed dE/ds on the nerves** (Claude's main suggestion): a diverging colormap, red = depolarizing, blue = hyperpolarizing. The sign doesn't depend on which way the trajectory was drawn, and it flips with polarity, so it shows why activation changes. Needs a signed-log colour scale (dB doesn't handle sign) and new renders for each config and polarity (~50 min each).
2. **Electrode colours by role** (Cole's idea): cathodes red, anodes blue, matching the nerve colormap. A simple entity colour change in Sim4Life.
3. **HTML overlay labels:** "+"/"−" tags on the electrodes and a single anode→cathode arrow, drawn in the page rather than rendered. Flips instantly with the Polarity toggle; no re-render needed.
4. **Sparse streamlines:** about 5–10 faint current streamlines with small arrowheads, anode→cathode. Need to check what Sim4Life's Analysis streamline tools support.
5. **Skin surface potential** with a faint diverging map. Lowest priority: it competes with the nerve colours.

**Practical constraints:**
- **Size:** current per-config HTMLs are 89–111 MB (frames embedded). A single file with all configs × 2 polarities would be about 2 GB, so the master should be a small page that loads each config's frames from files beside it (also needed for GitHub's 100 MiB limit). WebP and/or smaller frames could cut each config 3–5×.
- **Reversed data:** only DM-C - Reversed has results extracted in `Publication_Results_Final`. DV-I, DM-R, DV-U, DO-I and DH-C Reversed sims ran but aren't extracted. DO-C Reversed crashed (no results). The page could disable "Reverse" where no data exists.

**Possible order (not agreed):** (1) build the master page from the existing renders, with dropdown, polarity toggle and overlay labels; (2) test signed dE/ds and electrode colours on one config before committing to re-renders.

**Ideas tracker**

| # | Idea | Proposed by | Status |
|---|---|---|---|
| 1 | Signed dE/ds on the nerves (diverging colours) | Claude | 🟡 Testing on DV-I (2026-11-26) |
| 2 | Electrode colours: cathodes red, anodes blue | Cole | ⚪ Not tested |
| 3 | HTML overlay "+"/"−" labels and an anode→cathode arrow | Claude | ⚪ Not tested |
| 4 | Sparse current streamlines with arrowheads | Claude | ⚪ Not tested |
| 5 | Skin surface potential, faint diverging map | Claude | ⚪ Not tested (lowest priority) |
| — | Full vector field map | Cole | ❌ Ruled out (too busy) |

**Test 1: signed dE/ds, DV-I vs DV-I - Reversed (started 2026-11-26)**
- **What's built:** new Sim4Life analysis layers `DEDSSIGN::DV-I::{SURFACE,TRAJECTORIES}::{BASE,VIEWER}`, separate from the existing `DEDSPROJ::DV-I - Anisotropic Conductivity::...` projection (left unchanged). Same trajectories (`collect_projection_trajectories()`), smoothing (5 mm, Savitzky-Golay order 3), 1 mm edge length, `Grid_filter_ents` surface and 5 mm projection distance as the existing projection; only the `np.abs` step is dropped (real part of E used).
- **Reversed:** the project implements reversal as a negative Voltage Multiplier ("Voltage Multiplier - DV-I - Reversed - Anisotropic Conductivity" = −0.1198 vs +0.1198), so the reversed signed field is exactly the normal one × −1. No separate EM sim needed.
- **Quantity shown:** activating-function sign, f = −dE∥/ds (= d²Ve/ds²). f > 0 = depolarizing (red), f < 0 = hyperpolarizing (blue). Independent of trajectory direction.
- **Colour scale:** signed log, matching the current dB scale: value = sign(f) × clip((20·log10(|f|·I/100 mA / 10⁴ V/m²) + 40) / 40, 0, 1), so ±1 = ±10⁴ V/m² and 0 = below 100 V/m² (−40 dB). Viewer in linear mode, range −1…+1, custom blue–grey–red palette. Because this isn't linear in current, the layer data are recomputed for each current (the existing pipeline just changes a Multiplier factor), which matters for animation later.
- **Checks planned:** |signed| should equal the existing |dE/ds| layer; imaginary part of E should be negligible; snapshots back + front at a few currents, normal vs reversed, no hotspot spheres.
- **Results so far (2026-11-26):**
  - **Data: 🟢 verified.** 263/263 trajectories. |signed| equals the existing `DEDSPROJ` |dE/ds| layer exactly (0 difference, trajectories 174,200 values, surface 81,514). E is real (imaginary part 0). At 300 mA, cutoff −40 dB, trajectories are 21.3% depolarizing / 28.4% hyperpolarizing in normal, swapped exactly in reversed (surface: 39.5% / 47.9%).
  - **Look:** the first snapshot that rendered (no shroud) shows fine-scale red/blue alternation along most nerves (sign flips every few mm), so the image is "striped" and busy. Coherent red or blue stretches show mainly on the large lumbar trunks. Possible fixes: longer smoothing for display only, a higher cutoff (e.g., −20 dB) so only strong values are coloured, or colour only the depolarizing side.
  - **Shroud:** at 0.9 it hides the signed layer completely in both views; the snapshots were taken without it.
  - **Display: 🔴 blocked.** Sim4Life doesn't redraw the signed layer after its data change, and newly created viewers didn't draw at all, even split into separate kernel calls with the Analysis tab active. The first normal/reversed and −40/−20 dB snapshots were pixel-identical (all showing the first data drawn), so no valid normal vs reversed image yet. Same family of problem as the DH-C display issue on 2026-11-25. Session: Sim4Life started 11:28, ~3.4 M handles, 32 GB.
  - Files: scripts `sgn_build.py`, `sgn_set.py`, `sgn_snap.py` and snapshots in Claude's scratchpad (`signed_shots/`), temporary.
  - **Display: 🟢 fixed (later 2026-11-26).** Cause: Sim4Life viewers only redraw when their Analysis-tree item is selected (Cole had already solved this; `current_slider._select_tree_item_fast`). The test now replaces the layer data and then selects the SURFACE, then TRAJECTORIES tree items, the same as `set_projection_scale`.
  - **Scaling and colours (per Cole):** same dB scaling as the existing projection (ref 10⁴ V/m², 20·log10, −40…0 dB), sign kept: value = sign(f)·(dB+40)/40 on −1…+1. Palette: black at 0 (below −40 dB), the existing SEMCAD warm ramp (purple→red→orange→yellow→white) for depolarizing, a mirrored cool ramp (dark blue→blue→cyan→white) for hyperpolarizing.
  - **Normal vs reversed: 🟢 rendered** at 300 and 500 mA, back + front (no shroud, no spheres). Pixel check confirms the flip (300 mA back: normal 1.10% warm / 1.22% cool, reversed 1.29% / 1.01%). Visible result: the large lumbar trunks near the iliac anodes are mostly cool (hyperpolarizing) in normal and turn red in reversed; the thoracic roots under the midline cathode show warm spots in normal that turn cyan in reversed. Images: `DV-I_signed_vs_reversed_300mA.png`, `_500mA.png` (scratchpad).
  - **Open:** shroud hides the layer (front and back nerves overlap in the signed snapshots); fine-scale sign alternation still makes it busy; not yet in the render/animation pipeline (data must be recomputed per current, since the log scale with sign isn't a simple multiplier).
  - **Outcome:** Cole decided the negative side isn't needed (the map should show where activation is most probable) and it's too busy. Superseded by Test 2.

**Test 2: depolarization-only projection, separate normal and reversed layers (2026-11-26)**
- **Request (Cole):** show only the depolarizing side in the existing colour scheme, grey for ≤ 0, a little smoothing so it doesn't look striped, scale still controlled the normal way, and two separate viewers (normal and reversed) to flip between in the GUI without back-end changes. Spheres show where activation actually occurs at threshold; the map shows where else it's probable.
- **Built:** standard projection layers, so all existing tools work unchanged (`set_projection_scale(name, mA/100, force=True)`, `prepare_render_scene(..., projection_name=name)`, tree-select redraw):
  - `DEDSPROJ::DV-I - Depol Normal::{SURFACE,TRAJECTORIES}::{BASE,SCALE,VIEWER}`
  - `DEDSPROJ::DV-I - Depol Reversed::...`
- **Data:** same trajectories, E-field multiplier (0.1198), 1 mm edges, 5 mm Savitzky-Golay of E∥, `Grid_filter_ents` surface within 5 mm as the existing projection. Then an extra Gaussian smoothing of dE∥/ds along each fibre (σ = 2.5 mm). Value = max(f, 0), f = −dE∥/ds (normal) or +dE∥/ds (reversed); f ≤ 0 is set to 10⁻¹² V/m² so it falls below the scale.
- **Display:** dB, −40…0, ref 10⁴ V/m² (`set_projection_display_settings` defaults), palette copied from the existing DV-I viewer with a grey anchor added at the bottom (grey = not depolarizing or below −40 dB; black→white as before). Line radius 0.5.
- **Checks:** depolarizing share of trajectory samples: normal 34.2%, reversed 65.8%. Max at 100 mA: normal 5,954 V/m², reversed 12,028 V/m². Snapshots respond to current (warm pixels, back, normal: 0.35% → 0.74% → 0.85% at 100/300/500 mA). The shroud works with these layers (the earlier test layers weren't set up through `prepare_render_scene`).
- **What it shows:** in normal the lumbar trunks near the iliac anodes are mostly grey, with depolarization near the cathode and at root exits. In reversed the lumbar trunks running toward the iliac crests light up red/yellow. This matches the iliac-anode picture from the titration analysis (Issue 6).
- **Caveats:**
  - σ = 2.5 mm smoothing keeps a median of only 46% of each fibre's sharpest peak (about −7 dB), so colours are dimmer than in the |dE/ds| map. Consider σ ≈ 1 mm.
  - The default Sim4Life scale bar shows in these snapshots (renders hide it).
  - The first 100 mA snapshot of each polarity was taken before the camera settled (warm-up issue).
  - No hotspot spheres for reversed yet (DV-I Reversed results not extracted). *Update 11-26: extracted; spheres built.*
- **Rendered 2026-11-26 (animation `depol`):** full back + front + sphere-free renders for DV-I (Depol Normal) and DV-I - Reversed (Depol Reversed), electrode transparency 0.45, colours follow role (cathode sky blue, anode crimson). 100 vs 500 mA QC: back 1.1–1.3, front 0.56–0.60. Outputs in `DV-I/Animations/depol/`: `DV-I_depol_POSTtocheckcamP_vs_ANTtocheckcamPANT_interactive.html` (normal only, 86 MB) and `DV-I_depol_polarity_interactive.html` (Polarity selector Normal/Reversed + sphere switch, 173 MB). No MP4. `master` renders untouched.
- **Images:** `DV-I_depol_300mA_shroud.png`, `DV-I_depol_back_currents.png` (Claude scratchpad). Script `depol_build.py`.
- The earlier `DEDSSIGN::DV-I::...` test layers are still in the project (hidden); they can be deleted.

---

## Issue 1 — DV-U Isotropic Test thresholds not current-normalized

- **Status:** 🟢 Resolved (2026-11-17)
- **Severity:** High
- **Where:**
  - EMLF Post-Processing → Field Scaling and Normalization - Cathode Cylinders Flux Evaluator Method → Field Normalization
  - NEURON Setup → NEURON Simulation Setup → Additional Setup / Cloning
  - Result: `Publication_Results_Final/DV-U - Isotropic Test/`
- **Description:** For all 1,248 fibers, the isotropic titration factor is about 0.109 × the anisotropic DV-U value (IQR 0.107–0.110). That matches DV-U's normalization factor (0.1115), so the isotropic NEURON sim was most likely driven by the raw 100 V field, not a Voltage Multiplier. Its thresholds in mA are about 9× too low.
- **To investigate:** Check the Source Settings of "NEURON - DV-U - Isotropic Test". Does it point to "Voltage Multiplier - DV-U", the raw Overall Field, or a multiplier with Factor = 1? Also check whether an isotropic "Voltage Multiplier - DV-U" exists at all. `field_normalization()` defaults to `aniso=True`, and the Recording Measured Currents table only saves multipliers with "Anisotropic" in the name.
- **Proposed fix:** Run `calculate_current('DV-U', aniso=False)`, refresh the flux evaluator, then run `field_normalization('DV-U', aniso=False)`. Re-link the NEURON source, re-run the sim, and re-extract.
- **Resolution notes:** Resolved by removing the analysis from scope. The DV-U Isotropic Test isn't used in the publication or any downstream analysis, so its scaling doesn't affect reported results. A search of the notebook found no code that references the isotropic test directly. Remaining cleanup is tracked in the Cleanup Plan (C1, C2). If an isotropic comparison is wanted later, follow the proposed fix above before using it.

---

## Issue 2 — Duplicate filter flags distinct fibers as duplicates

- **Status:** 🟢 Resolved (2026-11-17)
- **Severity:** High
- **Where:** Data Extraction and Analysis → Filtering; also the Duplicate Filtering subsection
- **Description:** The filter treats two rows as duplicates when the name (with the `_01`/`_02` suffix stripped) and the titration factor (rounded to 8 decimals) both match. Titration factors only come in steps of 1/2048, and many fibers share proximal trunks, so distinct fibers often have identical factors. On DV-I, 751 of 1,248 rows are flagged.
- **To investigate:** Were any published figures or tables made after applying this filter?
- **Proposed fix:** Identify duplicates by geometry (e.g., matching spline coordinates or entity IDs), not by name + threshold.
- **Resolution notes:** Resolved by removing the analysis from scope. The duplicate filter isn't applied to any published results; the Publication_Results_Final CSVs contain all 1,248 fibers per config, unfiltered. The unused filtering code will be cleaned up (Cleanup Plan C3, C4). If duplicate removal is needed later, identify duplicates by geometry, not by name + titration factor.

---

## Issue 3 — Batch anisotropy loop uses wrong simulation's E-field

- **Status:** 🟢 Resolved (2026-11-19)
- **Severity:** High
- **Where:** EMLF Setup → Map Anisotropic Conductivities (Optimized) → All Simulations
- **Description:** The loop assigns `simulation = document.AllSimulations[i]` but then calls `CreateMockAnisotropicConductivity(sim, config)`. Every config gets the tensor from whatever `sim` was last set to (likely DV-I). Configs in the `complete` list are affected (DV-PI, DM-R, DM-C, DO-I, DO-C) if they were made this way.
- **To investigate:** Were the published anisotropic conductivities made with this loop, or one at a time (One Simulation cell)?
- **Proposed fix:** Change `sim` to `simulation` in the loop. Regenerate any affected tensors and re-run the downstream EM and NEURON sims.
- **Function check (2026-11-19):** `CreateMockAnisotropicConductivity` itself is correct, and the One Simulation cell is correct. The bug is only in the All Simulations loop, which the saved run counters show was run at least once. Related risks: (a) the function must be given the *isotropic* sim; (b) **Apply Anisotropic Conductivities → One Simulation** can reuse a stale `wm_conductivity` without warning if no cache name matches (suggested guard: set it to `None` before the loop and raise an error if it's still `None`); (c) the tensor component order (xx, yy, zz, xy, yz, xz) hasn't been confirmed against Sim4Life docs.
- **Verification method:** load the original cache (external drive) with `DataCacheImporter` and compare it value by value with a newly created, verified tensor for the same config.
  - 0 differences, or a max difference of about 1e-6 S/m or less → original correct.
  - Max difference of about 0.01–0.5 S/m → original made from the wrong field; re-run the aniso + NEURON sims.
  - Also confirm in the GUI that the aniso sim's White Matter / Nerve settings point to that cache.

| Config | Original cache vs. verified new | Result | Date |
|---|---|---|---|
| DV-PI | Compared | 🟢 Confirmed correct | 2026-11-19 |
| DM-C | Compared | 🟢 Confirmed correct (reported by Cole) | 2026-11-19 |
| DM-R | Compared | 🟢 Confirmed correct (reported by Cole) | 2026-11-19 |
| DO-I | Compared | 🟢 Confirmed correct (reported by Cole) | 2026-11-19 |
| DO-C | Compared | 🟢 Confirmed correct (reported by Cole) | 2026-11-19 |

- **Code fix (2026-11-19, Cole):** the All Simulations loop now calls `CreateMockAnisotropicConductivity(simulation, i)`.
- **Resolution notes:** All five configs from the loop's `complete` list (DV-PI, DM-C, DM-R, DO-I, DO-C) were checked. Each original anisotropic tensor (cache on the external drive) matches a newly created, verified tensor. The published anisotropic EMLF and NEURON results were therefore built from the correct tensors, and no re-runs are needed. The loop has also been fixed in the code to prevent recurrence. Still open (tracked elsewhere): tensor component order not confirmed against Sim4Life docs (low risk); stale `wm_conductivity` guard in the Apply step not yet added.

---

## Issue 4 — Anisotropic conductivity tensor depends on electrode montage

- **Status:** 🔴 Unresolved
- **Severity:** High (methodological)
- **Where:** EMLF Setup → Anisotropic Optimization / Map Anisotropic Conductivities; Apply Anisotropic Conductivities
- **Description:** The fiber direction for white matter and nerve (σ∥ = 0.6, σ⊥ = 0.083 S/m) is taken from each montage's own isotropic E-field direction. Tissue properties therefore differ between configurations, and the method makes current flow more easily along the field direction, which reinforces itself.
- **Proposed fix:** Take fiber orientation from anatomy instead: the spinal cord centerline tangent, root/nerve spline tangents, or DTI-like data. Use one tensor shared by all configurations.
- **Update 2026-12-08 (Claude, read-only):** compared with the source code `personalized_ees_simulations/Code/simulations/EM_sim.py` (A. Rowald, Sim4Life 6.2). The tensor function `CreateMockAnisotropicConductivity` is identical to ours (σ∥ 0.6, σ⊥ 0.083, same `iu3` order), but in the original it is fed by a **separate "Subject_Anisotropy" sim**: Dirichlet 1 V on `Lower_Boundary` / 0 V on `Upper_Boundary` (caudal/rostral end caps), WM + rootlets 1 S/m, electrodes not driven. The field there runs along the cord and rootlets, so its direction stands in for the fibre direction ("mock" DTI). Only then is the stimulation sim (`CreateRealSimulation`, active contact 1 V / IPG 0 V) run with that tensor. Our notebook (cells 72/86/90) feeds the **stimulation montage's own isotropic field** (cell 28: anode V / cathode 0 V) into the same function. So the method is sound; our adaptation skipped the separate orientation sim. Not yet measured how far the two orientations differ along our 263 paths.
- **Where `Lower_Boundary` / `Upper_Boundary` come from (2026-12-08):** not created by any code in the final repo (they are entities in Rowald's model; only referenced, given a 0.3 mm grid with GM, and voxel priority just above WM). The repo's git history (commit `f7af8c0`, Vincent, 2023, `Code/diff_tens_fibers/EM_DWMT_Simulation.py`) has the same orientation sim for a dorsal white-matter tract: only the tract is conductive (1 S/m), Dirichlet +1 V on `DWMT_Top_Boundary` + `Up_Bound_Flat`, −1 V on `DWMT_Lower_Boundary` + `Low_Bound_Flat`, i.e. caps at the two ends of the tract. Consistent with end caps of the cord model; the final repo's boundary geometry itself is not in the code.
- **Measured 2026-12-08 (Claude, offline, all 9 configs; script and results now in `claude_tools/aniso_test/angle_measurement/` (copied from the session scratchpad 2026-12-08)):** angle between each config's isotropic E (= our tensor's long axis) and the fibre tangent at the 15 µm nodes of the 263 paths: median 30–48° for the DV/DO-I/DH configs, **58–61° on the dorsal/ventral roots for DM-C, DM-R, DO-C** (median σ along fibre 0.21–0.23 S/m there, i.e. *below* the isotropic nerve value 0.348). Effect of our anisotropy on the drive (aniso / iso, per-path peak f incl. cut ends, same normalization, field elsewhere unchanged to ≤0.15%): median 0.89–0.99 per family; single root paths 0.57–1.26; DH-C soleus 0.75. Effect on the config ranking (1/strongest drive relative to DV-I): within ±3.5% for most family × config; outliers DO-C dorsal −14%, DH-C soleus +14% / femoral −15%, DM-R ventral +10%, DM-C ventral −7%. DM-R soleus 3.91 (iso) vs 3.94 (aniso): **Issue 15 is not caused by the anisotropy**. Explanation: E∥ is continuous across a thin nerve's surface, so the nerve's own conductivity changes E∥ (what NEURON uses) only a little. Not measured: what an anatomically oriented tensor would give (planned single-config test, DV-I, Rowald-style).
- **DV-I anatomical-tensor test, status 2026-12-08 (Claude; details in the change log):** Rowald-style test (A1) dropped: the grid planes are outside the body, so they can't stand in for his `Lower/Upper_Boundary` caps (A1 sim to be deleted by Cole). Instead an **anatomical "spline-tangent" tensor**, montage-independent, no orientation sim (not a commitment: Andreas' method may still be tried). v1 covered only 274,821 cells; at Cole's request **v2 matches the old coverage exactly** (490,158 cells, 2,587 entities, read from the old sim's material map): path tangent (259k), cord centreline (23k), local PCA long axis of the entity (205k; error vs known path tangent median 3°, 95th 21°), nearest-path fallback (2.7k). Old vs new axis differ by median 37° (roots ~45°). Sim **`DV-I - Anisotropic Conductivity (tangent full)`** set up from `9.6/Anisotropic_Conductivities/Anisotropic_Conductivity_DV-I_tangent.cache` (overwritten with v2, verified identical); old `(tangent)` sim must not be solved. Code: `claude_tools/aniso_test/` (`build_tangent_tensor_full.py`, `DV-I_tangent_full_cells.py`, `compare_tangent.py`, `compare_directions.py`). **Next:** solve (Cole), then `compare_tangent.py --tangent-sim "DV-I - Anisotropic Conductivity (tangent full)"`. Decision rule: tangent/current peak drive within a few % per family and same config ranking -> current method kept as a stated limitation; larger shifts -> try Andreas' method. Side issue: slow input writing (input file only ~180 MB, the cost is Sim4Life mapping the 15 GB field).
- **Resolution notes:** —

---

## Issue 5 — Peak vs. RMS (√2) inconsistency in current normalization

- **Status:** 🟡 Fixed in the notebook (2026-12-08); CSVs/plots to be regenerated
- **Severity:** High (affects absolute thresholds; comparisons between configs unaffected)
- **Where:** EMLF Post-Processing → Field Normalization; Data Extraction and Analysis → Titration Sensor Extraction
- **Description:** The solved flux is divided by √2 and treated as RMS, then scaled to 0.1 A RMS. If Sim4Life LF outputs peak amplitudes, the scaled field actually carries 141.4 mA, but thresholds are reported as factor × 100 mA. Absolute thresholds would then be about 29% too low.
- **To investigate:** Confirm Sim4Life's EM LF amplitude convention (peak vs. RMS) and how the NEURON DataObject source applies the field with AmplitudeP1 = 1.
- **Proposed fix:** If the field is peak, normalize to 0.1 A peak (drop the √2), or report thresholds as factor × 141.4 mA.
- **Analysis 2026-12-08 (Claude, notebook read only, nothing changed):**
  - **Peak vs RMS doesn't matter for this question.** The EM LF solve is linear and quasi-static. The Current Extractor (flux of J) and the E field come from the same solution, so whatever convention Sim4Life uses applies to both equally. The Voltage Multiplier factor (nb#111/#128: `factor = 0.1 / (I_solved/√2)`) scales the field so that the terminal current at that field is **0.1·√2 = 141.4 mA**. The "÷√2 = RMS" step only relabels it; it doesn't change the physics. For a 1 ms monophasic pulse, an RMS label isn't meaningful anyway.
  - NEURON applies the field × waveform with `AmplitudeP1 = 1` (nb#219/#221), so at the pulse plateau the fibre sees exactly the scaled field. True threshold = **Titration_Factor × 141.4 mA**.
  - **What the notebook reports:** the publication extraction (nb#228, `Neuron_Data_Extraction`) uses `a_t = titration_factor * 0.1 * 1000` = factor × 100 mA. Same in nb#648, #673 and #738. So **all `Activation_Threshold (mA)` values are 29% low** (÷√2). Ratios between configs, rankings and spike sites are unaffected. nb#282 (Unnormalized plots) already multiplies by √2, but then labels the column "volts" (in that cell it's in units of the 100 V drive).
  - **Remaining unverified point:** whether the NEURON DataObject source applies the field as given (amplitude 1 = plateau), not scaled by √2 internally. Check the waveform/amplitude stored in a NEURON `_Output.h5`, or ZMT docs.
  - **Correction after discussion with Cole (same day):** the peak→RMS conversion itself was done correctly (100 V peak → I_solved peak → ÷√2 = RMS of a sine). The problem is that the stimulus is a 1 ms rectangular pulse at amplitude 1, so the relevant number is the peak (141.4 mA), not a sine RMS. Nothing was computed wrongly; the RMS label doesn't fit a pulse.
  - **nb#318 (Issue 8 path):** it had two √2 errors that cancel in the linear part (voltage "RMS→peak" ×√2 on a value that was already peak; EMLF impedance = peak V / RMS I). Net effect: the nonlinear skin model was looked up at a voltage √2 too high (so likely slightly too-high corrected currents; size not computed, since the fit table isn't on this machine).
  - **Fix options considered:** (a) keep the sims and multiply reported thresholds by √2 (nb#228 `total_unnormalized_current = 0.1*np.sqrt(2)`, or post-hoc ×1.414 on the CSVs). (b) Drop the √2 in the normalization (`factor = 0.1 / I_solved`), so the field = 100 mA and thresholds = factor × 100 mA. This needs the multipliers redone, but NOT the EMLF or NEURON solves: NEURON titration factors scale with 1/field, so the old factors ×1/√2 would give the same mA. Either way the mA numbers rise by 1.414. Comparisons with Thatcher RT ratios (Issue 15) are unchanged; any absolute mA comparison to experiment changes. Interaction with Issue 8: nb#318 then multiplies by √2 again for the peak voltage, and that has to be checked with the same logic.
- **Resolution notes (2026-12-08, Cole: "fix the issue"):** fixed at reporting, option (a): multipliers and all sims unchanged. Backup `SIM4LIFE_Guide_Notebook.backup_2026-12-08.ipynb`; edit script `claude_tools/issue5/fix_issue5_notebook.py` (10 edits tagged `# Issue 5 (2026-12-08)`):
  - nb#228, #648, #673 (titration extraction): `total_unnormalized_current = 0.1 * np.sqrt(2)`, so thresholds = factor × 141.4 mA (peak).
  - nb#245 (CSV loader): recomputes `Activation_Threshold (mA)` = Titration_Factor × 141.4 mA, so CSVs extracted before the fix are corrected on load.
  - nb#282 (unnormalized "volts"): √2 removed (100 V is already peak).
  - nb#318 (experimental impedance): voltage and EMLF current both peak; √2 removed from the threshold voltage.
  - nb#738 (hotspot extra code): × √2.
  - DV-I sample: `claude_tools/issue5/Issue5_DV-I_thresholds_old_vs_fixed.{csv,png}`. Medians old → fixed (mA): soleus sensory 8.2 → 11.6, soleus motor 19.7 → 27.9, femoral sensory 9.1 → 12.9, femoral motor 22.1 → 31.2, dorsal roots 20.9 → 29.6, ventral roots 59.2 → 83.7.
  - Still to do: rerun the plot cells (and nb#318 with the fit table on the Dropbox machine); the `Titration - *.csv` files in `Publication_Results_Final` were converted to peak mA the same day (see change log); the loader recomputes the same values anyway. Open: confirm the NEURON DataObject source doesn't apply its own √2.
- **Step 2 (2026-12-08, Cole: "all of our results [should] match what they would be if we had not made this mistake"; the methods section will describe it):** every stored result is now as if the field had been normalized to **100 mA peak** (factor = 0.1 / I_solved). The old field was √2 × that field, so the following changed. Originals are in `Publication_Results_Final/_backup_pre_issue5_2026-12-08/`; script `claude_tools/issue5/fix_issue5_results_asif.py` (rebuilds each file from its backup, changes only the named columns, checks each file against its backup):
  - `Titration - *.csv` (all 21, incl. Reversed, DO-C Quasi Static, DV-U Isotropic Test, test/): `Titration_Factor` × √2; `Activation_Threshold (mA)` = new factor × 100 (same mA as step 1).
  - `Current Normalization Data.csv`: `Normalization Factor` ÷ √2 (Peak Current and Impedance unchanged).
  - `_Region_Analysis/propagation_classes.csv`: threshold × √2. `end_drive.csv`: f0_cut, f0_bend, f_interior_max ÷ √2 (R_end unchanged). `region_metrics.csv` and `Sampling_Variants/region_metrics_variants.csv`: V/m² columns and mean_drive ÷ √2, dB columns − 3.01 dB. **`frac_active` and the drive heatmap PNGs are stale until `nerve_region_analysis.py` is rerun** (noted in `_Region_Analysis/README.md`).
  - `_Region_Analysis/Activating_Function/*_activating_function_15um.csv` (9 configs): the three per-mA columns ÷ √2. `Data/Activating_Function_README.md` notes it.
  - Notebook (step 2, `claude_tools/issue5/fix_issue5_notebook_step2.py`, tag `# Issue 5 step 2`): the project's Voltage Multipliers and NEURON results keep the old normalization (not changed: changing them would detach the existing NEURON results), so code reading Sim4Life applies `RMS_LEGACY_CORRECTION = np.sqrt(2)`: nb#228/#648/#673 factor × √2, threshold = factor × 100 mA; nb#245 loader threshold = factor × 100; nb#138 writes Normalization Factor = multiplier ÷ √2; nb#318 uses 100 mA peak with the new factors; nb#738 factor × √2. `Functions/nerve_region_analysis.py`: DH-C factor override ÷ √2.
  - **Not changed, decision pending:** `Functions/current_slider.py` (projection scale 1.0 = 100 mA of the old field) and the hotspot spheres in the project, whose names hold old MeanThreshold values. These two are consistent with each other, so the rendered animations/HTML pages are internally consistent, but every current label is the old unit: a frame labelled X mA shows the field and hotspots for X·√2 mA peak. Fix = relabel (offline) or re-render (slider reference 141.4 mA + hotspots regenerated from the new CSVs). **Cole (2026-12-08): decide after the anisotropic issue (Issue 4) is solved.**

---

## Issue 6 — Peripheral fibers all initiate at node[0] (possible end-of-fiber artifact)

- **Status:** 🔴 Unresolved
- **Severity:** High
- **Where:** NEURON Setup → Discretizing Soleus/Femoral Nerves; results in `*_spike_locations.csv` and `First_Spike_Loc`
- **Description:** 100% of soleus and femoral fibers in nearly every config start their spike at node[0] (of about 620 nodes). Thresholds are tightly grouped (e.g., 5.4–6.1 mA across 119 soleus sensory 20 µm fibers in DM-C). Reversing polarity raises thresholds about 7× and moves initiation off node 0. This is consistent with activation at the cut fiber end. Shared proximal trunks likely make n = 119 much smaller in practice (pseudo-replication).
- **To investigate:** Where is node[0] (spinal/plexus end or distal end)? Do the fiber paths continue through the roots into the cord?
- **Proposed fix:** Extend the fibers past the region of interest or into the cord, or end them where the field is negligible. Report independent fiber paths, not overlapping copies.
- **Update 2026-11-26:** Cole: node[0] is at the root entry zone to the cord. So initiation in the femoral/soleus fibers is at the proximal cut end (root entry zone), and this should be checked as a possible end-of-fiber artifact.
- **Analysis 2026-11-26 (all 9 configs, Publication_Results_Final):**
  - Femoral motor (cell 274 filter, 135 fibers/config), femoral sensory, soleus motor and soleus sensory: 100% initiate at node[0] in every config except DH-C (100% mid-fiber, median node about 31).
  - Femoral motor thresholds move with soleus motor (femoral/soleus median ratio 1.10–1.16 in DV-I, DO-I, DV-PI, DV-U, DV-PU, DO-C, DM-C; 1.47 DM-R; 0.62 DH-C). No femoral motor fiber is among the 50 lowest thresholds in any config. Femoral fibers are not singled out by iliac anodes.
  - Paired per-fiber threshold ratios (iliac / matched config) are the same for femoral and soleus: DV-I/DV-U ≈0.92, DV-PI/DV-PU ≈0.91, DO-I/DO-C ≈1.31.
  - **Iliac-anode signature, L1 iliohypogastric:** in DV-I, DO-I and DV-PI most ventral (and in DO-I all dorsal) iliohypogastric fibers initiate far from node[0] (nodes 136–310). In DV-U, DV-PU, DO-C and DM-C the same fibers initiate at node[0]. Their thresholds also drop more than other fibers. Ventral iliohypogastric median: DV-I 36.7 vs DV-U 42.9 mA (−14%), DV-PI 38.2 vs DV-PU 54.5 (−30%), DO-I 37.1 vs DO-C 55.1 (−33%, while other peripheral fibers rise 32%). In DO-I the lowest ventral iliohypogastric threshold (26.0 mA) is below the lowest femoral motor (29.1 mA). The L1 spinal trunk shows the same pattern, more weakly.
  - Caveat: fiber node counts aren't in the CSVs, so it isn't confirmed that nodes 136–310 are the fibers' distal ends (near the iliac crest). Check node coordinates in Sim4Life.
  - Script: `fem.py` (Claude scratchpad, temporary).
- **Cut-end check, options A + B (Claude, 2026-12-01; plan in `Functions/nerve_region_analysis_PLAN.md`):**
  - A (spike CSVs, all configs): spikes start either exactly at node[0] or well away (≤ 5 mm adds ~nothing). Soleus + femoral: 100% at node[0] whenever the back-midline electrode is a cathode; otherwise they move to an interior site ~45–55 mm from node[0] (DH-C, all Reversed) at much higher thresholds. Roots: 25–45% at node[0].
  - B (signed E∥ sampled on the 263 paths, DV-I + DM-R, read-only, 15 µm, Δx = 1.48 mm from the spike CSV): cut-end drive f_end = −E∥(0)/Δx vs best interior −dE∥/ds. The rule "R > 1 → fires at node[0]" matches NEURON's initiation site in **97% (DV-I) / 89% (DM-R)** of path × polarity cases. Soleus R median 5.0 (DV-I) / 6.2 (DM-R), min 1.7–2.2; femoral ~2.8; roots ~0.4–1.4. Soleus end drive DM-R is 12.2 dB (≈4.1×) below DV-I, matching DM-R's 4.3× soleus threshold ratio. Without the end, the best interior drive on soleus paths is −12 dB (DV-I) / −27 dB (DM-R).
  - **Option D (offline, 2026-12-01; EMLF potential read from the `_Output.h5` files with Sim4Life's Xhdf5 + h5zfp via ctypes, script `option_d_rez.py` in Claude's scratchpad):** drive per node = second difference of the normalized potential at Δx = 1.48 mm (15 µm). Validation: predicted lowest soleus threshold relative to DV-I (∝ 1/max drive, cut end) reproduces NEURON for all 8 configs within ~10% (DV-U 1.08 vs 1.10, DV-PU 1.32/1.33, DV-PI 1.20/1.19, DM-C 0.89/0.87, DM-R 3.94/4.39, DO-I 1.92/1.83, DO-C 1.51/1.42). node[0] is 2 mm (soleus/femoral) to 4 mm (roots) from the cord centreline. Continuing the fibre one internode beyond node[0]: **turning inward into the cord (≈ 90° bend) gives the same drive as the cut end** (soleus ratio 0.97–1.00; DM-R 0.78), so the predicted ranking is unchanged. **Continuing straight on (rostrally, the direction the lumbosacral roots already run) removes the REZ drive** (ratio ≈ 0–0.1; DM-R 0.12) and initiation moves into the root. ("Caudal" = folding back along the root, not physical.) Neither scenario brings DM-R near the measured 1.41× (inward 3.56, straight 4.25): **the DM-R mismatch is not a cut-end artifact** but the field itself (weak E∥ at the lumbosacral REZ with a rostral anode).
  - **Conclusion:** the soleus/femoral thresholds, and the DM-R outlier, are set by E∥ at the cut REZ end. Whether a real fibre continuing (bending) into the cord would be driven as strongly, and with the same config ranking, is not answerable from existing NEURON runs → next: option D (field at/inside the REZ, no NEURON), then option C subset if needed. Files: `end_drive_<cfg>.csv`, `end_profiles_<cfg>.json` (Claude scratchpad, temporary).
- **Resolution notes:** —

---

## Issue 7 — Modeled roots (T7–L2) don't match target muscles (L5–S2)

- **Status:** 🔴 Unresolved
- **Severity:** Medium
- **Where:** NEURON Setup → Discretizing Dorsal Root Nerves / Discretizing Ventral Root Nerves
- **Description:** Only T7–L2 dorsal and ventral roots are discretized. The soleus (L5–S2) and femoral (L2–L4) fibers depend on lumbosacral roots, which are the main expected activation site in transcutaneous spinal stimulation.
- **To investigate:** What is the rationale for the T7–L2 selection, and at what vertebral level are the electrodes placed?
- **Proposed fix:** Add L3–S2 dorsal and ventral roots, or document why they are excluded.
- **Resolution notes:** —

---

## Issue 8 — Experimental impedance correction may be unnecessary / adds √2

- **Status:** 🔴 Unresolved
- **Severity:** Medium
- **Where:** Data Extraction and Analysis → Plotting Boxplots/Violin Plots (Applied Experimental Currents) → Adjusting DFs based on Experimental Impedances
- **Description:** Thresholds are converted to voltage (with an extra × √2), passed through a fitted nonlinear skin impedance model (Vargas Luna), scaled to DV-I, and converted back to current. For a current-controlled stimulator this is unnecessary, because the current threshold is already the prediction. Combined with Issue 5, the √2 factors work out to about ×2 overall, on top of the impedance nonlinearity.
- **To investigate:** Is the stimulator current- or voltage-controlled, and what is the waveform? Which threshold column is used in the publication?
- **Proposed fix:** If current-controlled, drop this correction. If voltage-controlled, fix the √2 handling and justify anchoring only to DV-I.
- **Resolution notes:** —

---

## Issue 9 — `clone_sim()` cannot run

- **Status:** 🟡 In progress
- **Severity:** Medium
- **Where:** NEURON Setup → NEURON Simulation Setup → Cloning
- **Description:** (a) `continue` is used outside a loop, which is a SyntaxError. (b) `new_sim` is reassigned to the cloned object before `f"Voltage Multiplier - {new_sim}"` is built, so the lookup would use the object, not the name. NEURON sims were probably set up by hand, where it is easy to link the wrong source (see Issue 1).
- **Proposed fix:** Replace `continue` with `return`. Keep the config name in a separate variable (e.g., `config_name`) for the multiplier lookup.
- **Resolution notes (2026-11-19):** Cole rewrote `clone_sim(sim_name, ...)`: it uses `return` instead of `continue` and keeps the config name separate, so both bugs are fixed. **Remaining bug:** the new **Cloning → All Simulations** cell calls `clone_sim(i)` only when `NEURON - <config>` already exists (`if x==None: print('NF') else: clone_sim(i)`), and `clone_sim` then returns immediately. It never clones the missing sims. The condition should be flipped: clone when `x == None`.

---

## Issue 10 — Coarse 10 mm grid in leg region

- **Status:** 🔴 Unresolved
- **Severity:** Low
- **Where:** `Sim_Template_Setup.py` (ManualGridSettings "Manual", 10 mm); Initial Simulation Template
- **Description:** The sciatic and femoral fiber paths outside the "Critical Nerves" region (0.75 mm) sit in a 5–10 mm grid. This may affect fiber thresholds in those regions.
- **Proposed fix:** Run a grid convergence check on a few peripheral fibers.
- **Resolution notes:** —

---

## Issue 11 — `aniso =- False` typo

- **Status:** 🟢 Resolved (2026-11-19)
- **Severity:** Low
- **Where:** EMLF Post-Processing → Current Calculation Function → One Simulation
- **Description:** `calculate_current(sim_name, aniso =- False)` evaluates to `aniso = 0`. It works by accident.
- **Proposed fix:** Change to `aniso=False`.
- **Resolution notes:** The cell is now `calculate_current(sim_name, aniso = 1)` (set to DH-C). It works; `aniso=True` would read more clearly.

---

## Issue 12 — Femoral motor filter misses lowercase `dorsal`

- **Status:** 🔴 Unresolved
- **Severity:** Low
- **Where:** NEURON Setup → Discretizing Femoral Nerves
- **Description:** The motor list excludes `"Dorsal"` (case-sensitive), so any entity containing lowercase `_dorsal_` would get through. The sensory list has the same problem with `"Ventral"`. The markdown note already says "contains both dorsal and ventral, please address."
- **Proposed fix:** Use case-insensitive matching (`name.lower()`).
- **Resolution notes:** —

---

## Issue 13 — DO-C cord current inconsistent with thresholds

- **Status:** 🔴 Unresolved
- **Severity:** Low
- **Where:** Validation → Quantifying Charge inside the Cord; file `current_in_the_cord.csv`
- **Description:** DO-C's average J in the cord is about 8× lower than the other configs, while its dorsal-root thresholds are only about 1.5× higher. The file dates from January and may come from an older model.
- **Proposed fix:** Regenerate cord current statistics from the current (final) simulations.
- **Resolution notes:** —

---

## Issue 14 — Low simulated impedances (no stratum corneum)

- **Status:** 🔴 Unresolved
- **Severity:** Low (methods disclosure)
- **Where:** `Sim_Template_Setup.py` (Skin σ = 0.148 S/m); `Current Normalization Data.csv`
- **Description:** Simulated electrode impedances are 53–108 Ω, far below real transcutaneous values. This has little effect on the field when results are current-normalized, but it should be stated.
- **Proposed fix:** Note it as a limitation in the methods.
- **Resolution notes:** —

---

## Issue 15 — DM-C / DM-R soleus thresholds don't match Thatcher et al.

- **Status:** 🟡 Investigating (offline inspection 2026-12-01, Claude + sub-agent; files `scratchpad\dmrc\`)
- **Severity:** High (model vs experiment)
- **Experiment:** Thatcher et al., JNER 22:2 (2025). Cathode 5 cm round over T11/T12 (palpation); DM anode 5 cm round "5 cm caudal/rostral" (centre-to-centre vs gap not stated); constant current (DS7AH), 1 ms monophasic; participants supine; soleus PRM reflex threshold. Measured RT / DV-I: DV-U 0.99, DV-PU 1.48, DV-PI 1.46, DM-C 1.53, DM-R 1.41. Model (NEURON soleus Ia): DM-C 0.87, DM-R 4.34.
- **Model geometry:** gel pads 50 mm; cathode centre z 1123 mm (T12 body; pad spans T12 to the T11/T12 disc, consistent with palpation within ~1 level). DM-C anode centre 1023.5 (L3), DM-R anode 1223.6 (T8/T9): **10 cm centre-to-centre, ~5 cm edge gap** (the larger-gap reading of the paper). Conus tip z 1078 (L1). Soleus/femoral REZ (node[0]) z 1082–1093 (L1), 30–41 mm caudal of the cathode centre: **between the pads for DM-C, outside the pair for DM-R**. Vertebral spacing ~33 mm/level (short). Tissue to the canal under the cathode ~45 mm (lean).
- **Mechanism:** axial field along the canal at REZ level (100 mA): DV-I 19.5, DM-C 22.0, DM-R 4.4 V/m (canal current 4.3 / 5.0 / 0.76 mA). Threshold ∝ 1/E reproduces NEURON for all 8 configs. DM-R's current flows rostrally between its pads; little reaches the REZ.
- **Ruled out / weak:** current normalization (plane-current check uniform +13–14% for all configs); pad spacing (model already uses the larger gap; 15 cm would only move DM-C to ~1.1, DM-R to ~3.8); REZ / height shifts of ±3 cm (DM-C up to ~1.4 if the REZ were 4–5 cm more caudal; **DM-R stays 4.2–5.8**). Cut fibre end ruled out in Issue 6 (option D).
- **Leading explanation:** the model's soleus activation is a single REZ site at L1, caudal of the cathode, which makes it very sensitive to which side the anode is on; the measured data are not. Candidates: activation sites near/under the cathode or in the cord (fibres continuing into the dorsal columns, Issue 7 / option C), supine posture (cord shifts dorsally 1–3 mm, tissue compression under the pads), no stratum corneum (Issue 14), montage-dependent anisotropy (Issue 4).
- **Needs new simulations:** pad spacing / cathode level variants, supine or compressed-tissue model, taller ViP model, fibres continued into the cord.
- **Resolution notes:** —

---

## Issue 16 — DH-C NEURON Action Potential Sensor covers only part of each fibre

- **Status:** 🔴 Unresolved (found 2026-12-01 by Claude while testing `nerve_region_analysis.py`)
- **Description:** in `6b57bb4e_Output.h5` (NEURON - DH-C) the Action Potential Sensor lists nodes 0..~220 per fibre (median 211), while `fiber_max_nodes.csv` gives up to ~550 nodes (median 406): only the first ~30 cm from the cord are recorded (38% of a soleus fibre). The titration first-spike node agrees with the sensor for 99.9% of fibres. Other configs' spike nodes reach ~435, so this looks DH-C-specific.
- **Open:** is only the recording partial (sensor settings), or were the DH-C fibres themselves set up shorter (then DH-C has a second artificial cut end in the pelvis/thigh)? Check NEURON - DH-C's fibre/sensor settings in the GUI, or compare with a normal-config NEURON output (archived on D:, needs Cole's OK).
- **Update (same day, DV-I output read read-only from the D: archive with Cole's OK, `c3eb7f5a`):** NOT DH-C-specific. DV-I's sensor lists a median of 181 nodes (soleus 178 of ≥556 needed for 823 mm at 1.48 mm; roots ~185 of ~285); distal end recorded for only 6% of fibres. The titration first-spike node is not limited this way (spike nodes up to ~435 in other configs). So: spike start sites and arrival at node[0] (cord end) are reliable; whether a spike reaches the distal end beyond ~26 cm is not recorded. Likely a sensor-range setting in the NEURON setup — worth checking in the GUI before any rerun (e.g. option C), so new runs record whole fibres.
- **Explained (later 2026-12-01, after Cole asked to look deeper):** the fibres are full length (titration start nodes reach ~435; Cole's earlier extraction was right). The NEURON runs simulate 0–6.01 ms (stimulus 1.01–2.00 ms, from the stored Stimulus time axis; same for DV-I and DH-C), and the Action Potential Sensor lists only sections that spiked within that window. Latest spike in every fibre = 6.010 ms; at ~88 m/s a spike gets ~26 cm from its start. Thresholds and start sites are unaffected. For future runs where full propagation matters (e.g. option C), lengthen the simulation time (~15 ms covers a 1 m fibre).
- **Handled in code:** `classify_propagation` now reads direction from the spike FRONT (which way it moves within the window) and flags one-sided block (a front that stops > 0.3 ms before the end of the run), instead of "reached the far end".
- **Resolution notes:** —

---

## Open questions for Cole

1. Where is node[0] on the soleus/femoral fibers, and do the paths continue into the cord? (Issue 6) — *Answered 2026-11-26: node[0] is at the root entry zone to the cord.*
2. Were the anisotropic tensors made with the batch loop or one at a time? (Issue 3)
3. Is the stimulator current- or voltage-controlled, and what is the waveform? (Issues 5, 8)
4. Which threshold column is used in the paper? (Issue 8) — *Duplicate filtering: answered, not used (Issue 2).*
5. How does "DO-C Quasi Static" differ from DO-C? Its thresholds are about 10% higher across the board.

---

## Cleanup Plan

Housekeeping tasks that come out of resolved issues. These don't affect results; they keep the notebook and results folder clear of unused material.

| # | Task | From issue | Status |
|---|------|-----------|--------|
| C1 | Move `Publication_Results_Final/DV-U - Isotropic Test/` out of the publication folder (e.g., into `Simulation_Results/Archive/`) so it can't be picked up by mistake | 1 | 🔴 Open |
| C2 | Remove/archive the "NEURON - DV-U - Isotropic Test" simulation (and any isotropic DV-U EM sim used only for it) from the Sim4Life project | 1 | 🔴 Open |
| C3 | Delete or archive the **Data Extraction and Analysis → Filtering** section (4 code cells: name normalization, `redundant_rows_df`, multi-folder `master_redundant_df` loop, display cell). Note: the multi-folder loop also references a missing `Is_Femoral` column and would error if run | 2 | 🔴 Open |
| C4 | Delete or archive the **Single Config Data Analysis → Duplicate Filtering** subsection (2 code cells pointing at old `Thatcher` / `Thatcher_UPDATED` DV-PI CSVs) | 2 | 🔴 Open |

**Notes on scope:**
- The notebook search found no direct references to the isotropic test. The `aniso` flag in `calculate_current()`, `field_normalization()` and `clone_sim()` should **stay**: it's generic and may be needed for "DO-C Quasi Static" (see open question 5).
- The `calculate_current(sim_name, aniso =- False)` call under **Current Calculation Function → One Simulation** is for DO-C Quasi Static, not the isotropic test. It's tracked separately as Issue 11.
- Suggested approach for C3/C4: before deleting, copy the cells into a separate `archive_unused_code.ipynb` so nothing is lost.

---

## Change log

| Date | Issue # | Change | By |
|------|---------|--------|----|
| 2026-11-17 | All | Log created; issues 1–14 recorded as unresolved | Claude |
| 2026-11-17 | 1, 2 | Marked resolved (out of scope: isotropic test and duplicate filtering not used). Added Cleanup Plan C1–C4 | Claude |
| 2026-11-19 | — | Added Simulation Run Tracker (incl. DH-C remaining steps D1–D10) and Animation Tracker (stages A0–A7, status from results folders) | Claude |
| 2026-11-19 | — | Trackers updated: DM-C - Reversed added (sims complete, animation to do); DO-C Quasi Static marked experiment/not tracked; done = MP4 + HTML (stage A8 added); DH-C D4 handled manually; DV-I back-view patch from 200 mA in progress (caller added to notebook; backup `SIM4LIFE_Guide_Notebook.backup_2026-11-19.ipynb`) | Claude |
| 2026-11-19 | 3 | Function confirmed OK (bug limited to the All Simulations loop); verification table added; DV-PI original tensor confirmed correct | Claude |
| 2026-11-19 | 3, 9, 11, D4 | DO-C tensor confirmed (Cole). Recorded Cole's code fixes (aniso loop, clone_sim, aniso flag, DH-C surfaces); flagged inverted clone loop. Re-added DV-I pre-check lines lost in notebook overwrite; added batch animation cell (backup `SIM4LIFE_Guide_Notebook.backup_2026-11-19b.ipynb`) | Claude |
| 2026-11-19 | Anim | DV-I back-view patch QC: frames/MP4/HTML were produced, but the projection is frozen in the patched frames (100→500 mA change 0.09 vs ~1.8–2.0 normally) → marked failed, redo needed. Added QC checks (before/after render) to the batch cell and a cache-rebuild + brightness check to the DV-I pre-check | Claude |
| 2026-11-19 | 3 | DM-C anisotropic tensor confirmed correct (Cole); 3/5 verified | Claude |
| 2026-11-19 | 3 | DM-R anisotropic tensor confirmed correct (Cole); 4/5 verified | Claude |
| 2026-11-19 | 3 | DO-I confirmed; all 5 tensors verified → Issue 3 resolved, no re-runs needed | Claude |
| 2026-11-19 | Anim | DV-I re-patch verified (projection responds to current, seam clean); MP4 + HTML rebuilt → DV-I animation complete | Claude |
| 2026-11-19 | Anim | Output files now start with the config name (`<config>_master_...`); existing DV-U, DV-I and DO-C files renamed. DV-U MP4 + HTML rebuilt from existing frames | Claude |
| 2026-11-19 | Anim | DV-PU render QC failed (projection black at all currents) → MP4/HTML not built, re-render needed. render_animation now rebuilds the projection cache and refuses to render if 100 vs 500 mA snapshots don't differ | Claude |
| 2026-11-19 | Anim | Batch moved to `Functions/batch_render.py` (`run_batch`); DV-PU removed (rendered by hand), DV-U added as re-render; background check + pre-render check + stale-output rebuild included | Claude |
| 2026-11-19 | Anim | DV-U background colour mismatch found (back 58–60, front 81→100 vs 78/78 in DV-I and DO-C) → DV-U marked for re-render (both views), MP4 + HTML to redo after | Claude |
| 2026-11-22 | Anim | Animation tracker re-checked from files + batch log: DV-U (MP4/HTML rebuilt 11-19), DV-I and DO-C done. DV-PU renders invalid (projection missing in frames). DV-PI/DM-C/DM-R blocked by missing projection TreeItem; DO-I QC fail; DM-C - Reversed EM sim name not found | Claude |
| 2026-11-26 | Run, Anim | DH-C NEURON marked complete (titration 11-24). Animation status table added: 8 configs done (11-24/25), DH-C re-render needed, DM-C - Reversed to do. Backup `Simulation_Issues_Log.backup_2026-11-26.md` | Claude |
| 2026-11-26 | 6 | node[0] = root entry zone (Cole). Added the femoral/soleus initiation-site analysis and the L1 iliohypogastric iliac-anode finding | Claude |
| 2026-11-26 | Task | Added "Planned Task: Master HTML" (brainstorming only; nothing built) | Claude |
| 2026-11-26 | Task | Test 2: depolarization-only DV-I projections built as `DEDSPROJ::DV-I - Depol Normal/Reversed` (grey ≤ 0, σ 2.5 mm smoothing, existing dB scale); snapshots taken | Claude |
| 2026-11-26 | Task | Ideas tracker added; Test 1 (signed dE/ds, DV-I vs Reversed) started in Sim4Life as separate `DEDSSIGN::DV-I` layers | Claude |
| 2026-11-26 | Run | Added the reversed-polarity tracker, built from the iSolve logs: DM-C Rev done; DV-I/DV-U/DM-R/DO-I/DH-C Rev solved but not extracted; DO-C Rev failed (group 16), needs a rerun; DV-PU/DV-PI Rev have no run. Cole confirmed both are needed; a live-project query then showed both already set up (sims + negated multipliers), just not run | Claude |
| 2026-11-22 | Anim | Functions changed so reversed-polarity configs use the original config's anisotropic EM sim for the projection (`default_projection_name()` in current_slider.py; used by run_visualization, animation_capture, view_tester). Backups: `*.py.bak_before_reversed` | Claude |
| 2026-11-26 | Display | DV-I electrode colours swapped in the live scene (not saved to the project): iliac anodes + gels now crimson (0.753, 0, 0.125); midline cathode + gel now sky blue (0, 0.753, 1). Previously the reverse | Claude |
| 2026-11-26 | Display | DV-I electrode colour swap tried, judged OK by Cole, then reverted to the originals (anodes + gels sky blue, cathode + gel crimson) | Claude |
| 2026-11-26 | Display | Electrode/gel transparency 0.6 → 0.45 (15% more see-through): set live on the DV-I electrodes + gels (not saved) and as ELECTRODE_TRANSPARENCY in the run_visualization cell (backup `SIM4LIFE_Guide_Notebook.backup_2026-11-26.ipynb`). Corrected the docs: Sim4Life Transparency is an opacity (1 = opaque), not 0 = opaque as the docstrings said (comment-only module edits, backups `*.bak_before_transparency_doc`) | Claude |
| 2026-11-26 | Run | DV-I - Reversed extracted: titration CSV (1248 fibres, 3.9–597 mA) + spike locations in `Publication_Results_Final/DV-I - Reversed/`, 41 hotspot spheres (15 µm). Done with a safe copy of the extraction: `tit_extract()` builds its algorithm name from the text after the first " - ", so for reversed sims it would look for and REMOVE the original config's titration algorithms - fix before extracting the other reversed configs | Claude |
| 2026-11-26 | Anim | DV-I depolarization-only test rendered as animation `depol` (Normal + Reversed, back/front, sphere-free sweeps) and the first Polarity page built (`make_polarity_html`, new in animation_stitch.py). Electrode colours follow role. Note: `check_stages` does not prepare the scene - run `prepare_render_scene(cfg, projection_name=...)` first or its sheet shows leftover layers | Claude |
| 2026-11-26 | Anim | Interactive pages now build OUTSIDE the kernel by default (GUI stays usable): `run_visualization(html="offline")` default, `launch_offline_html()`, `tools/build_html_offline.py --anim/--polarity`; `run_batch` uses it too. Offline polarity build verified byte-identical to the in-kernel one. Backups `*.bak_before_offline_*` | Claude |
| 2026-11-26 | Run | `tit_extract` fixed (Functions/titration_extractor.py + the inline copies in the notebook's Neuron_Data_Extraction cell and the Dorsal/Ventral-root cells): config name now keeps everything after "NEURON - " (reversed sims no longer hit the original config's algorithms), the evaluator is named, and only algorithms with exactly those names are replaced (the old code also deleted whatever algorithm sat after the sensor). Mock-tested old vs new; not yet run on the live project. Backups `titration_extractor.py.bak_before_reversed_name_fix`, `SIM4LIFE_Guide_Notebook.backup_2026-11-26b.ipynb` | Claude |
| 2026-11-26 | Run | Titration CSVs extracted for DV-U, DM-R, DO-I, DH-C - Reversed with the notebook's `Neuron_Data_Extraction` (fixed `tit_extract`), into `Publication_Results_Final/<config> - Reversed/`. 1248 rows each, no NaN; no threshold identical to the normal-polarity CSV (median N→R: DV-U 16.7→111.7, DM-R 63.3→248.4, DO-I 29.1→110.2, DH-C 214.1→33.2 mA). R3 (spike sites) waits for the spike-site groups, which are created by hand in the GUI | Claude |
| 2026-11-26 | Run | Spike-site points can now be made from code: the GUI tick only sets the Titration Evaluator's "Visualize spikes" property, and Refresh = `evaluator.raw.Update(0)` (output 0 only; whole-pipeline/viewer updates don't create them). Found by snapshotting the evaluator before/after Cole's clicks. New `create_spike_sites(sim_name, evaluator=None)` in titration_extractor.py. Groups now exist for DV-U (GUI), DM-R, DO-I, DH-C - Reversed (code), 1248 points each; each evaluator's data matched its CSV first. Not yet renamed / no spike tables. Also found: evaluator names set from code don't show (the wrapper's Name is the display description; the internal name is e.g. "Titration Evaluator6679") | Claude |
| 2026-11-26 | Run | R3 done for DV-U, DM-R, DO-I, DH-C - Reversed: notebook `node_rename` + `save_spike_tables` on the new spike-site groups (cwd restored after). Each: 1248 points renamed, all match the CSV's First_Spike_Loc, spike table 1248 rows. The points group survives `tit_extract` replacing its sensor (tested on DM-R first). Hotspot spheres not built yet | Claude |
| 2026-11-26 | Run | Hotspot spheres (15 µm, lime_purple) built with `build_config_hotspots` for DV-U (33), DM-R (18), DO-I (45), DH-C (14) - Reversed; all 416 15 µm nodes matched in each. Lowest sphere means (mA), reversed vs normal: DV-U 8.3 vs 12.7, DM-R 15.9 vs 18.8, DO-I 8.9 vs 22.0, DH-C 30.3 vs 13.2 (1 DH-C Rev sphere > 500 mA). Project saved 2026-11-26 17:18 | Claude |
| 2026-11-26 | Anim | Depol `depol` renders (Normal + Reversed, back/front + sphere-free sweeps, electrode colours by role) done and QC'd for DM-R, DM-C, DV-U; compact Polarity pages (2 mA steps, < 30 MB) built offline and sent. Project saved 21:30 | Claude |
| 2026-11-26 | Anim | **DO-I depol render FAILED: display froze** (Sim4Life at 8.3 M handles / 103 GB working set since 13:42). DO-I Normal stopped at the 100 vs 500 mA check (0.057). DO-I - Reversed `depol` back/front DID render but are **frozen and unusable** (300 vs 500 mA frame change 0.001/0.009; the 0.265/0.178 QC pass came from the spheres appearing, not the projection) - re-render with overwrite. QC weakness: with spheres on, the 100-vs-500 check can pass on a frozen projection; a sphere-free or 300-vs-500 check would catch it. DH-C not started. Fix per CLAUDE.md §9: restart Sim4Life without saving, reload startup + depol pipeline, rebuild caches | Claude |
| 2026-11-27 | Run | Restart at Cole's request: project saved 00:3x (182 s), Sim4Life closed normally (exit 00:53), reopened 00:57 (16 GB, project loads). **NEURON - DV-PU - Reversed (local run, started 11-26 16:42) was killed by the close**: iSolve/AresApplication are child processes of Sim4Life.exe and exited with it (~444 of 1248 groups done) - needs a rerun (remote server suggested: DV-PI Rev took 3.6 h there). Lesson: remote runs survive a Sim4Life restart, local ones do not. NEURON - DV-PI - Reversed (remote) finished 11-26 ~20:44, results downloaded 21:11, not extracted yet. NEURON - DO-C - Reversed: input regenerated 17:41 but no run since the 11-25 failure | Claude |
| 2026-12-01 | — | Added the **To-do** list at the top (T1–T15), the depol polarity render table (Animation Tracker), and updated the reversed tracker (DV-PI Rev done remotely, DV-PU Rev killed, DO-C Rev not re-run). Frozen DO-I Reversed depol frames moved to `depol_FROZEN_2026-11-26`. Kernel scripts copied from Claude's scratchpad to `claude_tools\depol\` (path in `depol_pipeline.py` repointed). CLAUDE.md updated for the two-account hand-off (backups `*.backup_2026-12-01.md`). State check: Sim4Life restarted by Cole 12-01 13:37, no kernel yet, nothing rendered or run since 11-27 | Claude |
| 2026-12-01 | Run | **DV-PI - Reversed extracted (T6)** with Cole's existing code, step by step: `Neuron_Data_Extraction` (cell 228) → `Titration - DV-PI - Reversed 2026_12_01.csv` (1248 rows, no NaN, 4.0–687.5 mA, median 105.5 vs 18.2 normal; 0 thresholds identical to normal; node[0] initiation 63 vs 1069 normal) → `titration_extractor.create_spike_sites` (1248 points) → `node_rename` (1248 renamed, all match First_Spike_Loc) → `save_spike_tables` (1248 rows) → `build_config_hotspots(…, 15)`: 416/416 matched, 44 spheres (lowest means 9.2/9.4/10.0 mA vs 14.8/16.6/22.5 for normal DV-PI's 22). `electrode_combinations` left unchanged. Project NOT saved | Claude |
| 2026-12-01 | — | DV-PU - Reversed checked: no results (`HasResults` False; `6df4a3d1_Output.h5` is a 0.45 GB stub from the killed run) → still T7. CLAUDE.md §3 "Memory watch" made a standing rule (Cole): check Sim4Life memory/handles + free RAM at session start, before heavy jobs and hourly; warn ≥ ~50 GB / 6 M handles / < 25 GB free, stop new work ≥ ~70 GB / 7.5 M / < 10 GB free. Now: 24.9 GB, 3.5 M handles, 76 GB free | Claude |
| 2026-12-01 | — | CLAUDE.md §3 "Disk watch" standing rule (Cole): before any sim launch, C: free ≥ 40 GB × sims + ~60 GB margin; warn below ~150 GB; never delete/move results without OK. Now: C: 171 GB free of 1906, `.smash_Results` 401 GB (enough for the DV-PU + DO-C Reversed reruns, little more); D: 6.6 TB free | Claude |
| 2026-12-01 | Run | **Archived (copied) the 6 extracted Reversed NEURON results to D:** `D:\Simulation Project Files\Electrode_Montage_Variations_Thatcher_v10_reloaded_Jeduk.smash_Results` (Cole's archive folder): DV-I `a3e26c1c`, DV-U `2cafb341`, DM-R `a1b9c266`, DO-I `8f9a0210` (+ `_Output_failed.h5` from 11-23), DH-C `e97ccf03`, DV-PI `ce8c7501`; `_Input.h5`, `_Input.log`, `_Output.h5` each. 19 files, 226.16 GB, robocopy no-overwrite (no name collisions beforehand), 19.5 min. Verified: 19/19 sizes and SHA-256 hashes match (table `verify_reversed.csv` in Claude's scratchpad). Originals still on C: pending Cole's OK to remove | Claude |
| 2026-12-01 | 6, 15, 16 | New module `Functions/nerve_region_analysis.py` (region drive per node from the EMLF potential, regions A–G, end-drive ratio, UBJSON reader for NEURON sensors, propagation classes incl. REZ category, figures); offline, tested on DV-I (regions) and DH-C (classes; spike timing 99.9% consistent with titration). Issue 15 (DM-C/DM-R vs Thatcher) inspected offline; Issue 16 found (DH-C AP sensor ~30 cm). Only NEURON - DH-C is still on C:; other configs' classification needs their outputs from D: | Claude |
| 2026-12-01 | 16, Task | With Cole's OK, read NEURON - DV-I (`c3eb7f5a`, D: archive) read-only: spike timing 99.8% consistent; Issue 16 is general (sensor records ~181 nodes). DV-I classes (`_Region_Analysis/propagation_classes_DV-I.csv`): soleus + femoral 100% REZ-initiated (sensory = presumed orthodromic into cord, motor = presumed antidromic into cord); dorsal roots 58% REZ / 41% bidirectional; ventral roots 46% REZ / 49% bidirectional. End-drive ratio median 4.2 for REZ starts vs 0.2 otherwise | Claude |
| 2026-12-01 | 16, Task | Issue 16 explained (6.01 ms run window, not shorter fibres). `nerve_region_analysis.py` updated (backup `.bak_before_front_direction`): spike-front direction + block flag; end-drive ratio per fibre diameter (node spacing 1.087 / 1.48 / 1.759 mm for 10/15/20 µm, from the spike CSVs); D: archive lookup (read-only, Cole approved all reads for this analysis); figures in fixed region/direction colours, heatmap on the renders' −40…0 dB scale. Full run (150 s): region metrics 8 configs × 2 polarities × 3 diameters; classes for 15 configs. Missing: DH-C field part (no normalization factor in the CSV), NEURON - DV-U normal (output not on C: or D:), DV-PU/DO-C Reversed (not run). Outputs in `_Region_Analysis/` | Claude |
| 2026-12-01 | Task | Follow-ups: DH-C factor read read-only from the project (Voltage Multiplier - DH-C - Anisotropic Conductivity = 0.102712; add to `Current Normalization Data.csv` when convenient) and put in `FACTOR_OVERRIDES`; DH-C potential is uncompressed (`comp0`, real/imag axis) and now handled. NEURON - DV-U found: `b1087826` on D: has no Input.log, identified by 1248/1248 identical titration factors (`26f3a611` = DV-U Isotropic Test). Bug fixed: the result lookup had used "NEURON - DO-C Quasi Static" (`a9ecc821`) for DO-C; now exact name match, DO-C = `f0bf288c`. Full rerun (678 s): all 9 configs × 2 polarities × 3 diameters (field), 16 configs classified. Field-based prediction of lowest soleus threshold vs NEURON (relative to DV-I): Normal within ~10% incl. DH-C 16.9 vs 16.0; Reversed rougher (interior starts). Heatmap now in V/m² at 100 mA (log scale 100–10,000 = −40…0 dB): `_Region_Analysis/region_heatmap_D15.png`. Added To-do T16 (later: fixed-intensity, longer NEURON runs) | Claude |
| 2026-12-03 | Repo | Copied `_Region_Analysis` figures + tables (README, region_boundaries/heatmap/start_regions/propagation_classes PNGs, region_metrics/end_drive/propagation_classes CSVs) to the repo `Figures/Region_Analysis/` with `to_repo.cmd`, committed only that folder (`18cd67a`) and pushed (Cole's request). Left out: `DV-I/` (3.1 GB copy of DV-I's animation renders found inside `_Region_Analysis`, probably misplaced; pages already in the repo), `Activating_Function/` (same data already in `Data/<config>/`, commit `92aeca2`), `path_geometry.csv` (raw Jeduk nerve geometry: IT'IS licence; Cole 2026-12-03: keep it out of the repo), `propagation_classes_DV-I.csv` (superseded) | Claude |
| 2026-12-03 | Cleanup | `_Region_Analysis/DV-I/` sent to the Recycle Bin (Cole's OK): exact duplicate of `DV-I/Animations/` (15,483 files, all names + sizes identical, sampled SHA-256 identical), no references in code or notes; probably a leftover test copy. Originals untouched. 3.1 GB is freed only when the Recycle Bin is emptied | Claude |
| 2026-12-03 | Cleanup | `_Region_Analysis/propagation_classes_DV-I.csv` sent to the Recycle Bin (Cole's OK): first-test output of the old classifier, superseded by `propagation_classes.csv` (DV-I included, corrected method) | Claude |
| 2026-12-03 | Task | Region heatmap relabelled (Cole: the field doesn't depend on fibre diameter): now `region_heatmap.png`, titled "sampled every 1.48 mm along the nerve" instead of "15 µm". Checked: node-spacing choice changes values ~±20% (1.09 mm +18%, 1.76 mm −8% median vs 1.48 mm) with config ranking kept (rank corr 0.90–0.99). `region_metrics.csv` gains `dx_mm`; module + local README updated. GitHub copy still has `region_heatmap_D15.png` | Claude |
| 2026-12-03 | Task | Sampling variants of the region heatmap (Cole: compare and choose). `node_profiles` gained `spacing_m` / `smoothing_m` (backup `.bak_before_sampling_variants`); render-style = E_par from a ±0.25 mm local difference, Savitzky-Golay window round(5 mm / spacing) cubic, f = −dE_par/ds. Validated against the Sim4Life render-pipeline profiles of 12-01 (DV-I, 263 paths): correlation 0.99 per path, peaks 0.95× (5–95% 0.79–1.07) at Sim4Life's real 0.925 mm spacing. All 9 configs × 2 polarities (633 s), `_Region_Analysis/Sampling_Variants/`: node 1.48 mm unsmoothed ≈ render-style (median 1.04×, 0.85–1.28, rank corr 0.99); 1 mm unsmoothed 1.29× render-style (1.00–1.93, rank corr 0.96) | Claude |
| 2026-12-03 | Task | **Decision (Cole): the region heatmap stays on node spacing (1.48 mm, unsmoothed)** (`_Region_Analysis/region_heatmap.png`), after seeing that the renders' 5 mm Savitzky-Golay smoothing changes region medians by ≤ ~12% but cuts sharp thoracic (B) peaks by up to ~60%. The render-style and 1 mm variants stay in `Sampling_Variants/` for reference | Claude |
| 2026-12-03 | Repo | Pushed `cc19114` (Cole's OK): `Figures/Region_Analysis/region_heatmap.png` replaces `region_heatmap_D15.png` (relabelled by sampling distance), README (sampling + why not smoothed like the animations), `region_metrics.csv` with `dx_mm`. Only those files committed | Claude |
| 2026-12-03 | Repo | Pushed `1608cbd` (Cole's request): `Data_Old/` (35 files) and `Figures/Figures_Old/` (14 files) removed from tracking (`git rm --cached`; files kept on disk) and listed in a new `.gitignore`. They remain in the history of earlier commits | Claude |
| 2026-12-03 | Repo | Pushed `ce364ed` (Cole's request): `MEP Case Study/` (148 files) and `Mask_Filter_J_Field/` (30 files) untracked the same way (kept on disk, added to `.gitignore`) | Claude |
| 2026-12-03 | Repo | Pushed `d3a5d75` (Cole's request): `Electrode Montage Vector Viewer Images/` (51 files), `.ipynb_checkpoints/` and every notebook except `SIM4LIFE_Guide_Notebook.ipynb` untracked; `.gitignore` now ignores `*.ipynb` with an exception for the guide notebook. `code_for_figure_prep.ipynb` and `j_field_integral_analysis.ipynb` were already deleted on disk (only in git history now). Guide notebook in the repo updated to the current version (5 cells differed: 228, 439, 483, 648, 673; outputs included as before) | Claude |
| 2026-12-03 | Repo | Restored `code_for_figure_prep.ipynb` (12 cells) and `j_field_integral_analysis.ipynb` (5 cells) to the repo folder on disk from git history (`ce364ed`), at Cole's request; ignored by `.gitignore`, so they stay local | Claude |
| 2026-12-03 | Repo | `Table of Material Value.xlsx` untracked (kept on disk, added to `.gitignore`) and pushed, at Cole's request | Claude |
| 2026-12-03 | Repo | Pushed `ceeecee` (Cole's request): new `Code/` folder with `SIM4LIFE_Guide_Notebook.ipynb` (git mv from root), `Functions/` (11 modules + `tools/`, copies of 9.2\Functions, identical) and `modules/` (6 files from 9.0\modules, backups excluded), layout so `modules.*` / `Functions.*` imports resolve with `Code/` as working folder (paths in cells: To-do T18); `.gitignore` exception moved to `Code/`, `__pycache__/` added. Root `README.md` with repo schema, configs, run notes, IT'IS ViP licence + citations (model DOI: T19). `Figures/Threshold_Boxplots/` (6 PNGs from `Publication_Results_Final/Figures/`; **revisit/check: T17**). DH-C row added to `Current Normalization Data.csv` (local + repo; factor 0.102712 from the project, peak current 1.3769 A and impedance 72.63 Ω derived as for the other rows; backup `.bak_before_DH-C_row`). `to_repo.py` SOURCES now also allows `9.0\modules`. Not done (Cole): Depol_Master (other session), DRG_Localization. Note: 5 files under `Sham_Trial_Data/` are tracked in git (not touched) | Claude |
| 2026-12-03 | Figure | `region_boundaries.png` cleaned up (Cole): knee / mid-thigh text notes removed (dotted lines kept, explained in the legend), "front = right" removed from the side-view title, cathode marker + legend entry removed, vertebral levels T8–L5 labelled on the spine close-up (tick at the spine = centre of each vertebral body, from the `Vertebra_cancellous_<level>` tissue labels; sacrum not labelled, too close to L5), title no longer says "Provisional". Script `Functions/tools/plot_region_boundaries.py` (backup `.bak_before_label_cleanup`). Figure + script pushed to GitHub afterwards (Cole's OK) | Claude |
| 2026-12-03 | Repo | Repo folder `code/` renamed to `Code/` (Cole), pushed `1f5ebce`; `.gitignore` exception, README, CLAUDE.md and this log updated | Claude |
| 2026-12-03 | Repo | `Sham_Trial_Data/` untracked at Cole's request (`git rm --cached`, files not opened or changed; added to `.gitignore`) and pushed. Remains in older commits' history | Claude |
| 2026-12-01 | Run | With Cole's OK, removed only the 6 large `_Output.h5` originals from the C: results folder (inputs, logs and DO-I's `_Output_failed.h5` kept on C:). C: free 171 → 395 GB. These 6 Reversed sims now show no results in Sim4Life; to re-extract, copy the `_Output.h5` back from D: first | Claude |
| 2026-12-01 | — | State check from the second account ("Simulation Controller 2", read-only): kernel PID 3584 up, Analysis tab active, cwd 9.0, Sim4Life 16.6 GB / 3.49 M handles, no iSolve running. 44 DV-PI - Reversed spheres confirmed in the live project. Not loaded in the kernel yet: `MASTER_ANIMATION`/views ("Animation: Master Script") and `depol_pipeline.py` (`render_depol_pair`, `ROLE_PADS`) | Claude |
| 2026-12-01 | — | New `Publication_Results_Final/MRG_Fiber_Geometry.csv`: Sensory MRG node-node separation (10/15/20 µm → 1087.3/1480.31/1759.16 µm) and the other MRG geometry, transcribed from Cole's screenshots of the Sim4Life Axon Model panel. Ratios agree with `fiber_max_nodes.csv`. Motor MRG not included | Claude |
| 2026-12-01 | — | Node-count check, all 1248 fibres: spline length (`MeasureLength`, live project, read-only) / GUI node spacing gives `Max_Node = floor(L/spacing)` for every fibre, sensory and motor. `Max_Node` is a 0-based index (381 spikes at node[Max_Node], none above), so n = Max_Node + 1 and L = (n − 1)·spacing + leftover < 1 spacing. Motor fibres consistent with the sensory spacings | Claude |
| 2026-12-01 | 6 | `DV-I_spike_locations.csv`: added `Fiber_Length_mm` (spline `MeasureLength`) and `Spike_Distance_mm` (Spike Node × spacing from `MRG_Fiber_Geometry.csv`, measured from node[0] = spline start; checked: node[0] spike points sit on the spline's first vertex, < 0.0001 mm). 1248 rows, no distance > length. Original kept as `DV-I_spike_locations.backup_2026-12-01.csv`. Other configs wait for Cole's review. Note: re-running `save_spike_tables` overwrites the file without these columns. Script: Claude scratchpad `add_spike_distance.py` | Claude |
| 2026-12-01 | 6 | Per Cole: added `Spike_Fraction` (distance ÷ length, 0 = root entry zone) and applied `Fiber_Length_mm` / `Spike_Distance_mm` / `Spike_Fraction` to **all 16** `<cfg>_spike_locations.csv` (9 normal + 7 Reversed). Each original kept as `<cfg>_spike_locations.backup_2026-12-01.csv`; no distance > length anywhere. Columns also built into the notebook's `save_spike_tables` (cell 439; backup `SIM4LIFE_Guide_Notebook.backup_2026-12-01.ipynb`, only that cell changed), so re-running it keeps them. Tested live on DV-I: identical to the script output (one 0.001 mm rounding tie); script file restored, kernel cwd restored. Needs `MRG_Fiber_Geometry.csv` in `Publication_Results_Final` | Claude |
| 2026-12-01 | Git | Pushed to GitHub (`main`, at Cole's request), via `to_repo.cmd`: `ecca00a` replaces the 10 spike tables in `Data/<cfg>/` with the new 6-column versions (old repo copies checked identical to the local backups); `9f7964d` adds `Data/<cfg> - Reversed/` (titration CSV + spike table) for DH-C, DM-R, DO-I, DV-I, DV-PI, DV-U. Rebased onto 2 remote commits from Cole (figures) first. Only these files committed; the repo's other uncommitted changes (incl. `Sham_Trial_Data`) untouched. Still missing in git: DV-PU and DO-C - Reversed (no NEURON results), `MRG_Fiber_Geometry.csv` | Claude |
| 2026-12-01 | Git | `68909af`: added `Data/MRG_Fiber_Geometry.csv` and pushed (Cole's request) | Claude |
| 2026-12-01 | 6 | **DRG localization started** (classifying spike sites as REZ / root / DRG / periphery). The model has no DRG mesh; separate dorsal/ventral root meshes exist C1–L2, combined `Nerve_root_<L3–S4>` below, then `Nerve_spinal_<level>`. Meshes are licence-protected (no vertex access), so new module `Functions/drg_locator.py` measures the nerve's inscribed cross-section radius along a fibre with signed point-mesh distances and takes the DRG as the radius peak near the dorsal-root → spinal-nerve junction. **T11 right (fibre 01): DRG at s = 20.5 mm** (radius ×1.95 the root's; junction 19.0 mm; extent 19.0–21.5 mm). Visual check confirms a distinct ganglion-shaped bulge there, containing the DV-I - Reversed T11 right spike sites. Point `DRG_T11_right` added in model group `DRG_Centers` (project NOT saved). Profile CSV + snapshots in `Publication_Results_Final/DRG_Localization/`. Caveat: the meshes are jagged with internal folds, so absolute radii are underestimates; only the relative bump is used | Claude |
| 2026-12-01 | 6 | **DRGs located for all dorsal roots T7–L2** (58 fibres; `locate_level`, one kernel call per level). Fibres of one root agree (spread ≤ 0.4 mm except T11 left 1.1, L1 left 1.9). DRG sits 2.5–7 mm past the dorsal-root → spinal-nerve junction, 2.5–5.6× the root radius. Points `DRG_<level>_<side>` in `DRG_Centers` (16), per-fibre table `DRG_Localization/drg_per_fibre.csv`, contact sheet `contact_sheet_DRG_dorsal_T7-L2.png`. Visual check: 13/16 on a clear bulge, L1 left fixed (re-run with `search_mm=3`, now on the bulge at 28 mm), **T11 left unresolved** (radius plateau; picked 34 mm, a rounder bulge is visible at ~42 mm; needs Cole's eye). Module fixes: `find_mesh` (trajectory groups share mesh names, e.g. `Nerve_spinal_L1_left`), inscribed circle must contain the fibre + triangle-inequality guard (`Nerve_spinal_L1_left` gives broken signed distances). Also: the L1 left fibre runs partly outside its nerve mesh. **Lower levels (combined `Nerve_root_*`, not marked/saved):** swelling found at L3 (+12–13 mm past junction, ×5–6), L4 (+10–14 mm, ×5); L5, S1, S2 (junction at 125–148 mm, cauda equina) peak exactly at the +15 mm window edge, so not trusted yet. Caveat: combined roots carry motor fibres too, which anatomically bypass the DRG. Project not saved since the T7–L2 points | Claude |
| 2026-12-01 | 6 | **T11 left DRG fixed** (Cole: it lies nearer the cord, where the roots split). Re-run with `locate_level("T11", sides=("left",), window_mm=5.0)` → s = 23.0 mm (junction 21.0), all 3 fibres agree; snapshot shows the point on the round bulge. (My earlier "bulge further out at ~42 mm" read the picture the wrong way round: that end is the cord side.) All 16 dorsal T7–L2 DRGs now visually confirmed. `locate_level` gained `window_mm` | Claude |
| 2026-12-01 | 6 | **L3–S2 DRGs** (combined `Nerve_root_*`, 149 fibres, `kind="root"`, `search_mm=3`, window 15 mm L3–L4 / 25 mm L5–S2): DRG 9–25 mm past the root→spinal-nerve junction, ×4.7–7.0; points marked (10). Anatomy: DRGs exist at every level, lumbosacral ones larger and more intraspinal/in the sacral canal, so expected. Snapshots (top + side): a distinct bulge only at S1 left, weak at L3 R, L5 R, S1 R, S2 R; elsewhere the point sits where the thin root becomes the thick spinal nerve. Cole: keep L3–S2 points as they are. **Ventral junctions** T7–L2 (55 fibres, `locate_junctions`): 7–43 mm. **New `Functions/spike_site_classifier.py`**: classes REZ (≤ 3 mm) / Root / DRG / DRG level (motor) / Periphery + `At_Fibre_End` flag (last 2 nodes); DRG extent widened by 1 node spacing (Cole). Checks: DM-R Rev T11 R → REZ, DV-I Rev T11 R → DRG, DV-U 345–434 mm → Periphery (434 = fibre end). Written to 9 configs (DH-C … DO-I - Reversed); **stopped at DV-I: file locked** (open in another program); remaining 6 + `Spike_Site_Summary.csv` to rerun with `classify_all()`. Project not saved since the L3–S2 points | Claude |
| 2026-12-01 | 6 | Classifier rerun after Cole closed the file: **all 16 spike tables** now have `Spike_Site` + `At_Fibre_End` (8 columns), and `Publication_Results_Final/Spike_Site_Summary.csv` (config × fibre kind × modality counts) is written. Each config sums to 1248, no Unknown. Normal polarity: ~1060–1090 REZ per config; Reversed DM-C/DM-R/DV-U and DH-C mostly Root (763–949); DO-I/DV-I/DV-PI Reversed mostly Periphery (609–844) with 68–133 DRG + 51–131 DRG level (motor). Not yet in `save_spike_tables` (re-running it drops the two columns; rerun `classify_all()` after) | Claude |
| 2026-12-01 | 6, Git | `save_spike_tables` (notebook cell 439) now also adds `Spike_Site` / `At_Fibre_End` via `spike_site_classifier.classify_rows` (backup `SIM4LIFE_Guide_Notebook.backup_2026-12-01b.ipynb`, only that cell changed). Tested live on DV-I: identical to the classifier output (0 class/flag mismatches; one 0.001 mm rounding tie in distance); file and kernel cwd restored. Cole must Reload Notebook from Disk. Pushed `7dd212d` (Cole's request): all 16 classified spike tables + `Data/Spike_Site_Summary.csv`. `drg_per_fibre.csv` NOT pushed (DRG centre coordinates = anatomy geometry, IT'IS licence) | Claude |
| 2026-12-01 | 6 | Spike-site bar charts (15 µm, configs grouped, Normal/Reversed panels, counts; hatched = Periphery at fibre end): `Publication_Results_Final/Spike_Site_Figures/Spike_Site_Sensory_15um.png` (n = 210) and `Spike_Site_Motor_15um.png` (n = 206), drawn by `make_spike_site_chart.py <Sensory|Motor> <d>` (+ `_counts.json`). Interactive version with Sensory/Motor and counts/% switches: private artifact https://claude.ai/artifact/5Y9e2tN7yE4dDa6hXKN6Py. Motor: Normal ~174–182 REZ (DH-C 160 Root); Reversed DO-I 56 at DRG level (motor), 131 Periphery | Claude |
| 2026-12-01 | Git | Pushed `a1b4f94` (Cole's request): `Figures/Spike_Site/` = sensory + motor 15 µm PNGs, their `_counts.json`, `make_spike_site_chart.py`. Checked first: all 16 `Data/<cfg>/<cfg>_spike_locations.csv` and `Data/Spike_Site_Summary.csv` in the repo are byte-identical to the local classified versions (8 columns, pushed in `7dd212d`), so no table changes were needed | Claude |
| 2026-12-01 | Git | Standalone interactive chart `Spike_Site_Interactive_15um.html` (Sensory/Motor + counts/% switches, table; no internet needed) added to `Publication_Results_Final/Spike_Site_Figures/` and `Figures/Spike_Site/`; committed as `e762393` and pushed (Cole's OK). The push (`82f177c..07ea400`) also carried `07ea400` "Track full-resolution depol polarity pages with Git LFS" (1-line `.gitattributes`), committed locally on top of mine at 18:46 by the other account and not yet pushed; flagged to Cole. Also fixed a legend layout bug (chart SVG rule caught the legend icon) in it and in the published page | Claude |
| 2026-12-01 | Git | Pushed `82f177c` (Cole's request): the 4 existing compact depol polarity pages → `Animations/<cfg>/<cfg>_depol_polarity_interactive_compact.html` for DM-C, DM-R, DV-I, DV-U (copied with `to_repo.cmd`, SHA-256 verified, only these 4 files staged). DO-I/DH-C to follow once rendered (T2–T4). Hosting plan (T12): compact pages in the repo as normal files; full pages (140–173 MB) need Git LFS or Release assets (Zenodo later, not yet). Next: set up LFS | Claude |
| 2026-12-01 | Git | **Git LFS set up** (Cole's OK). `07ea400`: `.gitattributes` tracks `Animations/**/*_depol_polarity_interactive.html` only (compact pages stay normal git). `a2d5330`: full pages for DM-C, DM-R, DV-I, DV-U (147–173 MB, 639 MB LFS upload), SHA-256 verified. `to_repo.cmd` gained `--lfs` (up to 2 GB, refuses unless `git check-attr` says the path is LFS-tracked; backup `to_repo.py.bak_before_lfs`). LFS files download from GitHub, they don't render there; free-account LFS bandwidth is limited. Note: this push also published the other account's local commit `e762393` (Spike_Site_Interactive_15um.html), committed in the shared repo folder between my two commits | Claude |
| 2026-12-01 | T2 | DO-I depol set-up done, **not rendered** (waiting for Cole's go). Ran cells 471 + 479, loaded `depol_pipeline.py` unchanged (Cole: keep its Reversed `electrode_combinations` entries, as last week), then `claude_tools\depol\setup_DO-I.py` (`setup_depol_pair("DO-I")`, 176 s; GUI left on DO-I - Depol Normal). Spheres 24 Normal / 45 Reversed. Check 0→100 / 100→500 mA: Normal back 2.74/1.82, front 0.41/0.57; Reversed back 2.65/1.20, front 0.52/0.60 (healthy; all front views above 0.15). Sheet `checks\check_DO-I_depol.png`. Sim4Life 9.8 GB / 3.5 M handles | Claude |
| 2026-12-01 | T2 | **DO-I depol rendered** (Cole's go), 19:07–20:10: all 8 views complete + manifests; 300-vs-500 mA back 0.44 / 0.39, front 0.23 / 0.18 (healthy). The body entity had been left hidden (`Visible` False), so the intro scenes showed only spine + nerves; with Cole's OK patched afterwards (`claude_tools\depol\patch_intro.py`: body on, `patch=True` re-render of full_body/fade_body/zoom_in, all 4 views, neighbour-frame diff 0.00). Project saved 20:13 (158 s). Full polarity page built (173 MB) and pushed via LFS (`1659c9e`). CLAUDE.md §9/§13: body-visibility check added. Handles 4.66 M after | Claude |
| 2026-12-01 | — | NEURON - DO-C - Reversed results downloaded from the remote server 23:13 (`91f7b428_Output.h5`, 37.2 GB); not extracted yet. DV-PU - Reversed (`6df4a3d1`, relaunched ~14:12) still running remotely | Claude |
| 2026-12-02 | Run | **DH-C setup stall (12-01 ~00:06)**: setup job hung after 4/12 check snapshots; project not saved after 20:13. Sim4Life restarted 09:34 (no save). | Claude |
| 2026-12-02 | Licence | **Jeduk licence had expired 1 Dec 2026** (all 7 JEDUK features in `License_Server_FLEXID_<id>_V10.0_July2027+Jeduk.lic (the .lic in the Licensing Tools folder)`). Symptom: body group `Transparency` stuck at 0.5 and ignored new values (render pre-check refused: "body transparency 0.5000, script says 1.0000"); anatomy leaves not exposed to code. Fix: Cole's new file (Jeduk to 1-jul-2027, marked Temporary) copied over the same filename in `C:\Users\Public\Documents\ZMT\Licensing Tools\9.6\` (old kept as `.bak_expired_2026-12-01`), then `lmutil lmreread -c <that .lic> -vendor SPEAG` (no admin needed; `-c 55202@localhost` fails). Sim4Life must be restarted afterwards (closed without saving 10:24, reopened; log shows `OUT: "CMODEL_JEDUK_POSABLE"`). | Claude |
| 2026-12-02 | Render | Working-coordinate **"Grid" entity was visible** after reload (grid rectangle in back views): hidden (`WorkingCoordinateSystem 'Grid'.Visible=False`). Check it after each reload. Body was saved hidden (Visible=False) — `setup_DH-C.py` turned it on. | Claude |
| 2026-12-02 | Render | **DH-C depol pair rendered** (10:34–11:37, 8 views; 300v500 back 0.388 / 0.302, front 0.091 / 0.080 — low because all DH-C pads are on the back; checked by eye at 100/300/500 mA, not frozen). One truncated PNG (Reversed front f00537) broke the page builds; repaired with patch=True re-render of `ramp_100_500` (`claude_tools\depol\patch_scene.py`), all 5344 frames then decode. Pages: full 134 MiB, compact 23.4 MiB (sent). Project saved 12:06 (98 s). | Claude |
| 2026-12-02 | Git | Pushed `a95ff5a` (Cole's request): DH-C full (LFS) + compact pages, DO-I compact page. Only that commit went out; other working-tree changes left untouched. | Claude |
| 2026-12-02 | Extract | **DO-C - Reversed extracted** with Cole's notebook cells (1 imports → 231 `Neuron_Data_Extraction` → `create_spike_sites` → 435 `node_rename` → 443 `save_spike_tables` → 450/451 hotspots): CSV 1248 rows, no NaN, 10.5–1325 mA, median 93.0 (normal 22.7), 0 identical; 1248 spike sites; 26 spheres (15 µm, 416 points). Cell 1 is needed first after a restart (`datetime`). Cole: run his notebook cells, don't write wrapper scripts. `ROLE_PADS` gained DO-C (backup `depol_pipeline.py.bak_before_DO-C`). | Claude |
| 2026-12-02 | Render | **DO-C depol pair rendered** (12:38–13:43; 300v500 back 0.403 / 0.425, front 0.183 / 0.206; 5344 frames all decode). Pages: full 156 MB, compact ~25 MiB (sent). Not pushed yet. Sim4Life at ~45 GB / ~5.5 M handles after build + render: save + restart before the next config. Remaining: DV-PU (extract first) and DV-PI (needs ROLE_PADS + layers). | Claude |
| 2026-12-02 | Render | **DV-PI depol pair rendered** (15:3x-16:47; 300v500 back 0.431 / 0.425, front 0.249 / 0.185; 5344 frames all decode). Compact polarity page (27.9 MB) built and sent; full pages building offline. Memory at end: 77 GB committed (working set trimmed to ~10 GB by Windows), 7.0 M handles: save + restart advised before DV-PU. | Claude |
| 2026-12-02 | Data | **Activating-function CSVs** (teammate request via Cole): unsmoothed discrete f = d2V/ds2 = -dE_parallel/ds per mA along all 263 paths at 15 um node spacing (1.480 mm), Normal polarity, signed + depolarizing-only column, for DV-I, DV-U, DV-PU, DV-PI, DM-R, DM-C. Built offline with `nerve_region_analysis.node_profiles` (no kernel). Outputs `_Region_Analysis/Activating_Function/`; pushed to git `92aeca2` as `Data/<cfg>/<cfg>_activating_function_15um.csv` + `Data/Activating_Function_README.md`. | Claude |
| 2026-12-03 | Git | Repo cleanup (Cole's request), commit `42475d7`, pushed (Cole's OK): removed `Data/DO-C Quasi Static/` and `Data/DV-U - Isotropic Test/`, and all 9 old single-polarity `master` pages from `Animations/`; added DO-C and DV-PI depol polarity pages (full via LFS + compact). `Animations/` now holds 16 HTMLs = full + compact polarity pages for DH-C, DM-C, DM-R, DO-C, DO-I, DV-I, DV-PI, DV-U (DV-PU being rendered). The 6 existing polarity pages were checked identical to the latest local builds. Note: the repo folder `Animations/DO-C/ANTtocheckcamPANT/frames/` (600+ untracked render PNGs, incl. full-body front frames) is NOT committed and must not be (IT'IS licence); it was briefly staged by a folder-level `git add` and unstaged before the commit | Claude |
| 2026-12-03 | Extract | **DV-PU - Reversed extracted** with Cole's notebook cells (1, 228/231, `create_spike_sites`, 434/435, 439/443, 450/451; sim_name only): 1248 rows, 0 NaN, 5.0-616 mA (median 133 vs 20 Normal), 1248 spike sites, 34 D15 spheres. `ROLE_PADS` gained DV-PU (backup `.bak_before_DV-PU`). Note: a second Sim4Life instance (PID 6804) was open on the same project at session start; it was closed during the session. DV-PI depol layers are not in the reopened project (built after the last save); renders on disk unaffected. | Claude |
| 2026-12-03 | Render | **DV-PU depol pair rendered** (14:36-15:40; 300v500 back 0.412 / 0.427, front 0.232 / 0.208; sphere-free back 0.422 / 0.521, front 0.228 / 0.219; 5344 frames all decode). Compact page (27.7 MB) sent; full pages building offline. **All depol polarity renders now complete.** Project NOT saved since restart (DV-PU extraction + layers unsaved). | Claude |
| 2026-12-03 | Git | Pushed `715975f`: DV-PU depol polarity pages (full via LFS + compact). DO-C and DV-PI pages were already pushed by the Teams account in `42475d7` (verified identical to the current builds); `18cd67a` (region analysis) was pushed by that account too. All 9 configs' polarity pages are now on GitHub. | Claude |
| 2026-12-03 | Data | Activating-function CSVs added for **DO-I, DO-C, DH-C** (same offline method as 92aeca2; 107,218 rows each, no NaN; DH-C read from its uncompressed EM output, ~13 min). README updated to list all 9 configs. Pushed `ef6e0c6`. | Claude |
| 2026-12-03 | Git | Page audit: all 9 configs' full (LFS) + compact depol polarity pages complete and identical to local builds at `ef6e0c6`. Deleted (Cole's OK) the untracked repo folder `Animations/DO-C/ANTtocheckcamPANT/` (598 superseded DO-C master front frames copied 2026-11-19, 251 MB; never committed). | Claude |
| 2026-12-03 | HTML | **Master polarity pages** (Cole): one page with a Config dropdown, player otherwise identical to the per-config pages. Built offline by new `Functions/tools/build_master_html.py` from the 18 finished pages (frames byte-identical, verified). Full = `Depol_Master/depol_master/index.html` + `data/<cfg>.js` (loaded on selection, max 3 configs held, ~0.5 GB); compact = single `depol_master_compact.html` (246 MB). Both tested in headless Chrome (all configs x polarity x spheres x currents, carry-over, keys, URL hash): PASS; open in 0.6 / 0.8 s. Pushed `4370367` (LFS rules added to .gitattributes). | Claude |
| 2026-12-03 | Docs | CLAUDE.md updated with today's work (header, §3 second instance + committed memory, §4 new modules, §5.6/5.7, §7.1 page formats, new §7.2 master pages + §7.3 activating-function CSVs, §9 licence/Grid/extraction/PNG lessons, §10 notebook-cell extraction, §11 git notes, §12 status, §13 checklist). CLAUDE.md + this log pushed to the repo as `Project_Notes/` (Cole's request), each with a **remove-from-git-later** note at the top. Licence host ID redacted from the 12-02 licence row first (backup `.bak_before_git_redact`). | Claude |
| 2026-12-08 | 4 | Compared the anisotropy code with its source (`EM_sim.py`, Rowald): the original derives the tensor from a separate rostro-caudal "Subject_Anisotropy" sim (1 V / 0 V on the cord end caps), ours from each montage's own stimulation field. Note added to Issue 4; nothing run | Claude |
| 2026-12-08 | 4 | Measured offline (all 9 configs) the angle between our tensor axis and the fibres and the effect of the anisotropy on the drive along the 263 paths: drive changes mostly 1–11%, config ranking mostly within ±3.5% (outliers DO-C, DH-C up to ~15%); DM-R soleus outlier unchanged. Found the origin of Rowald's Lower/Upper_Boundary (git history `f7af8c0`). Planned: DV-I Rowald-style tensor test (needs Sim4Life; Cole launches) | Claude |
| 2026-12-08 | 4 | Prepared (not run) the DV-I Rowald-style test cells: `claude_tools/aniso_test/DV-I_rowald_cells.py` (orientation sim with Plane Z- 1 V / Z+ 0 V, no electrodes, WM+Nerve 1 S/m; existing cells 76 + 89/90 for the tensor; new sim `DV-I - Anisotropic Conductivity (Rowald)`). Cole launches both solves | Claude |
| 2026-12-08 | 4 | Ran A1 (Cole's go): created `DV-I - Orientation (Rowald)` (clone of DV-I; Cathode/Anode removed; Nerve + Brain (White Matter) 1 S/m; Plane Z- 1 V, Plane Z+ 0 V, other planes Flux; materials + grid updated). Not run, project not saved | Claude |
| 2026-12-08 | 4 | Rowald repo, all 70 commits searched: `Lower_Boundary`/`Upper_Boundary` are never created in code (hand-made entities in his model). Related evidence in history: `5_Nervefibers/Instructions.docx` (fibre direction field = sim on WM + roots only, dorsal-root patches 1 V / ventral-root patches 0 V), `4_Mesh/Scripts/sigma_aniso.py` (same tensor formula, from a separate subset-mesh sim), `Jeduk_scripts/EM_sim_Jeduk.py` (Abdallah 2023: Jeduk cervical ROI, WM isotropic 0.6, no anisotropy). Our grid: Plane Z- touches no tissue (below the feet), Z+ cuts the neck at C6, side planes touch nothing -> the A1 plane setup is invalid (Cole was right). `DV-I - Orientation (Rowald)` still in the project (unsaved) | Claude |
| 2026-12-08 | 4 | Looked for Sim4Life's own anisotropy tools. 9.6 already has `s4l_v1.analysis.evaluators.AnisotropicConductivityEvaluator` (GUI "Anis. Conductivity", Lambda1/Lambda2: tensor from an E/vector field, LF order XX,YY,ZZ,XY,YZ,ZX) = the built-in version of our hand-written function, plus `ConductivityTensorMappingEvaluator` (DTI, Tuch 2001). V10.0 notes: tensors settable via Python API; V10.0.1 fix for LF anisotropic maps smaller than the domain; a "personalized transcutaneous spinal cord stimulation" tutorial exists in V10. ZMT forum (2026-01) recommends a preliminary QS-Ohmic sim with Dirichlet BCs at the structure's ends for the direction field, same principle as Rowald. No V10 install here to check the tutorial | Claude |
| 2026-12-08 | 4 | Read the installed tutorials (`C:\Users\Public\Documents\ZMT\Sim4Life\9.6\Documentation\Example Notebooks\`): `tutorial_personalized_transcutaneous_spinal_cord_stimulation` is isotropic (IT'IS database materials, no anisotropy, no fibre direction); `tutorial_dti_conductivity` = DTI -> `ConductivityTensorMappingEvaluator` (Tuch) -> `MaterialSettings.SetInhomogeneousConductivity(output)` on white matter, component order XX,YY,ZZ,XY,YZ,ZX (matches ours). Neither covers deriving fibre direction without DTI. V10 copies not checked (not installed) | Claude |
| 2026-12-08 | 4 | Cole chose to test option B (spline tangents) without committing to it (Rowald's method may still be tried); Cole deletes the A1 sim himself. Wrote, NOT run: `claude_tools/aniso_test/build_tangent_tensor.py` (offline: nerve cells get the tangent of the nearest of the 263 paths crossing their tissue label, cord WM gets the centreline tangent, all else isotropic 0.348; sparse output + cell-ordering check) and `DV-I_tangent_cells.py` (K1 verify ordering + build field, K2 cache, K3 new sim `DV-I - Anisotropic Conductivity (tangent)`) for Cole's review | Claude |
| 2026-12-08 | 4 | Ran `build_tangent_tensor.py` (offline, 70 s): 274,821 directed cells (nerve 251,430 in 105 tissue labels crossed by the 263 paths, 97% of those labels' cells within 10 mm, median 0.98 mm from a path; cord WM 23,391); 605 nerve labels without a path (199,366 cells) stay isotropic 0.348. Check at the 15 um nodes: 100% of nodes in directed cells, tensor axis vs fibre median 1.1-1.5 deg (95th pct ~5.7). Output in `9.6\Anisotropic_Conductivities\Tangent_Tensor_DV-I_*` (17 MB). K1-K3 not run | Claude |
| 2026-12-08 | 4 | Ran K1 (Cole's go): cell-ordering check passed (Sim4Life E vs offline E at 2000 cells: cos 1.0000, i.e. x-fastest confirmed); added analysis algorithm `Anisotropic Conductivity_DV-I_tangent` (274,821 directed cells, rest isotropic 0.348) in 94 s. Project not saved; K2/K3 not run | Claude |
| 2026-12-08 | 4 | K3 changed to import the tensor from `9.6\Anisotropic_Conductivities\Anisotropic_Conductivity_DV-I_tangent.cache` (cell 103/104 steps; reuses an already-imported cache with that file name). Cole saving the project and exporting the cache himself. Not run | Claude |
| 2026-12-08 | 4 | Ran K3 (Cole's go, after he saved and exported the 14.4 GB cache): created `DV-I - Anisotropic Conductivity (tangent)` (clone of DV-I; tensor imported from `Anisotropic_Conductivity_DV-I_tangent.cache`, assigned to Nerve + Brain (White Matter); materials + grid updated; GMRES). Not run - Cole launches. Next: offline comparison of its drive vs current aniso and iso | Claude |
| 2026-12-08 | 4 | Wrote `claude_tools/aniso_test/compare_tangent.py` (offline): iso vs current aniso vs tangent drive at the 15 um nodes of the 263 paths, both polarities, per-path and strongest-per-family peaks (all nodes / interior), grid-identity check and a bulk-tissue normalization fit (V_tangent = k x V_aniso > 20 mm from any path). Dry test with the aniso file as stand-in: all tangent/aniso ratios 1.000, grids identical, 43 s; outputs in `results/` (`*_DRYTEST_*`). Ready for when the tangent sim is solved | Claude |
| 2026-12-08 | 4 | Direction difference old DV-I tensor (axis = iso DV-I E, recomputed offline) vs tangent tensor at the 274,821 directed cells (`claude_tools/aniso_test/compare_directions.py`): median 37 deg (IQR 19-65); dorsal/ventral roots median 45 deg (50% > 45 deg), femoral 41, sciatic/tibial 31, cord WM 30. Old tensor's conductivity along the fibre median 0.41 S/m (roots 0.34) vs 0.6 in the tangent tensor. Also checked: old D: DV-I cache and new tangent cache are the same size (15,461,766,600 bytes) | Claude |
| 2026-12-08 | 4 | Coverage check: the old DV-I tensor was used in 2590 entities / 490,158 cells (read from the material map of its result file: non-uniform conductivity); tangent v1 directed only 274,821 and left 199k nerve cells isotropic (incl. leftover Nerve_sciatic, spinal L5-S2 next to the paths); brachial plexus, rami, sympathetic trunks (8,183 cells) were missed by v1's name filter; Cerebrum WM has 0 cells in the grid. At Cole's request wrote v2 for review, NOT run: `claude_tools/aniso_test/build_tangent_tensor_full.py` (exact old coverage; path tangent w/o cut-off, cord centreline, local PCA axis of the entity elsewhere, with PCA-vs-path error checks) + `DV-I_tangent_full_cells.py` (F1 build, F2 export `..._tangent_full.cache`, F3 re-point the unsolved tangent sim) | Claude |
| 2026-12-08 | 4 | Ran v2 builder (Cole's go). First run saved NaN directions (seeds with no 10-cell ball) - caught, fixed (fallback to nearest path tangent + finite/norm assert before saving), rerun in 13 s. Result: 490,158 cells = old coverage (path 259,218, cord WM 23,391, local PCA axis 204,808, nearest-path fallback 2,741). PCA error vs known path tangent: median 3.0 deg, 95th 20.9; PCA vs nearest path within 3 mm: median 6.2, 95th 37.6; 1.1% of PCA cells ambiguous (linearity < 0.5 at 20 mm). Saved `Tangent_Tensor_DV-I_full_sparse.npz`. Next: Cole saves + restarts, then F1/F2/F3 | Claude |
| 2026-12-08 | 4 | Ran F1 (Cole's go, without restart, risk accepted): ordering check cos 1.0000; built `Anisotropic Conductivity_DV-I_tangent_full` (490,158 directed cells) in 94 s. Sim4Life now 81.3 GB committed, 48.6 GB free RAM - above the 70 GB line; save + restart recommended after the cache export (F2). Tangent sim still points at the v1 cache until F3 | Claude |
| 2026-12-08 | 4 | Cole exported the v2 tensor over `Anisotropic_Conductivity_DV-I_tangent.cache` (11:38). Verified offline (the .cache is HDF5; data at byte 36512): identical to the v2 tensor at all 490,158 cells. Checked the 9.6 API: SetInhomogeneousConductivity takes only an analysis output (no file argument); ZMT DTI tutorial does the same. Added cell F3b (new clone `DV-I - Anisotropic Conductivity (tangent full)`, fresh DataCacheImporter on that file) for review, NOT run | Claude |
| 2026-12-08 | 4 | After Cole's save + restart (PID 13356): ran cell 1, then F3b: created `DV-I - Anisotropic Conductivity (tangent full)` (clone of DV-I; fresh DataCacheImporter on `Anisotropic_Conductivity_DV-I_tangent.cache` = v2 full-coverage tensor; Nerve + Brain (White Matter); GMRES). NOT run, project not saved after F3b. Sim4Life 33.5 GB committed. Old `(tangent)` sim (v1 link, ambiguous) should not be solved. Compare later with `compare_tangent.py --tangent-sim "DV-I - Anisotropic Conductivity (tangent full)"` | Claude |
| 2026-12-08 | — | At Cole's request moved the masters of CLAUDE.md and this Issues Log into the repo (`Project_Notes/`); local copies backed up as `9.2\*.backup_2026-12-08.md`; `9.2\CLAUDE.md` is now a stub that imports `Project_Notes/CLAUDE.md`, `9.2\Simulation_Issues_Log.md` a pointer. CLAUDE.md header updated (master location, still to be removed before publication). Not committed yet | Claude |
| 2026-12-08 | 4 | Slow aniso input writing: wrote `claude_tools/aniso_test/timing_input_write.py` (9.2) for review, NOT run. Throwaway DV-I clones A iso / B tensor on cord WM only (1 entity, 23k cells) / C full coverage (optional), timing importer load, UpdateAllMaterials, UpdateGrid, CreateVoxels (raw, no project save) and WriteInputFile (writes input only, no job). Decides whether the cost is per field (-> smaller/split field) or per entity/cell. Findings so far: old DV-I aniso input 180 MB, tensor stored per entity as voxel keys + 6 values (490,158 cells), HDF5 write itself ~20 s | Claude |
| 2026-12-08 | 4 | Cropped tensor-map test (Cole: maps covering only the tissue set up, even if 9.6 may not support it). Built offline `9.6/Anisotropic_Conductivities/Cropped_WM_Tensor_DV-I.npz`: v2 tensor of the cord WM on a 120x25x306 sub-grid (918k cells, 44 MB vs 15.5 GB). Wrote for review, NOT run: `claude_tools/aniso_test/cropped_map_test_cells.py` (sub-grid RectilinearGrid from DV-I's own axes; clones `TEST - WM cropped map` and, optional, `TEST - WM full map`; timed UpdateAllMaterials/UpdateGrid/CreateVoxels(raw, no save)/WriteInputFile, no job) and `check_cropped_input.py`. Found: input-file voxel keys are z-fastest (C-order) full-grid cell indices (old DV-I input: 23,391 WM keys, 100% match); checker verified on the old input | Claude |
| 2026-12-08 | 4 | Input-write measurement (tangent full sim, `cf6a8fff..._Input.h5`): file created 12:02:42, 51 MB at 12:47, still growing ~1 MB/min with Sim4Life using ~7 cores; i.e. the slow part happens WHILE the input file is written (correction to the earlier inference that the h5 write itself is quick - that held for the iso DH-C file only). Cropped-map test held until this write finishes | Claude |
| 2026-12-08 | 4 | Point-cloud tensor maps (Cole: maps that only cover the tissue being set up). Box-cropping does not help the nerves (one box ~85% of the grid; regional boxes 56-147 M cells each); only the cord WM box is small (44 MB). Built offline `build_pointcloud_tensor.py`: v2 tensor on unstructured hex grids, one hex per covered voxel: `PointCloud_Tensor_DV-I_Nerve.npz` (466,767 voxels, 59 MB) and `_WM.npz` (23,391, 3 MB) vs 15.5 GB. Wrote `pointcloud_setup_cell.py` for Cole to run (grid-axes check, UnstructuredGrid maps -> export `Anisotropic_Conductivity_DV-I_pointcloud_{Nerve,WM}.cache` -> import, clone `DV-I - Anisotropic Conductivity (tangent pointcloud)`, Nerve/WM each own map; not voxelized/run) and `check_pointcloud_input.py` (verifies all 490,158 voxels in the written input against v2; tested on the old input). Unknown: whether 9.6 maps unstructured-grid fields | Claude |
| 2026-12-08 | 4 | Ran `pointcloud_setup_cell.py` (Cole's go; first try failed harmlessly - SetCells needs an N x 8 array - fixed): grid axes match (m); maps built on UnstructuredGrid hex cells (Nerve 466,767 cells / 909,561 points, WM 23,391 / 36,897), exported to `Anisotropic_Conductivity_DV-I_pointcloud_{Nerve,WM}.cache` and re-imported; created `DV-I - Anisotropic Conductivity (tangent pointcloud)` (Nerve <- Nerve map, Brain (White Matter) <- WM map; materials + grid updated without error; GMRES) in 87 s. NOT voxelized/run, project not saved. Next: Cole voxelizes + writes input; Claude runs `check_pointcloud_input.py` on it. Lesson: the kernel stays responsive while the GUI writes an input file (I wrongly held the run) | Claude |
| 2026-12-08 | 4 | Point-cloud sim input write (Cole launched; `6ebb8846..._Input.h5`, created 13:40): console warns per entity "321,651,393 of 322,118,160 points outside the interpolation domain -> 0" with the Nerve map bbox as input grid. Inside = 466,767 = exactly the Nerve voxels, so the map is found where it is needed (values to be verified offline). Shows that Sim4Life interpolates the map onto ALL 322 M grid cells once PER ENTITY - the likely cause of the slow writes. Rates at 13:42: point-cloud ~0.8 MB/min, tangent full ~0.6-0.8 MB/min (both writing at the same time, so not a clean comparison) | Claude |
| 2026-12-08 | 4 | Set up `DM-C - Anisotropic Conductivity (tangent pointcloud)` (Cole: DM-C looks most out of place). Checked offline first: DM-C has DV-I's grid axes and the identical 490,158 tensor voxels (old DM-C vs DV-I aniso inputs), so the DV-I point-cloud caches apply unchanged; reused them via `claude_tools/aniso_test/pointcloud_clone_cell.py` (CONFIG at top, works for other configs after the same check). Not voxelized/run/saved. Memory 74 GB committed (two input writes running): input write for DM-C advised only after one finishes. Compare later: `compare_tangent.py --cfg DM-C --tangent-sim "DM-C - Anisotropic Conductivity (tangent pointcloud)"` | Claude |
| 2026-12-08 | 5 | Traced the √2 through the notebook (read only). The field is normalized so its terminal current is 0.1·√2 A (peak/RMS convention cancels: same linear solve), and NEURON uses AmplitudeP1 = 1, but nb#228 reports thresholds as factor × 100 mA, so reported mA are ~29% low. Ratios/rankings unaffected. Fix options (a) ×√2 on reporting, or (b) drop √2 in the multiplier (no re-solve needed), left to Cole. One point unverified: NEURON DataObject source amplitude handling. Details under Issue 5. |
| 2026-12-08 | 5 | Cole: thresholds should stay peak (1 ms rectangular pulse, amplitude 1). Backed up the notebook (`.backup_2026-12-08.ipynb`) and fixed reporting in nb#228/#648/#673/#245/#282/#318/#738 (`claude_tools/issue5/fix_issue5_notebook.py`): thresholds = factor × 141.4 mA peak; nb#318 is now peak throughout. Multipliers and sims unchanged. DV-I sample plot: every threshold ×1.414, ratios unchanged (`claude_tools/issue5/`). |
| 2026-12-08 | 5 | Converted `Activation_Threshold (mA)` to Titration_Factor × 141.4 mA (peak) in the Titration CSVs in `Simulation_Results/Publication_Results_Final` (Cole's request; `claude_tools/issue5/fix_issue5_titration_csvs.py`, only that column rewritten, checked against backups). All 21 done (DV-I after Cole closed it in Excel). Originals in `Publication_Results_Final/_backup_pre_issue5_2026-12-08/`. `.ipynb_checkpoints` copies not touched. Not yet copied to git (Cole reviews first). |
| 2026-12-08 | 5 | Saved the Sim4Life project as Cole asked, right after the tangent-full input write finished (stopped growing at 179 MB, 16:30; save took 122 s). Point-cloud input still writing (120 MB). |
| 2026-12-08 | 5 | Step 2 (Cole: all results as if the mistake had never been made): Titration_Factor × √2 in all 21 Titration CSVs, Normalization Factor ÷ √2, region-analysis drives ÷ √2 (dB − 3.01), propagation thresholds × √2, activating-function CSVs ÷ √2; notebook step 2 (`RMS_LEGACY_CORRECTION`) and nerve_region_analysis DH-C override. Project multipliers and NEURON results unchanged. Stale until rerun: frac_active + drive heatmaps. Animations/HTML labels are in the old unit (X mA shown = X·√2 mA peak), decision pending. Details under Issue 5. DV-I Titration CSV converted after Cole closed it in Excel (all 21 done). |
| 2026-12-08 | 5 | Copied the converted data (Titration CSVs, Current Normalization Data, activating-function CSVs) and updated code (notebook, `nerve_region_analysis.py`) into the repo and pushed (Cole's go). Re-render/relabel of animations + HTML deferred until Issue 4 is solved (Cole). |
