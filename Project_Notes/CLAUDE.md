# CLAUDE.md — Sim4Life tSCS visualization project

> **MASTER COPY = THIS FILE (Cole, 2026-12-08).** This file and
> `Project_Notes/Simulation_Issues_Log.md` in the publication repo
> (`Y:\60_Cole_Slatt\Kramer-Lab---Modelling-Sham-tcSCS`) are the only live
> copies, so they can be edited from several machines. `Sim4Life\9.2\CLAUDE.md`
> is a one-line stub that imports this file; `Sim4Life\9.2\Simulation_Issues_Log.md`
> is a pointer. Edit here, never in 9.2. Before editing on another machine, pull;
> commit when done (pushing needs Cole's approval).
>
> **TO REMOVE FROM GIT BEFORE PUBLICATION (Cole, 2026-12-03).** Both files are
> internal working documents, not publication files: before the repo goes public,
> move them out of the repo (`git rm --cached`, add to `.gitignore`, keep a copy
> elsewhere). Note that they stay in the git history unless that is rewritten.

Context for Claude Code sessions working in this folder
(`C:\Users\kramerlab\Documents\ZMT\Sim4Life\9.2`). Written 2026-11-26 from
the claude.ai chat that built most of the animation pipeline; updated
2026-12-01 with the depolarization-only / polarity work, reversed-config
extraction, offline HTML builds and the Sim4Life restart lessons (§5.6, §6.7,
§7.1, §9, §10, §12, §13); updated 2026-12-03 after all 9 depol pairs were
finished, with the activating-function CSV export, the master (all-config)
pages, the licence/second-instance lessons and the current status (§3, §4, §7.2,
§7.3, §9, §12, §13). It covers how things work and why.

Cole works from **two Claude accounts** (this Claude Code session and a Teams
account in the lab). Neither sees the other's chat, so **this file + the Issues
Log are the hand-off**: read both before acting, and record what you did in the
Issues Log change log before you stop. **Live status** (which simulations and animations are
done, open issues, ideas) is tracked in `Project_Notes/Simulation_Issues_Log.md`
in the repo (full path `Y:\60_Cole_Slatt\Kramer-Lab---Modelling-Sham-tcSCS\Project_Notes\Simulation_Issues_Log.md`); read
that too, and treat it as more current than this file for status.

Verified on the real machine unless marked *(unverified)*.

---

## 1. Project in one paragraph

Transcutaneous spinal cord stimulation (tSCS) modelling in Sim4Life 9.6 on
the Jeduk posable body model (IT'IS ViP). Each electrode **configuration**
(DV-U, DV-PU, DV-I, DV-PI, DM-C, DM-R, DO-I, DO-C, DH-C, plus "<config> -
Reversed" polarity variants) has:
1. an isotropic EMLF simulation;
2. an anisotropic EMLF simulation `"<config> - Anisotropic Conductivity"`,
   current-normalized through a **Voltage Multiplier**;
3. a NEURON titration `"NEURON - <config>"` (MRG fibres: soleus, dorsal and
   ventral roots, femoral; 10/15/20 µm), which produces a titration CSV and
   spike-initiation sites.

The visualization shows, for each config, the **|dE∥/ds| projection** (the
activating-function proxy) on the nerves, plus **hotspot spheres** at the
spike-initiation sites. These are animated over the stimulation current
0→500 mA, rendered from back and front, and stitched into a side-by-side MP4
and an interactive current-slider HTML page.

---

## 2. Environment

| Item | Value |
|---|---|
| Sim4Life | 9.6.0.22570; JupyterLab runs **inside** Sim4Life |
| Sim4Life Python | 3.11, `C:\Program Files\Sim4Life_9.6\Python\python.exe`. In the kernel, `sys.executable` = `Sim4Life.exe` and `sys.prefix` = `...\Sim4Life_9.6\Python` |
| System Python | 3.12, Microsoft Store install. This is where `jupyter`/`jupyter run`/`jupyter_client` come from on PATH. `jupyter console` is NOT installed |
| Main notebook | `9.2\SIM4LIFE_Guide_Notebook.ipynb` (~790 cells; backups `SIM4LIFE_Guide_Notebook.backup_<date>[b,c,...].ipynb`) |
| Kernel working dir | `...\ZMT\Sim4Life\9.0` (**not 9.2**). Code uses absolute paths, so relative paths resolve against 9.0 |
| Results root | `9.2\Simulation_Results\Publication_Results_Final\<config>\` (`RESULTS_ROOT`) |
| Sim4Life project | `C:\Users\kramerlab\Documents\sim4life9.0_projects\Electrode_Montage_Variations_Thatcher_v10_reloaded_Jeduk.smash` (+ `_Results`: UUID-named iSolve outputs, ~40 GB each for NEURON) |
| Git repo (publication) | `Y:\60_Cole_Slatt\Kramer-Lab---Modelling-Sham-tcSCS`. `Sham_Trial_Data` must never be read or committed (deny rules in `.claude/settings.local.json`). Layout (2026-12-03, see its README.md): `Code/` = guide notebook + `Functions/` (copies of 9.2\Functions) + `modules/` (copies of 9.0\modules); `Data/`, `Figures/`, `Animations/`. `.gitignore` keeps old folders and every notebook but `Code/SIM4LIFE_Guide_Notebook.ipynb` local. After changing a module or the notebook, re-copy it to `Code/` with `to_repo.cmd --overwrite` |
| MP4 export | `imageio` + `imageio-ffmpeg` installed in Sim4Life's Python (MP4s have been produced, so this works) |

The JupyterLab notebook is usually open with **autosave OFF**. After a
`.ipynb` is edited on disk, the user does **File → Reload Notebook from
Disk**. If they have unsaved edits, the reload discards them, so ask first.

---

## 3. Reaching the live Sim4Life kernel

There is **one** kernel, embedded in Sim4Life.exe, and it runs **one request
at a time**. Anything sent while a render runs waits until the render
finishes. Code that touches `s4l_v1`/XRenderer must run on that kernel's
main thread; there's no safe way to query the live scene in parallel.

- **Connection file:** `%APPDATA%\jupyter\runtime\kernel-<Sim4Life PID>.json`.
  The files named `kernel-v3...json` belong to VS Code's own kernels; ignore
  them.
- **Jupyter server:** Sim4Life runs a real Jupyter server:
  `python -m jupyterlab ... --ServerApp.kernel_manager_class=external_kernel_manager.ExternalIPythonKernelManager --port=51104 --ServerApp.token=<token>`.
  Its server-info file is not in the default runtime dir, so
  `jupyter server list` doesn't find it. The token is visible with
  `Get-CimInstance Win32_Process | ? CommandLine -match jupyter`. It's a
  secret and changes each Sim4Life start.

**Ways in:**
1. **`claude_tools\s4l.cmd <code.py | notebook.ipynb#N> [timeout_s]`**
   (preferred). It uses Sim4Life's Python + `jupyter_client` and finds the
   kernel by Sim4Life's PID. It runs the code via `get_ipython().run_cell`,
   captures output, and **refuses code containing `RunSimulation`**. `#N`
   is 0-based over ALL cells of the saved notebook.
2. `jupyter run --existing kernel-<pid>.json script.py` (tested; output in
   the terminal).
3. A VS Code notebook attached to the server: Select Kernel → Existing
   Jupyter Server → `http://127.0.0.1:51104/?token=...` → pick the
   **running** kernel (tested, works).
   - Never press Restart in VS Code.
   - Interrupt doesn't stop renders anyway.
   - Close the Variables panel during renders.
4. `vscode_queries\kernel_relay.py`: an inbox/outbox file relay written for
   the claude.ai chat. It's not needed when Claude Code runs locally.

**The kernel only exists after JupyterLab is opened from inside Sim4Life.**
A freshly started Sim4Life has no kernel; `s4l.cmd` then says "No kernel for a
running Sim4Life. Open JupyterLab from inside Sim4Life." That click (plus
switching to the Analysis tab) needs a person, or desktop control approved at
the machine (the approval card can't be accepted remotely).

**Scripts sent with `s4l.cmd`:**
- Write them with the Write tool (UTF-8, no BOM). PowerShell `Set-Content`
  adds a BOM and the kernel rejects it (`U+FEFF`). `-Encoding ascii` is OK.
- Kernel cwd is `...\Sim4Life\9.0`; restore it if a notebook cell changes it.
- Long jobs: run `s4l.cmd` in the background with a long timeout (e.g. 21600)
  and pipe through `Select-String` for the status lines.
- Reusable kernel scripts from 2026-11-26 are in `claude_tools\depol\` (see §13).

**Restarting Sim4Life (learned 2026-11-27):**
- Save first with `claude_tools\depol\q_save.py` (`s4l_v1.document.Save()`,
  100-180 s, the GUI freezes meanwhile). Needs `q_save_check.py` run once to
  define `_sv_doc`.
- Close gracefully: `(Get-Process Sim4Life).CloseMainWindow()`. A bloated
  session took **~20 min** to exit; wait with `Wait-Process`.
- **Local solver runs die with Sim4Life.** `AresApplication.exe` (the job
  manager) and `iSolve.exe` are child processes of `Sim4Life.exe` and exit with
  it; NEURON - DV-PU - Reversed was lost this way at ~444/1248 groups. **Remote
  (server) runs survive** and download their results later. Check
  `Get-Process iSolve` / the `_Results` folder before any restart.
- Reopen: `Start-Process "C:\Program Files\Sim4Life_9.6\Sim4Life.exe" '"<path>.smash"'`
  loads the project (~3 min, ~16 GB, ~3.5 M handles at load).
- After a restart: open JupyterLab, Analysis tab, then reload (§13).
- **Check for a second instance** (`Get-Process Sim4Life`): on 2026-12-03 two
  Sim4Life processes had the same project open (both started 14:16). Only one
  has the kernel (`kernel-<PID>.json`); work only in that one, and have the
  other closed **without saving** (two instances saving overwrite each other;
  each also costs ~17 GB).
- **Unsaved work is lost at a restart:** the DV-PI depol layers (built after
  the last save on 12-02) were gone after the 12-03 restart. Save after building
  layers/spheres if they must persist in the project.

**Memory watch (standing rule, Cole 2026-12-01): always keep an eye on
Sim4Life's memory.** Long working sessions keep growing Sim4Life's memory and
handle count. Past a point the display freezes and the risk of a crash rises,
which can lose unsaved work and kill local solver runs (§3 restart notes).
We don't let it get there.
- **When to check:** at the start of every session, before every render or other
  heavy kernel job (extraction, projection builds, page builds in-kernel), and
  every hour or so during long work. Command:
  `Get-Process Sim4Life | Select Id,@{n='WS_GB';e={[math]::Round($_.WorkingSet64/1GB,1)}},HandleCount`
  plus free system RAM: `(Get-CimInstance Win32_OperatingSystem).FreePhysicalMemory/1MB` (GB).
- **Report it** to Cole in the status update (WS GB, handles, free RAM).
- **Use committed memory, not only the working set:** Windows can trim
  Sim4Life's working set (seen 2026-12-02: 57 → 9.5 GB in a minute when another
  program needed RAM) while its committed memory stays ~77 GB. Read
  `[math]::Round($_.PrivateMemorySize64/1GB,1)` too and judge the thresholds on
  that. A depol layer build adds ~15–25 GB committed.
- **Thresholds (128 GB machine):**
  - fresh ≈ 16 GB / 3.5 M handles: fine;
  - **≥ ~50 GB or ≥ ~6 M handles, or free RAM < ~25 GB: warn Cole** and suggest
    a save + restart at the next safe point (no new long render first);
  - **≥ ~70 GB or ≥ ~7.5 M handles, or free RAM < ~10 GB: stop starting new
    work** and recommend restarting now (after a save, and only once no local
    solver run is active).
- **Past trouble:** the display froze at ~8 M handles / 73 GB (11-25) and at
  8.3 M handles / 103 GB (11-26, 4 GB free). About 4 configs × 2 polarities of
  `depol` renders fit in a fresh session. Restart between batches rather than
  pushing on.
- Never restart Sim4Life yourself without Cole's OK; just flag it early.

**Disk watch (standing rule, Cole 2026-12-01): check free space on C: before
any new simulation.** Each NEURON result (`<uuid>_Output.h5` in the `.smash_Results`
folder on C:) is **35–40 GB**. Remote runs download into the same folder; local
runs also write per-group files to `%TEMP%` (C:) while running. A full disk
mid-run or mid-download loses the run, and a full C: can also crash Sim4Life or
break a project save.
- **When to check:** at session start (with the memory check), and **always
  before a simulation is launched or relaunched** (local or remote). Command:
  `Get-PSDrive C | Select @{n='FreeGB';e={[math]::Round($_.Free/1GB,0)}}`.
- **Rule:** free space on C: must be ≥ **40 GB × number of sims to be run + ~60 GB
  margin** (saves, temp files, pagefile). If not, say so before any launch and
  don't start the sim until space is freed.
- **Warn** Cole whenever C: drops below ~150 GB free.
- **Freeing space:** extracted outputs (CSV + spike table + spheres done) could be
  archived off C: (e.g. to D: or the Y: share); see the Issues Log disk note.
  Never delete or move result files without Cole's explicit OK.
- **Archive:** `D:\Simulation Project Files\Electrode_Montage_Variations_Thatcher_v10_reloaded_Jeduk.smash_Results`.
  **Ask Cole before every interaction with D:** (even listing), do only the
  exact operation agreed, never delete there. Workflow: copy (robocopy, no
  overwrite) → verify size + SHA-256 → ask Cole → remove only the large
  `_Output.h5` originals from C: (keep inputs/logs).
- **Status 2026-12-01:** the 6 extracted Reversed outputs (DV-I, DV-U, DM-R,
  DO-I, DH-C, DV-PI) archived to D: and their `_Output.h5` removed from C:.
  C: 395 GB free of 1906. Those sims now show no results in Sim4Life; copy the
  `_Output.h5` back from D: before re-extracting one.
- **Status 2026-12-03:** C: 260 GB free. The DO-C - Reversed and DV-PU -
  Reversed outputs (~37 GB each, extracted) are still on C: (Issues Log T20,
  optional archive).

**Rules for code sent to the kernel:**
- It shares the notebook's global namespace. Prefix scratch variables
  (`_q_`, `_kr_`) and don't clobber `MASTER_ANIMATION`, `BACK_VIEW` etc.
- Read-only queries are fine at any time the kernel is idle.
- **Ask before** anything that changes the scene, creates/deletes
  algorithms or entities, saves the project, or starts a simulation.
- **Never send code while a render or batch is running.** It queues behind
  it, and a timeout on our side doesn't cancel it: it runs later. Check
  first: look at the newest frame times in the render folders, or ask.
- **Stay on the Analysis tab** in Sim4Life for anything touching projection
  viewers or the current. The Analysis tree
  (`XCoreUI.GetUIApp().MainFrame.Explorer.explorer.content.PostProTree.tree`)
  only exists while that tab is active. Otherwise:
  `AttributeError: ... no attribute or child ... named 'PostProTree'`.

---

## 4. Code layout: `Functions\*.py` is the source of truth

The visualization code was moved out of the notebook into modules. Edit the
`.py` files, not the old notebook cells. Back up a module before a
non-trivial change (existing convention: `<file>.bak_before_<change>`).

| Module | Contents |
|---|---|
| `hotspot_marking.py` | Threshold-coded hotspot spheres: `create_threshold_hotspots`, `find_titration_csv`, `build_threshold_lookup`, `recolor/resize_hotspot_spheres`, `set_hotspot_palette`, `HOTSPOT_PALETTES` (default `lime_purple`), `set_hotspot_visibility/selection` |
| `surface_projection.py` | dE/ds projection: `create_deds_projection`, `calculate_trajectory_deds`, `create_surface_projection_field`, `set_projection_display_settings`, `ensure_trajectory_line_radius`, `set_all_trajectory_line_radius`. Also contains an OLDER `set_projection_scale` (see load order) |
| `current_slider.py` | Current control: `set_stimulation_current`, `set_projection_scale(sim, scale, force)` (authoritative), `prepare_projection_animation(sim, rebuild_cache)`, `clear_projection_animation_cache`, `_select_tree_item_fast`, `get_analysis_tree`, `em_base_config`, `default_projection_name`, slider widget |
| `animation_capture.py` | Render engine: `render_animation`, `plan_frames`, cameras (`CameraRig`, `resolve_view`, `build_view_track`, `capture_gui_view`, `load_saved_view`, `show_saved_view`), `prepare_render_scene`, `scene_report`, electrode helpers, `ShroudControl`, `hide_default_scalar_bars`, `frame_file_name`/`parse_frame_name`, STOP handling, `RenderCheckFailed`/`RenderStopped` |
| `view_tester.py` | `test_view`, `compare_views`, `check_stages` (`DEFAULT_STAGES`), `scene_state` |
| `animation_stitch.py` | `make_animation_gif/mp4`, `make_side_by_side`, `make_contact_sheet`, `make_interactive_html`, colour-bar + sphere-legend overlays, `RAMP_SPEED`, `LABEL_SCENES`, `INTERACTIVE_SCENES` |
| `run_visualization.py` | `run_visualization` (master), `visualization_preflight`, `build_config_hotspots`, `build_config_projection`, `collect_projection_trajectories`, `make_config_animation`, `_check_render_ready` |
| `batch_render.py` | `run_batch(configs, ...)`: unattended multi-config render → QC → MP4 → HTML, with time limits and logs |
| `titration_extractor.py` | `tit_extract(sim_name)` (used by `node_rename`), `titration_config_name(sim_name)`, `create_spike_sites(sim_name)` (makes the spike-site point group from code, §10). CRLF line endings |
| `drg_locator.py` | DRG localization along a fibre (no DRG mesh in the model; meshes are protected): `nerve_profile` (inscribed radius via signed `GetTriangleMeshPointDistance`), `find_drg`, `mark_drg_point` (group `DRG_Centers`), `save_profile`, `snapshot_drg` (isolated view; restores visibility, viewers and camera). Output `Publication_Results_Final/DRG_Localization/`. Started 2026-12-01 |
| `tools/build_html_offline.py` | Builds interactive pages outside Sim4Life (no kernel): `<config> [time_budget_s] [--anim NAME] [--out path] [--polarity "<cfg> - Reversed"] [--title T] [--compact]`. Run with Sim4Life's Python: `"C:\Program Files\Sim4Life_9.6\Python\python.exe" -I ...` |
| `tools/build_master_html.py` | Master all-config pages from the 18 finished per-config polarity pages (no kernel, no re-encoding): `[full\|compact\|both] [--out DIR]` (§7.2). Written 2026-12-03 |
| `nerve_region_analysis.py` | OFFLINE analysis from the result files (no kernel): reads the EMLF potential from `<uuid>_Output.h5` (ZFP-compressed; decoded via Sim4Life's `Xhdf5.dll` + `h5zfp.dll` in a subprocess), `node_profiles(cfg, diameter_um)` = discrete activating function at every node of the 263 paths, region metrics, propagation classes, REZ/cut-end handling. Path geometry in `_Region_Analysis/path_geometry.csv`. Written 2026-12-01 by another Claude session (plan: `nerve_region_analysis_PLAN.md`; Issue 6) |

`animation_stitch.py` also has `make_polarity_html(variants, views, ...)` and
`_complete_render_dirs`; `run_visualization.py` has `launch_offline_html(config,
anim_name="master", polarity=None, title=None)` (§7.1).

**Editing modules:** some files are LF, some CRLF (`titration_extractor.py`).
Use the Edit tool or byte-level replacements; a Python text-mode rewrite turned
LF files into CRLF once. Never put a literal newline inside a `print("...")`
when scripting an edit.

**Loading in the notebook:** run the cell **"VISUALIZATION STARTUP"**
(around cell 479, just before `### Visualization Master Function`). It
`importlib.reload`s the modules in dependency order and star-imports them.
Re-run it after any `.py` change.

- **Load order matters:** `surface_projection` must load **before**
  `current_slider`. Both define `set_projection_scale`; only
  `current_slider`'s has the `force` arg and no 0–1 cap.
- `_check_render_ready()` refuses to render if the old version is active.
- **Don't run the old "Create Surface Projections (New)" cell after the
  startup cell** (same overwrite), or the obsolete `OPTIMIZED PROJECTION
  ANIMATION` cell (old 0–1 scale cap).

The notebook cells **"Animation: Capture Functions"**, **"View Tester"**,
**"Stitch Frames"** and **"Current Slider: Function Definitions"** are
*older inline copies*. Don't run them over the module versions.

**Still needed from the notebook:**
- **"Animation: Master Script"** (around cell 471), for `MASTER_ANIMATION`,
  `BACK_VIEW`, `FRONT_VIEW`, `CLOSE_UP`. The modules read these from the
  notebook namespace via `nb_var()`.
- The `electrode_combinations` cell (EMLF Setup → Defining Electrode
  Combinations), plus any additions such as Reversed configs.

**Notebook map (relevant parts):**
- `Site of Spike Initiation Analysis` → `Rename nodes` (~433), `Exporting
  Spike Initiation Locations` (~438), `Marking Initiation Hotspots` → `New
  code for hotspot marking` (~447).
- `## Visualization` (~454):
  - `Create Surface Projections (New)` (~455)
  - `GIF Creation/Animation code` (~459) → Current Slider, Transparency
    Fade, Capture Functions, View Tester, Master Script (~470), Stitch Frames
  - `Diagnostics`
  - `### Visualization Master Function` (~480) → startup cell (~479), master
    function (~481), `#### Example Calls` (~482/483), `#### Batch:
    Remaining Animations` (~485/486)
- `New Simulation Template Creation` → `Build Critical Nerves List` (~717):
  the trajectory selection reproduced in `collect_projection_trajectories()`.

Cell numbers drift. Find cells by their markdown heading.

---

## 5. The physics/display pipeline

### 5.1 Current normalization (the core invariant)
- Projection **scale = current_mA / 100** (`PROJECTION_REFERENCE_CURRENT_MA
  = 100`): scale 1.0 = 100 mA, 5.0 = 500 mA. Not capped at 1. Not negative.
- A hotspot sphere is **visible iff MeanThreshold ≤ current_mA**.
- `set_stimulation_current(sim_name, current_mA, diameter_um, ...)` drives
  both from one physical current.

### 5.2 dE∥/ds projection (`create_deds_projection`)

**Multiplier chain:** `Voltage Multiplier - <EM sim>` (current
normalization) → its Factor is copied into `E-field Multiplier - <EM sim>`.
Then E∥ along each trajectory → Savitzky-Golay smoothing → |dE∥/ds|. The
result is projected onto:
- the **surface** entity `Grid_filter_ents` (the notebook variable is
  confusingly named `Grid_filter_nerves`), within 5 mm;
- the nerve **trajectories** themselves.

**Persistent algorithms per EM sim:**
`DEDSPROJ::<EM sim>::SURFACE::{BASE,SCALE,VIEWER}` and
`DEDSPROJ::<EM sim>::TRAJECTORIES::{BASE,SCALE,VIEWER}`.
- `SCALE` is a Multiplier whose Factor = current/100. Animation only changes
  this factor; the data aren't recomputed.

**Parameters used:**
- `centerline_max_edge_m` 0.001, `smoothing_length_m` 0.005,
  `smoothing_polyorder` 3, `max_projection_distance_m` 0.005.
- Display: dB, `scalar_range` (−40, 0), `decibel_reference` 1e4 V/m²,
  `decibel_scale` 20.
- Trajectory **Line Radius 0.5** (default `DEFAULT_TRAJECTORY_LINE_RADIUS`;
  older builds used 0.3; `run_visualization` checks/fixes it via
  `ensure_trajectory_line_radius`).

**Trajectories:** `collect_projection_trajectories()`, 263 trajectories for
the current builds.

**Reversed configs** reuse the original config's EM sim and projection:
`em_base_config("DM-C - Reversed")` → `"DM-C"`, so the projection is
`DEDSPROJ::DM-C - Anisotropic Conductivity::...`. The NEURON sim, titration
CSV, hotspots and output folder stay `"DM-C - Reversed"`. Reversal is
implemented as a **negated Voltage Multiplier**
(`Voltage Multiplier - <cfg> - Reversed - Anisotropic Conductivity`).
|dE/ds| is identical in both polarities; only activation differs.

### 5.3 The redraw trick (critical)
Sim4Life viewers **don't redraw when their input data/multiplier changes**
unless their **Analysis-tree item is selected**, and it must be a *real*
selection change.

`current_slider._select_tree_item_fast(tree, item, parent)` selects the
parent and then the viewer. `_set_projection_scale_fast` does this for the
SURFACE then TRAJECTORIES viewers after updating both multipliers.
`prepare_projection_animation(sim)` caches the multipliers, viewers and
TreeItems. Use `rebuild_cache=True` after rebuilding a projection or if the
display looks frozen.

This was re-discovered for the signed-dE/ds test (2026-11-26). Any new
layer needs the same select-to-redraw step.

### 5.4 Hotspot spheres (`create_threshold_hotspots`)

**Inputs:**
- the titration CSV `Publication_Results_Final/<config>/Titration - <config>*.csv`
  (`find_titration_csv`);
- the spike-site point group `Titration_SitesOfSpikeInitiation_NEURON - <config>`.
  Points must be renamed by `node_rename(sim_name)` to
  `<config>_<NeuronName>_<First_Spike_Loc>` if they're still `node[...]`.

**Spheres:**
- Sites are clustered within 15 mm.
- Radius is 5–15 mm, ∝ √(count) × 2.
- Colour is on a **log scale 5–500 mA** (palette `lime_purple`: lime =
  low threshold → purple = high).

**Name format (parsed by `parse_hotspot_name`):**
`DV-U Hotspot D15 001 MeanThreshold=20.91mA N=91`.
- Reused if they already exist (`reuse_existing=True`).
- No delete function exists.

**Why some spike nodes have no sphere** (asked 2026-11-26): spheres are
15 µm only (diameter filter); names must match the CSV exactly; a sphere is
shown only once its *mean* threshold ≤ current, so low-threshold members of a
high-mean cluster stay hidden; clustering is greedy from a seed (15 mm), so a
nearby node can be absorbed into a cluster centred elsewhere; one large
cluster can swallow several sites; and spheres can be hidden behind others.
An audit script (`claude_tools\depol\q_hotspot_audit.py`) was written but
not run.

### 5.5 MRG node spacing (side finding)
- **MRG/NEURON table:** 10 µm → 1150 µm, 15 → 1450, 16 → 1500 (20 µm isn't
  defined in the classic table).
- **Sim4Life uses something else:** `fiber_max_nodes.csv` shows node counts
  in ratio 10:15:20 µm = 1 : 1.362 : 1.619, with sensory equal to motor.
- **Absolute spacing (from the Sim4Life Sensory MRG GUI, 2026-12-01):**
  10 µm → 1087.3 µm, 15 → 1480.31, 20 → 1759.16 (matches the ratio above).
  Full geometry in `Publication_Results_Final/MRG_Fiber_Geometry.csv`.
  Motor MRG not read off yet (assumed equal, as the node counts are).
- **Checked 2026-12-01 on all 1248 fibres:** `Max_Node` in `fiber_max_nodes.csv`
  is the highest 0-based index (spikes occur at node[Max_Node], never above),
  so n = Max_Node + 1 nodes and `Max_Node = floor(spline length / spacing)`
  exactly, sensory and motor alike. Length = (n − 1) × spacing + a leftover of
  0–1 spacing (median ~0.5). Spline lengths from `XCoreModeling.MeasureLength`.

### 5.6 Depolarization-only projections ("depol", Normal / Reversed)

Built 2026-11-26 (Issues Log "Test 2"), after the signed-dE/ds test was judged
too busy. These are now the projections used for the polarity work.

- **Layers** (standard DEDSPROJ layout, so `set_projection_scale`,
  `prepare_render_scene(..., projection_name=...)` and the tree-select redraw
  all work unchanged):
  `DEDSPROJ::<cfg> - Depol Normal::{SURFACE,TRAJECTORIES}::{BASE,SCALE,VIEWER}`
  and `DEDSPROJ::<cfg> - Depol Reversed::...`.
- **Built for all 9 configs.** In the saved project: DV-I, DM-R, DM-C, DV-U,
  DO-I, DH-C, DO-C, DV-PU. **DV-PI's layers are not in the project** (built
  12-02 after the last save, lost at the 12-03 restart); its renders and pages
  are complete, so rebuild (`build_depol_pair("DV-PI")`, ~2 min) only if needed.
- **Data:** same trajectories, E-field multiplier, 1 mm edges, 5 mm
  Savitzky-Golay of E∥ and 5 mm surface projection as §5.2, then a Gaussian
  smoothing of dE∥/ds along each fibre (σ 2.5 mm). Value = max(f, 0), with
  f = −dE∥/ds (Normal) or +dE∥/ds (Reversed; the reversed Voltage Multiplier is
  the exact negative). f ≤ 0 → 1e-12 V/m², i.e. below the scale → **grey**.
- **Display:** dB −40…0, ref 1e4 V/m², palette of the |dE/ds| viewer with a
  grey bottom anchor; line radius 0.5. σ 2.5 mm keeps a median ~46% of each
  fibre's sharpest peak (≈ −7 dB), so colours are dimmer than |dE/ds|.
- **Built by** `build_depol_pair(base)` in `claude_tools\depol\depol_pipeline.py`
  (skips if the layers exist; body copied from `depol_build_DM-R.py`).
- The old test layers `DEDSSIGN::DV-I::...` are still in the project (hidden)
  and can be deleted.

### 5.7 Electrode colours by role

- **Cathode = sky blue (0, 0.753, 1), anode = crimson (0.753, 0, 0.125)**, in
  Normal polarity, electrode + its gel. In Reversed renders the colours follow
  the *role*, so the pads swap colours. (Cole's choice; the reasoning is in
  `Stimulation Electrophysiology.md`.)
- `set_role_colours(base, reversed_)` with `ROLE_PADS` (normal-polarity
  cathode/anode pads per config) in `depol_pipeline.py`. `render_depol_pair`
  sets them per polarity and restores Normal at the end. `ROLE_PADS` now covers
  all 9 configs (DO-C, DV-PI added 12-02, DV-PU 12-03; each read from
  `electrode_combinations` in the kernel; backups `.bak_before_<cfg>`).
- XCore colours: no `.R`; build with `type(ent.Color)(r, g, b, a)`.
- Electrode/gel transparency **0.45** (`ELECTRODE_TRANSPARENCY`, notebook cell
  "run_visualization" and `depol_pipeline.py`).

---

## 6. Animation engine

### 6.1 The script ("Animation: Master Script" cell)
```python
CLOSE_UP   = {"camera": "check_cam", "pan": (0, 0, 50)}
BACK_VIEW  = [("zoom_in", "POST"), ("zoom_in:end", CLOSE_UP, "ease_in_out")]
FRONT_VIEW = [("zoom_in", "ANT"),  ("zoom_in:end", dict(CLOSE_UP, facing="ANT"), "ease_in_out")]
```

**`MASTER_ANIMATION` (template; config DV-U, 15 µm):**
- **Identity:** name `"master"`.
- **Entities:** `body_entity`/`zoom_entity` `"Jeduk_33y_m_v4.1b01_posable"`,
  `shroud_entity` `"shroud block"`.
- **Output:** fps 24, 2048×2048, `settle_s` 0.05,
  `hide_default_scalar_bar` True.
- **Initial state:** body opaque, 0 mA, shroud hidden,
  `select_shroud_hotspots: True`. Shroud + this config's spheres are
  selected from frame 0, because switching selection mid-animation looked
  abrupt.

**Notes:**
- The top-level `"shroud_transparency"` is currently **0.8**, while the
  `zoom_in` scene animates **0.0 → 0.9**. The scene value is what renders
  end up with. The 0.8 looks like a stale leftover; check before relying on
  it.
- **Transparency convention:** `1.0` = opaque, `0.0` = invisible.

| Scene | Frames | What happens |
|---|---|---|
| `full_body` | 2 s = 48 | opaque body, wide view |
| `fade_body` | 3 s = 72 | body Transparency 1→0, ease_in_out |
| `zoom_in` | 3 s = 72 | camera wide → close-up; shroud shown, 0→0.9 |
| `pause_at_0mA` | 1 s = 24 | hold |
| `ramp_0_100` | 100 | `step_mA` 1: exactly 1…100 mA |
| `ramp_100_500` | 400 | 101…500 mA |
| `hold_500mA` | 2 s = 48 | hold |

Total **764 frames per view**, frame indices f00000–f00763 (100 mA = f00315,
500 mA = f00715). A full view takes ~20–60 min depending on session state;
identical consecutive frames are copied, not re-rendered.

**Scene keys:**
- `duration_s` *or* `step_mA` (+ `frames_per_step`), plus `easing`
  (`linear`/`ease_in_out`/`ease_in`/`ease_out`).
- Animated `(start, end)`: `body_transparency`, `current_mA`,
  `shroud_transparency`.
- Set from that scene on: `shroud_visible`, `select_shroud_hotspots`.
- Anything not mentioned carries over.

**Per-config copies:** `make_config_animation(config, d, ...)` deep-copies
the template and swaps in the config and EM sim.
- A non-template diameter → name `master-D<d>`.
- `show_hotspots=False` → `master-nospheres`.
- `electrode_transparency` (Sim4Life Transparency is an opacity: 1 = opaque … 0 = invisible; currently 0.45) is applied to this
  config's electrodes + gels.

### 6.2 Views
`view=` accepts:
- a preset `"POST" "ANT" "LATR" "LATL" "SUP"`;
- a direction `(x,y,z)`;
- a saved camera name;
- a dict `{"camera", "zoom", "pan", "facing", "tag"}`;
- `None` (keep the GUI camera);
- keyframes `[(time, view[, easing]), ...]`, where time is seconds, a scene
  name, `"scene:end"` (or `"scene:mid"` in the tester).

**How views are applied:**
- Presets use `SetViewDirection` + `ZoomToEntity`.
- Saved cameras and moves use `CameraRig` → `XRenderer.RestoreCamera`, with
  `InterpolateCameras` (1001 steps).

**Axes:** +x points out of the body's front. `POST` looks along
(1, 1e-5, 0), i.e. from behind (confirmed). `ANT` = (−1, 1e-5, 0). Which
side LATR/LATL is remains *(unverified)*.

**Saved cameras** are XML in
`Publication_Results_Final\Animation_Cameras\<name>.xml`, shared by all
configs.
- `check_cam`: orbit centre ≈ (129.7, 247.8, 1012.5) mm, distance 631.7,
  **orthographic**.
- `capture_gui_view("name")` saves the GUI framing.

**View folder labels:** `POSTtocheckcamP` (back) and `ANTtocheckcamPANT`
(front).

### 6.3 `render_animation(animation, view=SCRIPT_VIEW, ...)`

**Main arguments:**
- `overwrite`, `dry_run`.
- Preview options `only_scenes`, `frame_step`, `max_frames`, `sample_fps`
  write into `<view>_preview`.
- `patch=True` + `only_scenes` re-renders whole scenes inside an existing
  full render. It needs `manifest.csv` and compares an untouched neighbour
  frame to catch drift.
- `subset`.

**There is no resume:** a partial render has no manifest, so `overwrite=True`
restarts the view from frame 0.

**Pre-render checks (`verify=True`, default):**
- `prepare_render_scene` + `_verify_render_state`. It checks: only this
  config's hotspot spheres shown (and only those at or below the current);
  shroud; this config's electrodes shown + selected, the others hidden;
  only this config's DEDSPROJ viewers drawn; body transparency; camera
  reproducible.
- If something is wrong, it fixes once, re-checks, then raises
  `RenderCheckFailed` (`verify="warn"` renders anyway).
- **Projection-responds-to-current check:** snapshots at ~100 mA vs 500 mA
  (frames f00315/f00715) must differ by `projection_min_change` (default
  **0.25**, mean abs grey difference at 384²). The front view behind the
  0.9 shroud can legitimately fall just under the threshold (DH-C front:
  0.248, a false alarm). For the front, use `projection_min_change=0.15`
  after eyeballing the `_probes\_projcheck_*.png` snapshots. Back views are
  typically ~1.7–2.0; a frozen display is ~0.0–0.1.

**Warm-ups** (`warmup`, 8 probes / ≥ 12 s):
- **Why:** the first ~4 captures after the body goes from opaque to
  see-through come out with the body missing. This was reproducible.
- **When they run:** at the start, and whenever the body regime
  (opaque/see-through/invisible), shroud visibility or selection changes.
- **How:** small probe screenshots are taken until they stop changing.

**Default scale bar:** hidden with `viewer.Visualization.ScalarBarVisible =
False` + `viewer.UpdateAttributes()`, read back, and re-hidden every frame
if it turns on. A larger copy is overlaid at stitch time instead.

**Screenshots:**
- `renderer.SaveScreenCapture(w,h,folder,prefix,...)` appends `-001`
  (incrementing if the file exists), so the code captures with a unique
  prefix and renames the result.
- `XRenderer.RenderToImage(w,h,file,alpha)` writes an exact path (unused).

**Stopping:** Jupyter interrupt/restart does **not** stop a render (the
kernel is embedded). Instead:
- Create an empty file named `STOP` (any case, `STOP.txt` OK) in the render
  folder `Animations\<name>\<view>\` or in `<config>\Animations\`. The
  render stops after the current frame and keeps its frames. A leftover STOP
  is removed at the start of the next run.
- For batches: `STOP_BATCH` in `Publication_Results_Final`.

### 6.4 Output layout and names
```
<config>\Animations\<name>\<view label>\frames\*.png
<config>\Animations\<name>\<view label>\manifest.csv     (written only when a view finishes)
<config>\Animations\<name>\<view label>\colorbar.json    (range/reference read from the viewer)
<config>\Animations\<name>\<view label>\_probes\         (warm-up / QC snapshots)
<config>\Animations\<name>\<view label>_preview\...
<config>\Animations\<name>\_view_tests\...
<config>\Animations\master-nospheres\...                (0-500 mA sweep without spheres, for the HTML toggle)
<config>\Animations\master\<config>_master_POSTtocheckcamP_vs_ANTtocheckcamPANT.mp4 / _interactive.html (+ _interactive_cache)
```

**Folders:** created only if missing; the config folder must already exist.

**Frame names** (`"p"` = decimal point; `parse_frame_name()` decodes them):
`DH-C_master_f00315_checkcamPANT_D15_ramp-0-100_I0100p00mA_T0p0000.png`
= config, animation, frame, camera tag, diameter, scene, current, body
transparency.

**Manifest:** one row per frame: scene, time, view progress, transparency,
current, projection scale, shroud, selection, copied flag, and the camera
(distance, viewpoint xyz, direction). The camera columns let patches check
camera drift.

### 6.5 View Tester
- `test_view(anim, view=..., at="pause_at_0mA")` takes one snapshot after a
  warm-up and prints the camera plus the read-back state.
- `compare_views(...)` produces a contact sheet.
- **`check_stages(anim, view=...)`** is the pre-flight check. It snapshots
  the stages `full_body, zoom_in:mid, zoom_in:end, pause_at_0mA, ramp_0_100,
  ramp_0_100:end, hold_500mA` and flags selection / default-bar problems.
- `scene_state(anim)` is a read-only report.
- **`check_stages` and `test_view` do NOT prepare the scene.** Call
  `prepare_render_scene(cfg, projection_name=..., diameter_um=15)` first, or
  the sheet shows leftover layers/spheres and can look "frozen".
- `test_view` overwrites one fixed filename: copy each snapshot aside before
  the next call.

### 6.6 Depol renders (animation `depol`, 2026-11-26)

Driven by `render_depol_pair(base)` in `claude_tools\depol\depol_pipeline.py`
(loaded into the kernel with `s4l.cmd`). For `base` and `"<base> - Reversed"`:
1. `set_role_colours`, `scalar_bars_off()` (turns off every viewer's bar,
   including unrelated slice/MIP/vector/surface viewers; 19 strays were found),
   `hide_spheres_and_sites()` (all hotspot spheres and every
   `Titration_SitesOfSpikeInitiation_*` group and point hidden).
2. `prepare_render_scene(cfg, projection_name="<base> - Depol Normal|Reversed")`.
3. `run_visualization(cfg, 15, hotspots=False, projection=False, check=False,
   render=True, stitch=False, html="offline", overwrite=False, line_radius=0.5,
   electrode_transparency=0.45, sphere_free=True, projection_min_change=0.15,
   em_simulation=<depol projection name>, template=DEPOL_ANIMATION)`.
4. At the end: Normal colours restored, then
   `launch_offline_html(base, "depol", polarity=f"{base} - Reversed")`.

- `DEPOL_ANIMATION` = deep copy of `MASTER_ANIMATION` named `"depol"` (same
  scenes, cameras, 764 frames per view; the sphere-free sweep
  `depol-nospheres` has 572).
- Outputs: `<cfg>/Animations/depol/` and `<cfg> - Reversed/Animations/depol/`
  (+ `depol-nospheres`). The `master` renders are never touched
  (Cole: **do not overwrite the old renders**). No MP4 for depol (not asked for yet).
- Log: `_batch_logs\depol_<base>_polarity_<time>.log`.
- Setup/check helpers: `setup_depol_pair(base)` = build + `check_depol_pair`
  (contact sheet `checks\check_<base>_depol.png`).
- One config pair takes ~70 min (both polarities, 8 views).
- `overwrite=False`: a view with frames already in `frames\` raises
  `FileExistsError`. Folders holding only `_probes` are fine.

---

## 7. Stitching (`animation_stitch.py`)

**Speed profile** (`RAMP_SPEED`):
```python
RAMP_SPEED = {"scenes": ["ramp_0_100", "ramp_100_500"],
              "segments": [(0, 50, 0.30), (50, 100, 0.60), (100, 500, 10/3)]}
```
- 0–50 mA plays slowed (~7 s), 50–100 ~3.5 s, 100–500 = 5 s. Everything
  else plays in real time.
- Slowed parts cross-fade between frames (`smooth_slowmo`).
- `end_hold_s=1.5` sets the final hold. The hold is a stitch-time setting;
  no re-render is needed.

**Labels:**
- Text height 0.032 × frame height.
- Current: bottom-left (shown during `LABEL_SCENES` = pause, ramps, hold).
- "Config: X" and "Diameter: 15 µm": stacked bottom-right (on the last
  panel).
- Back/Front titles: top-right. SAMPLE: top-centre.

**Overlays:**
- **|dE∥/ds| colour bar, top-left:** 30 stops sampled from Sim4Life's
  default bar (black −40 dB → white 0 dB). Title `|dE_parallel/ds|`, units
  `dB(1e+4 V/m²)`. The range comes from `colorbar.json`.
- **Hotspot-threshold legend** (mA, log scale, ticks 5…500).

**GIFs:** one **shared palette** built from ~40 sample frames, **no
dithering**. Per-frame palettes made the static bar, labels and spheres
shimmer; the shared palette took changing bar pixels from 3,800–8,200 per
frame to 0. MP4 is now the main format.

**Side-by-side:** `make_side_by_side(anim, [BACK_VIEW, FRONT_VIEW],
titles=["Back","Front"], fmt="mp4")`. The MP4 is 4104×2048, 24 fps, ~618
output frames.

**Interactive HTML:** `make_interactive_html(anim, [BACK_VIEW, FRONT_VIEW],
...)`
- A current slider with 501 steps × 2 views, frames embedded as data URIs,
  cropped around the camera axis.
- A "Hotspot spheres" switch, using the `master-nospheres` renders.
- It keeps an `_interactive_cache` that re-encodes only changed frames (by
  mtime).
- Files are **89–111 MB**. GitHub's limit is 100 MiB, so several are over.

### 7.1 Polarity pages and offline builds

**Never build pages inside the kernel** (the GUI is unusable for 4–8 min per
page). Build them with `tools/build_html_offline.py` (Sim4Life's Python,
`-I`, MagicMock stand-ins for Sim4Life-only modules); `run_visualization`
(`html="offline"`, the default) and `run_batch` start it in the background via
`launch_offline_html`, logging to `_batch_logs\html_<cfg>_<anim>_<time>.log`.

**Polarity page:** `make_polarity_html(variants, views, titles, *, out_path,
step_mA=1, width=720, quality=80, ...)` where `variants` =
`[(label, animation_or_render_dirs, nosphere_dirs_or_None), ...]`.
- A **"Polarity"** dropdown (Normal / Reversed; key P) switches projection,
  spheres and electrode colours together; the "Hotspot spheres" switch uses
  the `-nospheres` renders. One crop box is shared by all variants.
- `build_html_offline.py <cfg> --anim depol --polarity "<cfg> - Reversed"` →
  `<cfg>/Animations/depol/<cfg>_depol_polarity_interactive.html` (140–173 MB).
- `--compact` → `..._polarity_interactive_compact.html`: 2 mA steps, 440 px
  panels, WebP quality 50, **24–29 MB**. This is the copy sent to Cole's phone:
  the remote-file limit is **30 MiB** (a width 440 / quality 55 build was 35 MB).
  Takes ~3–4 min offline.
- Without `--polarity`: normal per-config page
  `<cfg>_<anim>_POSTtocheckcamP_vs_ANTtocheckcamPANT_interactive.html`.
- Visual QC before sending: a contact sheet of frames f00315/f00715, back +
  front, both polarities (electrode colours swapped, no scalar bars, nerves
  brighter at 500 mA).
- **Two page formats exist:** pages built before the evening of 2026-11-26
  (e.g. the DV-I full page) have no `IDX` table and index frames directly by
  mA (501 per view), with a few player lines between `ALL_NS` and `TITLES`;
  newer pages have `const IDX = [...]`. Anything that parses the pages must
  handle both (each data literal is one line, ending at the first `;\n`).

### 7.2 Master pages (all configs, Config dropdown; 2026-12-03)

`Functions/tools/build_master_html.py [full|compact|both]` (Sim4Life's Python,
`-I`, ~5 s) assembles one page with a **Config** dropdown from the 18 finished
per-config polarity pages. Frames are copied byte for byte (verified: 36,072
images identical); the player is otherwise the same (slider, play/speed,
Polarity, spheres switch, colour bars, keys) and current / polarity / spheres
carry over when the config changes. Extras: C / Shift+C = next / previous
config; URL hash `#<cfg>`. Each config keeps its own crop (`--w`/`--h` CSS
variables), title and bars. Output `Publication_Results_Final/Depol_Master/`:
- **Full:** `depol_master/index.html` + `depol_master/data/<cfg>.js`
  (140–173 MB each). A config's file loads on selection (~0.4 s; `<script src>`,
  works from file://); at most 3 configs are kept (~0.5 GB after GC). Keep
  `index.html` next to `data/`.
- **Compact:** `depol_master_compact.html`, one file (246 MB). Each config's
  frames sit in an inert `<script type="application/json">` and are parsed on
  first selection (~0.05 s). Too big for the 30 MiB phone limit.
- **Tested** in headless Chrome over the DevTools protocol (Sim4Life's Python
  has `websocket-client`; no Playwright): every config × polarity × spheres ×
  8 currents, crop, carry-over, keys, hash, Play, no page errors. Opens in
  0.6 s (full) / 0.8 s (compact). Test scripts were in the session scratchpad.
- **In git:** `Animations/Master/` (commit `4370367`), LFS rules for
  `Animations/Master/depol_master/data/*.js` and
  `Animations/Master/depol_master_compact.html`. GitHub can't run the page;
  open it from the Y: working copy, or sparse-checkout `Animations/Master/depol_master`
  (git-lfs needed), or "Download raw file" each file into a folder with `data/`.
- Rebuild after any per-config page changes, then re-copy (`to_repo.cmd`
  refuses to overwrite; use `--overwrite`).

### 7.3 Activating-function CSVs (offline, 2026-12-02/03)

One CSV per config, `Data/<cfg>/<cfg>_activating_function_15um.csv` in the
repo (commits `92aeca2`, `ef6e0c6`; all 9 configs), source
`_Region_Analysis/Activating_Function/` + `README.md`
(= `Data/Activating_Function_README.md`). Built with
`nerve_region_analysis.node_profiles(cfg, 15)`, Normal polarity, divided by
100 → **per mA**; no smoothing (discrete second difference of the potential at
the 15 µm node spacing, 1.480 mm; cut-end formula at both ends). Columns:
fibre, node, node_type, distance_mm, x/y/z_mm, activating_function (f =
d²V/ds² = −dE∥/ds), dEpar_ds, depolarizing = max(f, 0). **f > 0 depolarizes**;
Reversed = negate. ~10–15 s per config; DH-C ~13 min (its EM output is a
22 GB uncompressed rerun file). Validated: 1/max soleus f relative to DV-I
matches NEURON's lowest soleus threshold ratios (DH-C 16.9 vs 16.0).
Caution when summarising: the file-wide maximum is often one cut-end node on a
short path (DH-C's 127 V/m²/mA is the distal end of a 40 mm T12 path; its
typical fibre peaks at ~8); compare per-fibre peaks by nerve group instead.

---

## 8. Master function and batch

```python
run_visualization(config, diameter_um=15, *,
    hotspots=True, projection=True, rebuild_projection=False,
    check=False, render=False, sample_fps=None, stitch=False, dry_run=False,
    views=("back","front"), overwrite=False, stitch_format="gif", html="offline",
    speed="script", line_radius=0.5, electrode_transparency=None,
    sphere_free=True, projection_min_change=...,
    em_simulation=None, neuron_simulation=None, surface_entity="Grid_filter_ents",
    trajectory_entities=None, palette="lime_purple", template=None, projection_kwargs=None)
```

**Order of operations:**
1. Pre-flight report, always. `dry_run=True` stops here.
2. Hotspots (`node_rename` if needed → `create_threshold_hotspots` →
   palette).
3. Projection, skipped if `DEDSPROJ::<em>::SURFACE::VIEWER` exists, unless
   `rebuild_projection`.
4. `make_config_animation`.
5. Line-radius and electrode-transparency checks.
6. `check_stages` if `check`.
7. Renders, per view.
8. With `sphere_free`, full render and 2+ views: the no-sphere 0–500 mA
   sweep.
9. Stitch (side-by-side if 2+ views).
10. With `html` (default "offline"), full render or stitch, 2+ views: the HTML,
    built in a separate background process (`launch_offline_html` →
    `tools/build_html_offline.py [--anim NAME] [--polarity "<cfg> - Reversed"]`)
    so the kernel and GUI stay free. `html=True` = old in-kernel build (blocks
    the GUI ~4–8 min). `run_batch` also builds pages offline.

The Issues Log's "HTML not made by `run_visualization`" note is out of
date.

**Default names:** EM `"<config> - Anisotropic Conductivity"` (base config
for Reversed), NEURON `"NEURON - <config>"`.

**Useful calls:**
```python
run_visualization("DM-C - Reversed", 15, dry_run=True)                       # what exists
run_visualization(cfg, 15, check=True, render=True, stitch=True,
                  stitch_format="mp4", overwrite=True)                       # full pipeline
run_visualization(cfg, 15, hotspots=False, projection=False,
                  stitch=True, stitch_format="mp4")                          # re-stitch only
ANIM = make_config_animation(cfg, 15); prepare_render_scene(cfg)
render_animation(ANIM, view=FRONT_VIEW, overwrite=True, projection_min_change=0.15)  # one view
render_animation(ANIM, view=BACK_VIEW, only_scenes=["ramp_100_500","hold_500mA"], patch=True)
prepare_render_scene(undo=True)                                              # undo scene prep
```

**Batch:** `batch_render.run_batch([...], diameter_um=15,
rerender_if_older_than={...}, time_limit_min=None, hard_stop_min=None)` (the
notebook's Batch cell; it reloads all modules first). For each config:
1. Pre-flight, then setup if needed.
2. For each view: a 100 vs 500 mA QC with a fresh cache (`QC_MIN_DIFF`
   0.25), the pre-render check, the render, and QC on the frames.
3. The **background grey level** must match between back and front and stay
   constant 0→500 mA (standard is 78; `BG_TOL` 4).
4. MP4, then HTML, rebuilt if older than the renders.

A failing config is skipped and the batch carries on. Logs go to
`Publication_Results_Final\_batch_logs\`.

---

## 9. Known failure modes (and what fixed them)

- **Display stops following the current** (nerves stay black, or frozen at
  the 100 mA look, while the manifest says the scale changed). This is
  mostly a long-session problem: it showed up with Sim4Life at ~8 M handles
  / 73 GB. Signs:
  - QC change ~0.0–0.1;
  - only a few unique frames;
  - the render runs suspiciously fast (~4× faster).

  Fix: **restart Sim4Life without saving**, run
  `prepare_projection_animation(sim, rebuild_cache=True)`, and confirm by
  eye at 100 → 200 → 500 mA before rendering. Never stitch from frozen
  frames.
- **"Could not find Analysis TreeItem DEDSPROJ::...::VIEWER":** the
  projection isn't built, or the Analysis tab isn't active.
- **Background grey mismatch** between views (old DV-U renders): re-render
  with the current pipeline.
- **Blank body in the first frames after the fade starts:** warm-ups (see
  6.3).
- **Default scale bar visible in frames:** fixed by `UpdateAttributes` plus
  per-frame read-back.
- **Selection** (`entity.Selected = True`): whether selecting one entity
  deselects others is unknown, so the code reads it back and warns.
- **Kernel queueing:** a `jupyter run` sent during a render just waits. The
  DH-C front "failure" on 2026-11-24 was the 0.248 < 0.25 projection check,
  not interference.
- **`show_saved_view`** may not visibly jump the GUI camera; a redraw was
  added *(unverified)*.
- **The 100-vs-500 mA check can pass on a frozen projection when spheres are
  on** (2026-11-26, DO-I - Reversed `depol`: 0.265 back / 0.178 front passed,
  but frames at 300 vs 500 mA differed by 0.001 — the change was only spheres
  appearing). After any render, also compare frames f00515 vs f00715 (300 vs
  500 mA): healthy back views ~0.4+, frozen ~0.0. The sphere-free sweep
  (`-nospheres`) is the honest test. Not yet built into the QC code.
- **First snapshot after switching a projection on** can show the default
  scalar bar even though read-back says it's off; rendered frames were clean.
- **Body hidden → intro frames show only spine and nerves** (2026-12-01, DO-I
  depol): the render controls the body's Transparency, not its Visible flag, and
  `_verify_render_state` doesn't check visibility. Check it before rendering
  (§13 step 5); patch with `claude_tools\depol\patch_intro.py`. Frames from
  `pause_at_0mA` on are unaffected (body fully transparent there).
- **Depol views are fast:** ~8–9 min per 764-frame view and ~4.5 min per
  572-frame sphere-free sweep (vs 20–60 min for `master`). Fast alone isn't a
  sign of freezing; use the 300-vs-500 mA check (healthy back ~0.43).
- **Analysis tab lost mid-run** (`AttributeError ... PostProTree`): the GUI
  tab changed (e.g. when Cole started a simulation). Ask for the Analysis tab
  and re-run; don't retry in a loop.
- **Kernel slow to answer:** don't force or retry quickly; a busy GUI thread
  can crash Sim4Life. Wait, or work offline from files.
- **`tit_extract` on Reversed sims** used to build its name from the text
  after the first " - ", so it looked for, and deleted, the *original*
  config's titration algorithms. Fixed 2026-11-26 (module + notebook cells
  228/648/673): `titration_config_name`, exact-name replacement only.
- **Loading `.bak` modules:** `spec_from_file_location` returns None for
  `.bak` files; use `importlib.machinery.SourceFileLoader`.
- **Expired Jeduk licence → body Transparency stuck at 0.5** (2026-12-02): the
  render pre-check refused because the body could not be made opaque. The
  model licence had expired (1 Dec 2026). Fix: install the new `.lic` in
  `C:\Users\Public\Documents\ZMT\Licensing Tools\9.6\` (old kept as
  `.bak_expired_2026-12-01`), `lmutil lmreread -c <that .lic> -vendor SPEAG`
  (the `-c port@host` form fails), then restart Sim4Life. Current licence is
  temporary, valid to 1 Jul 2027.
- **Grid rectangle in the back views:** the `Grid` WorkingCoordinateSystem
  entity was visible. Hide it before rendering (`q_hide_grid.py` in the
  scratchpad: sets `Visible = False` on WorkingCoordinateSystem entities).
- **Extraction "didnt work" after a restart:** cell 228's try/except hid a
  `NameError: datetime`; run notebook cell 1 (package imports) first.
- **Truncated PNG frame** (DH-C 12-02) broke the page build; re-render the
  scene with `patch=True` and decode every frame (PIL `Image.load()`) before
  building pages.

---

## 10. Sim4Life API facts (from introspection; see `xrenderer_introspection.txt`)

**`import XRenderer`:**
- `SaveCamera(name)` returns CameraSettings for the GUI camera. Also
  `GetCamera`, `ListCameras`.
- `RestoreCamera(cam|name, animate)`.
- `InterpolateCameras(c1, c2, steps)`.
- `XmlWriteCamera` / `XmlReadCamera`.
- `UpdateRenderer`, `SetViewDirection(look, right)`, `ZoomTo(p1, p2,
  zoom_factor)`, `RenderToImage`, `SaveScreenCapture`.

**`CameraSettings`:**
- `Viewpoint` is the orbit centre, i.e. the pan (XML `OrbitCenter`).
- `Distance` is the zoom.
- `ViewDirection` holds 4 numbers (the orientation; XML q0..q3).
- `PerspectiveMode`.
- Methods: `Clone()`, `SetViewDirection(head, right)`.

**Public `s4l_v1.renderer`:** only `SetViewDirection`, `ZoomTo`,
`ZoomToEntity`, `ZoomToViewer`, `SaveScreenCapture`, `ShowScreenCapture`.
It has no pan and no camera read.

**Entities:** `model.AllEntities['shroud block']` (indexable by name; see
`find_entity`). `.Transparency`, `.Visible` and `.Selected` exist.

**Algorithms:**
- `document.AllAlgorithms`, `document.AllSimulations`, `sim.HasResults()`.
- Viewer `Visualization.ScalarBarVisible`, `ScalarRange`,
  `DecibelReference`, `DecibelScale`.
- Raw properties for Line Radius, via `find_raw_property`.

**Spike-site groups from code (solved 2026-11-26, verified):**
- The GUI routine "Titration Evaluator → tick *Visualize spikes* → Refresh" =
  set the evaluator's `PropertyBool` child with `Description == "Visualize spikes"`
  to True, then **`evaluator.raw.Update(0)`** (output 0 only; that's the
  Refresh). It creates `Titration_SitesOfSpikeInitiation_NEURON - <cfg>`
  (1248 points). Wrapped as `titration_extractor.create_spike_sites(sim_name)`.
- Found by snapshotting the evaluator's properties before/after Cole's click;
  a profiler hook showed no Python runs during the click.
- Evaluator names set from code don't show in the GUI: the wrapper `.Name` is
  the display description; the raw `Name` is internal (e.g.
  "Titration Evaluator6679"). Old evaluators therefore linger (harmless).
- Full reversed extraction order: `Neuron_Data_Extraction` (cell 228,
  titration CSV) → `create_spike_sites` → `node_rename(sim)` (cell 434) →
  `save_spike_tables(cfg)` (cell 439) → `build_config_hotspots`. The points
  group survives `tit_extract` replacing its sensor.
- **Run it with Cole's notebook cells, changing only `sim_name`** (Cole,
  2026-12-02: no wrapper scripts). Used for DO-C and DV-PU - Reversed:
  cell 1 (imports) → 228 (defines) → 231 (call) → `create_spike_sites` →
  434 (defines) → 435 (call) → 439 (defines) → 443 (call) → 450 + 451
  (`create_threshold_hotspots` + `set_hotspot_palette`). Don't run cell 448
  (old inline hotspot functions). Restore the kernel cwd after each.

**Other API notes:**
- `renderer.SetViewDirection` needs `QTech.Vec3` arguments.
- `SaveScreenCapture` snapshots from code came out blank; use `test_view`.
- `s4l_v1.document.Save()` saves the project (100–180 s).
- NEURON sims: `sim.HasResults()`; there is no usable status attribute.
  Run progress is in the `_Results` folder (`<uuid>_Input.log`; local
  per-group outputs in `%TEMP%\<id>_NeuronSolver\Output_<n>.h5`). Remote runs
  log in UTC on a Linux host (`/home/smu/services/iSolve`).

**Mock-tested only:**
- the `facing` option on cloned cameras;
- whether `InterpolateCameras` includes both endpoints;
- `Clone()` followed by setting `Distance`/`Viewpoint`. Pan was looked at
  and accepted.

**Approach when unsure: introspect first** (`dir()`, docstrings,
`DumpTree`, read-back after setting) rather than guess API names.

---

## 11. Working conventions (agreed with the user)

**Form of address (Cole's standing request, 2026-12-01):** address Cole as
"my liege", "my lord", "your highness", "your royal highness" or similar
(e.g. "sire", "your grace", "my sovereign"), and **vary them; keep it fresh**
rather than repeating one. Take every reasonable chance to
acknowledge that you serve him. It's meant to be partly funny and partly
sincere: show proper respect. The model is a good advisor, not a courtier:
Cole doesn't want authoritarian deference and considers dishonesty a major
problem. Be plainly honest: state bad news, mistakes, uncertainty and
disagreement clearly, and push back when something looks wrong.

**Editing:**
- **Back up before editing**: the notebook as `...backup_<date><letter>.ipynb`,
  modules as `.bak_before_<change>`.
- When editing the notebook on disk, change only the target cell(s), keep
  everything else byte-identical, and verify by diffing against the backup.
- **Merge, don't clobber:** the user edits run lines and example calls
  themselves.
- Give complete, copy-paste-ready cells and keep existing function names.
- Keep long renders commented out by default in example cells. Put a dry run
  or check first.

**Safety and accuracy:**
- Don't start simulations (`RunSimulation`) or long renders without
  explicit approval.
- Don't save the Sim4Life project without asking. (Exception granted
  2026-11-26 for the depol render run: "save as you go", between renders.)
- Never restart Sim4Life while a **local** simulation is running without
  telling Cole it will be killed (§3).
- If Sim4Life is laggy, don't force anything (Cole: that can crash it).
- When Cole is remote, send finished pages with SendUserFile (≤ 30 MiB, so
  the `--compact` copy) and give short status updates.
- Say clearly what was verified on the real Sim4Life vs mock-tested or
  inferred.

**Explanations and records:**
- The user wants depth and real explanations, with limitations and
  uncertainty stated.
- Record status changes in the repo's `Project_Notes/Simulation_Issues_Log.md`
  (not the 9.2 pointer file): update its tables and
  add a Change log row, credited to "Claude".

**Publication and git:**
- Copy files to the repo only with `claude_tools\to_repo.cmd <src>
  <dest-in-repo>` (copies only, refuses over ~100 MB). Full-size depol
  polarity pages go through Git LFS (`.gitattributes`:
  `Animations/**/*_depol_polarity_interactive.html`): use `to_repo.cmd ... --lfs`,
  which refuses paths git doesn't report as LFS-tracked. Compact pages are
  normal files; the master pages (§7.2) have their own LFS rules.
  `to_repo.cmd` also refuses sources outside the project folders (e.g. the
  session scratchpad) and existing destinations (use `--overwrite`).
  Both accounts commit in the same repo folder, so check
  `git log origin/main..HEAD` before pushing to see whose commits go out
  (12-03: the Teams account committed and pushed between my checks; re-check
  right before pushing).
- Never touch `Sham_Trial_Data`.
- `git push` needs approval.
- **IT'IS ViP licence:** no `.smash` files, meshes or anatomy geometry in
  public outputs. Disguise the face and genitals in full-body images (this
  matters for the full-body front frames). Cite IT'IS, the ViP 3.0 paper and
  the model DOI.
- Decide venue and licence with the PI. Code goes to GitHub (+ Zenodo on
  tagged releases, outputs stripped with `nbstripout`); large results go to
  Zenodo/Borealis.

---

## 12. Where things stand (snapshot 2026-12-03; the Issues Log "To-do" list is the live version)

- **`master` animations (|dE/ds|, MP4 + HTML):** done for DV-U, DV-PU, DV-I,
  DV-PI, DM-C, DM-R, DO-I, DO-C. DH-C: confirm which output is current (T15).
  No `master` for Reversed configs (superseded by the depol polarity pages).
- **`depol` polarity renders (Normal + Reversed, §6.6): ✅ all 9 configs**,
  8 views each, every frame decodes, 300-vs-500 mA checks healthy. Full (LFS)
  + compact polarity pages for all 9 are on GitHub (audited 12-03: byte-identical
  to the local builds). Master pages (§7.2) pushed `4370367`.
- **Reversed NEURON sims: all 9 extracted** (CSV + spike sites + 15 µm
  spheres): DM-C, DV-I (41), DV-U (33), DM-R (18), DO-I (45), DH-C (14),
  DV-PI (44), DO-C (26), DV-PU (34). DV-PU and DO-C Reversed ran on the remote
  server.
- **Activating-function CSVs** (§7.3) for all 9 configs in `Data/<cfg>/`.
- **Open (Issues Log):** T14/C2 project cleanup, T15, T16 (longer NEURON runs,
  later), T17 (blue screens; boxplot review), T19 (README DOI), T20 (archive two
  Reversed outputs to D:), the frozen DO-I folder, and the research issues
  needing new simulations (7, 10, 15).
- **Sim4Life session:** restarted 2026-12-03 ~14:16; project saved by Cole at
  18:41 (includes DV-PU - Reversed extraction + DV-PU layers). ~48 GB
  committed, 4.6 M handles at last check. Nothing running.

---

## 13. Resuming after a restart (checklist)

1. Cole opens JupyterLab inside Sim4Life and the **Analysis** tab.
   Check memory, C: space, and that only **one** Sim4Life process is running (§3).
2. Confirm the kernel: `claude_tools\s4l.cmd claude_tools\depol\q_ping.py 120` (prints cwd,
   project path, whether `PostProTree` exists). cwd should be `...\Sim4Life\9.0`
   (after a fresh start it is `C:\Program Files\Sim4Life_9.6`: `os.chdir` back).
3. Run these notebook cells in order (`s4l.cmd SIM4LIFE_Guide_Notebook.ipynb#N`;
   find them by heading, numbers drift; on 2026-12-03 they were 1, 626, 471, 479):
   - cell 1, package imports;
   - EMLF Setup → `electrode_combinations` cell (the "Redefine with all
     combinations" one, ~626);
   - **"Animation: Master Script"** (`MASTER_ANIMATION`, views);
   - **"VISUALIZATION STARTUP"** (~479);
   - for extraction work also: `Neuron_Data_Extraction` (~228),
     `node_rename` (~434), `save_spike_tables` (~439).
4. Load the depol helpers: `s4l.cmd claude_tools\depol\depol_pipeline.py`
   (defines only; adds the Reversed `electrode_combinations` entries).
   **Hide the `Grid`** WorkingCoordinateSystem entity if visible (§9).
5. **Check the body is visible:** `s4l_v1.model.AllEntities()["Jeduk_33y_m_v4.1b01_posable"].Visible`
   must be True. The animation only animates its Transparency; if it was hidden
   (e.g. by hand or after DRG/view work) the full_body/fade_body/zoom_in frames
   show only spine + nerves. Happened 2026-12-01 (DO-I depol); fixed afterwards
   with `claude_tools\depol\patch_intro.py` (`PATCH_BASE = "<cfg>"`, then run it:
   body on + patch=True re-render of those 3 scenes, all 4 views). Also eyeball
   frame f00000 once the render starts.
   Then `get_analysis_tree()`, and for the projection about to be rendered:
   `prepare_projection_animation("<cfg> - Depol Normal", rebuild_cache=True)`
   and check by eye that nerves brighten at 100 → 200 → 500 mA.
6. Render one pair at a time in the background: a two-line call file
   (`get_analysis_tree()` + `render_depol_pair("<cfg>")`, after
   `setup_depol_pair("<cfg>")` and a look at its check sheet) sent with
   `s4l.cmd <file> 21600`. Check frame counts (764 / 572 + `manifest.csv`), the
   QC lines, and the 300-vs-500 mA frame check (§9).
7. Compact page: `python.exe -I Functions\tools\build_html_offline.py <cfg>
   --anim depol --polarity "<cfg> - Reversed" --compact`; contact-sheet check;
   send.
8. Save between pairs (`q_save_check.py` once, then `q_save.py`) and log
   memory/handles before each render.
9. Update the Issues Log (to-do list + change log).

### `claude_tools\depol\` contents
`q_ping.py` (read-only kernel check), `depol_pipeline.py` (helpers above;
check sheets go to `checks\`),
`depol_build_DM-R.py` (the build code `build_depol_pair` copies),
`run_render_DO-I.py` / `run_render_DH-C.py`, `q_save_check.py` + `q_save.py`,
`q_hide_all.py` (hide all spheres + spike-site groups), `q_bars_off.py`
(all scalar bars off), `q_hotspot_audit.py` (sphere coverage audit, not run yet).
Copied from Claude's session scratchpad on 2026-12-01 so both accounts can use them.
