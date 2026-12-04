# ============================================================
# BATCH: RENDER REMAINING ANIMATIONS  (frames -> MP4 -> HTML)
#
# Moved out of the notebook batch cell so it loads like the other
# Functions/*.py files. The notebook cell is now just a call:
#
#   run_batch(["DV-U", "DV-PI", "DM-C", "DM-C - Reversed", "DM-R", "DO-I"],
#             rerender_if_older_than={"DV-U": "2026-11-19"})
#
# Needs (same as run_visualization): the startup cell and the
# "Animation: Master Script" cell (BACK_VIEW, FRONT_VIEW,
# MASTER_ANIMATION). Stay on the Analysis tab, and disable Windows
# sleep / screen lock for the run (frames are screenshots).
#
# Per config, in order:
#   0. Pre-flight (run_visualization dry run): skip the config if the
#      EM sim, voltage multiplier, titration CSV, projection surface or
#      results folder is missing.
#   1. Hotspots (only if none exist) + projection (only if missing).
#   2. Back render, 3. Front render. A view is rendered if its render is
#      incomplete, or older than rerender_if_older_than[config].
#        a. QC before: rebuild the projection cache; snapshots at 100
#           and 500 mA must differ (projection responds to current).
#        b. render_animation's own pre-render check (verify=True):
#           hotspot spheres (other configs hidden, this config's shown
#           only at/below their threshold, selection), shroud
#           visibility + transparency, this config's electrodes shown +
#           selected and all others hidden ("Reversed" configs use the
#           normal config's electrodes), only this config's projection
#           viewers drawn, body transparency, camera reproducible. Fixed
#           once; if still wrong, the config is skipped, nothing rendered.
#        c. QC after: same 100 vs 500 mA comparison on the frames.
#   4. Background check: the 3D-view background grey level must match
#      between back and front, and stay the same from 0 to 500 mA
#      (the DV-U problem). If not, nothing is stitched.
#   5. MP4, 6. interactive HTML: (re)built if missing or older than
#      the newest render.
#
# TIME LIMIT: a step only starts if its estimate (EST_MIN) fits before
# time_limit_min; at hard_stop_min a render in progress stops cleanly.
# STOP BY HAND: create a file named STOP_BATCH (e.g. STOP_BATCH.txt)
# in Publication_Results_Final.
# Log: Publication_Results_Final\_batch_logs\batch_<date_time>.txt
# ============================================================

import csv
import datetime
import os
import threading
import time
import traceback

import numpy as np
from PIL import Image

import animation_capture as _ac
from animation_capture import (
    animation_paths, plan_frames, render_animation, nb_var,
    RenderCheckFailed, RenderStopped,
)
from current_slider import prepare_projection_animation
from view_tester import check_stages
from run_visualization import run_visualization, make_config_animation, launch_offline_html
from surface_projection import ensure_trajectory_line_radius, DEFAULT_TRAJECTORY_LINE_RADIUS
from animation_stitch import side_by_side_outputs, make_interactive_html

EST_MIN = {"setup": 15, "qc": 3, "view": 25, "stitch": 6, "html": 6}   # conservative (min)
QC_MIN_DIFF = 0.25   # min mean grey change 100 -> 500 mA (good renders ~0.4-2.0; frozen DV-I patch 0.09)
BG_TOL = 4           # max background grey-level difference (0-255); DV-U was 58 vs 100


def _img_diff(p1, p2):
    a = np.asarray(Image.open(p1).convert("L").resize((384, 384)), float)
    b = np.asarray(Image.open(p2).convert("L").resize((384, 384)), float)
    return float(np.abs(a - b).mean())


def background_level(path):
    """Most common grey level in the central part of a frame (= the 3D-view background)."""
    with Image.open(path) as im:
        w, h = im.size
        hist = im.convert("L").crop((w // 4, h // 6, 3 * w // 4, h - h // 20)).histogram()
    return max(range(256), key=lambda i: hist[i])


def _rows(render_dir):
    with open(os.path.join(render_dir, "manifest.csv"), newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def _frame_at(render_dir, rows, scene=None, mA=None):
    for r in rows:
        if (scene is None or r["scene"] == scene) and (mA is None or abs(float(r["current_mA"]) - mA) < 1e-6):
            return os.path.join(render_dir, "frames", r["file"])
    raise KeyError(f"no frame for scene={scene} mA={mA} in {render_dir}")


def run_batch(
    configs,
    diameter_um=15,
    rerender_if_older_than=None,
    time_limit_min=75,
    hard_stop_min=85,
    est_min=None,
    qc_min_diff=QC_MIN_DIFF,
    bg_tol=BG_TOL,
    line_radius=DEFAULT_TRAJECTORY_LINE_RADIUS,
):
    """
    Render, stitch and build the HTML for each config in `configs`.

    rerender_if_older_than: {config: "YYYY-MM-DD", "YYYY-MM-DD HH:MM" or "now"} -
        a view of that config whose render (manifest.csv) is older than
        this is rendered again, even if complete. "now" = the moment this
        batch starts: anything rendered before this run is redone, and
        what this run renders counts as new.
    time_limit_min / hard_stop_min: None = no limit (run overnight). The MP4 and HTML are
        rebuilt automatically when they are older than the renders.
    line_radius: trajectories viewer "Line Radius" (default 0.5), checked and
        fixed in place before each view is rendered. None = leave as is.
    Returns {config: result}.
    """
    est = dict(EST_MIN, **(est_min or {}))
    cutoffs = {}
    start_ts = time.time()
    for cfg, when in (rerender_if_older_than or {}).items():
        if str(when).lower() == "now":
            cutoffs[cfg] = start_ts
        else:
            fmt = "%Y-%m-%d %H:%M" if " " in when else "%Y-%m-%d"
            cutoffs[cfg] = datetime.datetime.strptime(when, fmt).timestamp()

    back, front = nb_var("BACK_VIEW"), nb_var("FRONT_VIEW")
    if back is None or front is None or nb_var("MASTER_ANIMATION") is None:
        raise RuntimeError("Run the 'Animation: Master Script' cell first (BACK_VIEW, FRONT_VIEW, MASTER_ANIMATION).")
    views = (("back", back), ("front", front))

    results_root = _ac.RESULTS_ROOT
    t0 = time.time()
    log_dir = os.path.join(results_root, "_batch_logs")
    os.makedirs(log_dir, exist_ok=True)
    log_path = os.path.join(log_dir, f"batch_{datetime.datetime.now():%Y-%m-%d_%H%M}.txt")
    state = {"render_dir": None}
    stop_event, done_event = threading.Event(), threading.Event()

    def elapsed():
        return (time.time() - t0) / 60.0

    def blog(msg):
        line = f"[{datetime.datetime.now():%H:%M:%S} | {elapsed():5.1f} min] {msg}"
        print(line)
        with open(log_path, "a", encoding="utf-8") as fh:
            fh.write(line + "\n")

    def manual_stop():
        return any(os.path.splitext(f)[0].upper() == "STOP_BATCH" for f in os.listdir(results_root))

    def watcher():
        """Background thread: only creates STOP files, never touches Sim4Life."""
        while not done_event.wait(10):
            reason = ("STOP_BATCH file found" if manual_stop()
                      else f"hard stop at {hard_stop_min} min"
                      if hard_stop_min is not None and elapsed() >= hard_stop_min else None)
            if reason:
                if not stop_event.is_set():
                    stop_event.set()
                    print(f"\n*** Batch stop requested: {reason} ***")
                rd = state["render_dir"]
                if rd and os.path.isdir(rd) and not os.path.exists(os.path.join(rd, "STOP")):
                    open(os.path.join(rd, "STOP"), "w").close()

    def can_start(step):
        if stop_event.is_set() or manual_stop():
            stop_event.set()
            blog(f"STOP requested - not starting '{step}'.")
            return False
        if time_limit_min is not None and elapsed() + est[step] > time_limit_min:
            blog(f"Time limit: '{step}' needs ~{est[step]} min, only "
                 f"{time_limit_min - elapsed():.0f} min left - stopping here.")
            stop_event.set()
            return False
        return True

    def render_dir(anim, view):
        return animation_paths(anim, view)[2]

    def manifest_time(anim, view):
        m = os.path.join(render_dir(anim, view), "manifest.csv")
        return os.path.getmtime(m) if os.path.exists(m) else None

    def render_complete(anim, view):
        if manifest_time(anim, view) is None:
            return False
        return len(_rows(render_dir(anim, view))) == len(plan_frames(anim, view)[0])

    def needs_render(cfg, anim, view):
        if not render_complete(anim, view):
            return "incomplete or missing"
        if cfg in cutoffs and manifest_time(anim, view) < cutoffs[cfg]:
            return "older than the re-render date"
        return None

    def qc_before(anim, view, title):
        prepare_projection_animation(anim["projection_simulation_name"], rebuild_cache=True)
        res = check_stages(anim, view=view, stages=["ramp_0_100:end", "hold_500mA"], show=False)
        d = _img_diff(res[0][4], res[1][4])
        ok = d >= qc_min_diff
        blog(f"   QC before {title} render: 100 vs 500 mA change = {d:.3f} (min {qc_min_diff}) "
             f"-> {'OK' if ok else 'FAIL'}")
        return ok

    def qc_after(anim, view, title):
        rd = render_dir(anim, view)
        rows = _rows(rd)
        d = _img_diff(_frame_at(rd, rows, mA=100.0), _frame_at(rd, rows, mA=500.0))
        ok = d >= qc_min_diff
        blog(f"   QC after {title} render: 100 vs 500 mA frame change = {d:.3f} -> {'OK' if ok else 'SUSPECT'}")
        return ok

    def qc_background(anim):
        levels = {}
        for title, view in views:
            rd = render_dir(anim, view)
            rows = _rows(rd)
            levels[title] = (background_level(_frame_at(rd, rows, scene="pause_at_0mA")),
                             background_level(_frame_at(rd, rows, scene="hold_500mA")))
        flat = [v for pair in levels.values() for v in pair]
        ok = max(flat) - min(flat) <= bg_tol
        blog("   Background grey level (0 mA, 500 mA): "
             + ", ".join(f"{t} {a}/{b}" for t, (a, b) in levels.items())
             + f" -> {'OK' if ok else f'MISMATCH (> {bg_tol})'}")
        return ok

    def run_config(cfg):
        blog(f"===== {cfg} =====")

        # 0. Pre-flight
        pf = run_visualization(cfg, diameter_um, dry_run=True)["preflight"]
        required = {
            "EM simulation": pf.get("em_simulation_found"),
            "Voltage multiplier": pf.get("voltage_multiplier_found"),
            "Titration CSV": pf.get("titration_csv"),
            "Projection surface": pf.get("surface_entity_found"),
            "Results folder": pf.get("results_folder_found"),
        }
        missing = [k for k, v in required.items() if not v]
        if missing:
            blog(f"{cfg}: SKIPPED - missing {', '.join(missing)}")
            return "skipped (pre-flight)"

        anim = make_config_animation(cfg, diameter_um)
        mp4_path, html_path = side_by_side_outputs(anim, [back, front])
        todo = {t: needs_render(cfg, anim, v) for t, v in views}

        def stale(path):
            times = [manifest_time(anim, v) for _, v in views]
            return (not os.path.exists(path) or any(t is None for t in times)
                    or os.path.getmtime(path) < max(times))

        if not any(todo.values()) and not stale(mp4_path) and not stale(html_path):
            blog(f"{cfg}: renders, MP4 and HTML are complete and up to date - nothing to do.")
            return "done (already)"

        # 1. Hotspots + projection
        need_hotspots = not pf.get("existing_hotspots")
        need_projection = not pf.get("projection_exists")
        if need_hotspots or need_projection:
            if not can_start("setup"):
                return "stopped"
            blog(f"{cfg}: setup (hotspots={need_hotspots}, projection={need_projection})")
            run_visualization(cfg, diameter_um, hotspots=need_hotspots, projection=need_projection,
                              line_radius=line_radius)
        else:
            blog(f"{cfg}: hotspots and projection already exist.")

        # 2-3. Renders
        for title, view in views:
            why = needs_render(cfg, anim, view)
            if not why:
                blog(f"{cfg}: {title} render complete and up to date - skipped.")
                continue
            if line_radius is not None:
                old_r, new_r = ensure_trajectory_line_radius(
                    anim["projection_simulation_name"], line_radius, verbose=False)
                blog(f"   Line radius: {old_r:g} -> {new_r:g}" if old_r != new_r
                     else f"   Line radius OK ({new_r:g})")
            if not can_start("qc"):
                return "stopped"
            if not qc_before(anim, view, title):
                blog(f"{cfg}: SKIPPED - projection does not change with current in the {title} view. "
                     "Check the projection in the GUI before rendering.")
                return "skipped (QC before)"
            if not can_start("view"):
                return "stopped"
            blog(f"{cfg}: rendering {title} view ({why}) ...")
            state["render_dir"] = render_dir(anim, view)
            try:
                render_animation(anim, view=view, overwrite=True, verify=True)
            except RenderCheckFailed as e:
                blog(f"{cfg}: SKIPPED - pre-render check failed for the {title} view, nothing rendered: {e}")
                return "skipped (pre-render check)"
            except RenderStopped:
                blog(f"{cfg}: {title} render STOPPED (frames kept) - will be redone next run.")
                stop_event.set()
                return "stopped"
            finally:
                state["render_dir"] = None
            if not render_complete(anim, view):
                blog(f"{cfg}: {title} render INCOMPLETE - will be redone next run.")
                return "stopped"
            blog(f"{cfg}: {title} render complete.")
            if not qc_after(anim, view, title):
                blog(f"{cfg}: {title} render SUSPECT - not stitching. Inspect the frames.")
                return "suspect (QC after)"

        # 4. Background must match between views and through the ramp
        if not qc_background(anim):
            blog(f"{cfg}: background differs between views or changes during the render - "
                 "not stitching. Re-render the view(s) that differ.")
            return "suspect (background)"

        # 5. MP4
        if not stale(mp4_path):
            blog(f"{cfg}: MP4 up to date - skipped.")
        else:
            if not can_start("stitch"):
                return "stopped"
            blog(f"{cfg}: stitching MP4 ...")
            run_visualization(cfg, diameter_um, hotspots=False, projection=False,
                              stitch=True, stitch_format="mp4", html=False)
            blog(f"{cfg}: MP4 {'OK' if not stale(mp4_path) else 'NOT FOUND / NOT UPDATED'} -> {mp4_path}")

        # 6. HTML
        if not stale(html_path):
            blog(f"{cfg}: HTML up to date - skipped.")
        else:
            # Built OUTSIDE the kernel (separate process), so the Sim4Life GUI
            # stays usable and the batch goes straight on to the next config.
            log = launch_offline_html(cfg, anim["name"])
            blog(f"{cfg}: interactive HTML building in the background -> {html_path} (log: {log})")

        return "done"

    results = {}
    threading.Thread(target=watcher, daemon=True).start()
    blog(f"Batch start. Configs: {list(configs)}. Limit: "
         + ("none" if time_limit_min is None else f"{time_limit_min} min")
         + ", hard stop: " + ("none" if hard_stop_min is None else f"{hard_stop_min} min") + ".")
    if cutoffs:
        blog(f"Re-render if older than: {rerender_if_older_than}")
    blog(f"Stop by hand: create a file named STOP_BATCH in {results_root}")
    # Up-front check of every config (fast, changes nothing), so anything
    # that would make a config skip shows up right away.
    blog("Up-front check (nothing is changed):")
    ec = nb_var("electrode_combinations") or {}
    for cfg in configs:
        try:
            pf = run_visualization(cfg, diameter_um, dry_run=True)["preflight"]
            need = {"EM sim": pf.get("em_simulation_found"), "multiplier": pf.get("voltage_multiplier_found"),
                    "titration CSV": pf.get("titration_csv"), "surface": pf.get("surface_entity_found"),
                    "results folder": pf.get("results_folder_found")}
            miss = [k for k, v in need.items() if not v]
            combo = _ac.electrode_combo(cfg, ec)
            el = ("electrodes from " + combo["reversed_from"] + " (reversed)") if combo and combo.get("reversed_from") \
                else "electrodes OK" if combo else "NO ELECTRODES in electrode_combinations"
            redo = f", re-render if older than {rerender_if_older_than[cfg]}" if cfg in cutoffs else ""
            blog(f"   {cfg:<18} {'OK' if not miss else 'MISSING ' + ', '.join(miss)}; {el}{redo}")
        except Exception as e:
            blog(f"   {cfg:<18} up-front check failed: {e}")

    try:
        for cfg in configs:
            if stop_event.is_set():
                results[cfg] = "not started"
                continue
            try:
                results[cfg] = run_config(cfg)
            except Exception:
                results[cfg] = "ERROR"
                blog(f"{cfg}: ERROR\n{traceback.format_exc()}")
    finally:
        done_event.set()
        state["render_dir"] = None
        blog("Batch finished. Summary:")
        for cfg in configs:
            blog(f"   {cfg:<18} {results.get(cfg, 'not started')}")
        if manual_stop():
            blog("Remember to delete the STOP_BATCH file before the next run.")
        blog(f"Log: {log_path}")
    return results
