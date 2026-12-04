# ============================================================
# ANIMATION: VIEW TESTER  (moved from the notebook cell)
#
# Try camera angles, pans and zooms before committing them to the
# script. Uses the same camera code as render_animation
# (resolve_view / view_at / CameraRig) and the same warm-up
# check, so what you see here is what a render will produce.
#
#   check_stages(anim)        pre-flight snapshots at key moments
#   test_view(...)            one view -> one labelled snapshot
#   compare_views(...)        several views x zooms -> contact sheet
#   scene_state(anim)         read back the current scene state
#   capture_gui_view("name"), saved_view_names(), show_saved_view("name"),
#   delete_saved_view("name")  (in animation_capture)
#
# Snapshots go to <config>/Animations/<name>/_view_tests/.
# ============================================================

import math
import os
import time

import XCoreUI
import XRenderer
from IPython.display import Image as IPImage, display
from PIL import Image, ImageDraw, ImageFont

from current_slider import (
    set_stimulation_current, prepare_projection_animation, get_hotspot_spheres,
    default_projection_name,
)
from animation_capture import (
    SCRIPT_VIEW, VIEW_PRESETS, CameraRig, ShroudControl,
    animation_paths, ensure_folder, plan_frames, find_entity,
    build_view_track, view_at, default_scalar_bars, hide_default_scalar_bars,
    wait_for_stable_view, describe_camera, saved_view_names,
    _scene_start_times, _field, _num, _save_screenshot,
)


USE_SCRIPT = "use the script's setting"   # default marker for zoom options


def _view_test_dir(animation):
    config_dir, animations_dir, _, _ = animation_paths(animation)
    if not os.path.isdir(config_dir):
        raise FileNotFoundError(f"Results folder not found:\n{config_dir}")
    return ensure_folder(
        os.path.join(animations_dir, animation["name"], "_view_tests"),
        "View tests folder",
    )


def _resolve_time(animation, at):
    """Seconds from a number, a scene name (its start), 'scene:mid' or 'scene:end'."""
    if at is None or isinstance(at, (int, float)):
        return at
    name, _, edge = str(at).partition(":")
    times = _scene_start_times(animation)
    if name not in times:
        raise ValueError(f"Unknown scene '{name}'. Scenes: {', '.join(times)}")
    start, end = times[name]
    # Last frame of the scene for ":end" (end time itself is the next scene).
    if edge == "end":
        return end - 1.0 / float(animation["fps"])
    if edge == "mid":
        return (start + end) / 2.0
    return start


def _frame_at(animation, view, t):
    plan, _ = plan_frames(animation, view)
    index = min(len(plan) - 1, max(0, int(round(t * float(animation["fps"])))))
    return plan[index]


def _projection_context(animation):
    return prepare_projection_animation(animation.get(
        "projection_simulation_name", default_projection_name(animation['config'])))


def scene_state(animation):
    """
    Read back what the scene is actually set to right now: body,
    shroud, hotspot visibility/selection, projection scale and the
    default scale bar. Returns (dict, one-line summary).
    """
    st = {}
    if animation.get("body_entity"):
        b = find_entity(animation["body_entity"])
        st["body_transparency"] = round(float(b.Transparency), 4)
    if animation.get("shroud_entity"):
        sh = find_entity(animation["shroud_entity"])
        st["shroud"] = {"visible": bool(sh.Visible), "transparency": round(float(sh.Transparency), 3),
                        "selected": bool(sh.Selected)}
    hs = [e for e, _ in get_hotspot_spheres(animation["config"], animation.get("diameter_um"))]
    st["hotspots"] = {"total": len(hs), "visible": sum(1 for e in hs if bool(e.Visible)),
                      "selected": sum(1 for e in hs if bool(e.Selected))}
    ctx = _projection_context(animation)
    st["projection_scale"] = round(float(ctx["surface_multiplier"].Factor), 4)
    st["default_scalar_bar"] = default_scalar_bars(ctx)

    sh = st.get("shroud")
    summary = (
        f"scale {st['projection_scale']:g} | "
        f"hotspots visible {st['hotspots']['visible']}/{st['hotspots']['total']}, "
        f"selected {st['hotspots']['selected']}/{st['hotspots']['total']} | "
        + ("" if sh is None else
           f"shroud {'shown' if sh['visible'] else 'hidden'} T={sh['transparency']:g} "
           f"{'SELECTED' if sh['selected'] else 'not selected'} | ")
        + "default bar " + ("OFF" if not any(v is True for v in st["default_scalar_bar"].values())
                            else f"ON {st['default_scalar_bar']}")
    )
    return st, summary


def test_view(
    animation,
    view=SCRIPT_VIEW,
    zoom_entity=USE_SCRIPT,
    zoom_factor=USE_SCRIPT,
    at=None,
    size=768,
    warmup=True,
    show=True,
    _quiet=False,
):
    """
    Point the camera, wait for the view to settle, take a snapshot.

    view         same options as render_animation: "POST", (x, y, z),
                 a saved camera name, {"camera": name, "zoom": 1.5,
                 "pan": (dx, dy, dz)}, None, or a keyframe list
                 (then `at` picks the moment to show)
    zoom_entity  entity to fit direction views to; None = don't zoom;
                 default = the script's "zoom_entity"
                 (saved cameras carry their own zoom - use "zoom" in
                 the camera dict instead)
    zoom_factor  default = the script's "zoom_factor"
    at           also set the scene state (body transparency, current)
                 to a moment of the script: seconds, a scene name
                 (its start) or "scene:end". None = leave the scene
                 as it is now and only move the camera.
    size         snapshot size in pixels (longest side)

    Returns the snapshot path.
    """
    if zoom_entity is USE_SCRIPT:
        zoom_entity = animation.get("zoom_entity")
    if zoom_factor is USE_SCRIPT:
        zoom_factor = animation.get("zoom_factor", 1.0)

    t = _resolve_time(animation, at)

    # --- camera: the same path render_animation takes
    track = build_view_track(animation, view)
    entity = find_entity(zoom_entity) if zoom_entity else None

    if track is None:
        tag = "GUIVIEW"
    else:
        if len(track) > 1 and t is None:
            raise ValueError("For a moving view, pass at=... to pick the moment.")
        state = view_at(track, t or 0.0)
        tag = state["tag"]
        rig = CameraRig(track, entity, zoom_factor)
        rig.prepare()
        rig.apply(state)

    # --- optional scene state at that moment of the script
    state_text = "scene unchanged"
    if t is not None:
        f = _frame_at(animation, view, t)
        if animation.get("body_entity") and f["body_transparency"] is not None:
            find_entity(animation["body_entity"]).Transparency = f["body_transparency"]
        if animation.get("electrode_transparency") is not None:
            from animation_capture import apply_electrode_transparency
            apply_electrode_transparency(animation["config"], animation["electrode_transparency"],
                                         verbose=False)
        set_stimulation_current(
            sim_name=animation["config"],
            current_mA=f["current_mA"],
            diameter_um=animation.get("diameter_um"),
            control_projection=True,
            control_hotspots=animation.get("show_hotspots", True) is not False,
            projection_simulation_name=animation.get(
                "projection_simulation_name",
                default_projection_name(animation['config']),
            ),
            verbose=False,
        )
        ShroudControl(animation).apply(f.get("shroud_visible"), f.get("select_shroud_hotspots"),
                                       f.get("shroud_transparency"))
        if animation.get("hide_default_scalar_bar", True):
            hide_default_scalar_bars(_projection_context(animation), verify=False)
        tr = f["body_transparency"]
        state_text = (
            f"{f['scene']} @ {t:.2f}s: {f['current_mA']:.1f} mA, "
            f"transparency {'n/a' if tr is None else f'{tr:.3f}'}"
            + ("" if f.get("shroud_visible") is None else f", shroud {'shown' if f['shroud_visible'] else 'hidden'}")
        )

    main_frame = XCoreUI.GetUIApp().MainFrame
    main_frame.UpdateView()

    out_dir = _view_test_dir(animation) if not _quiet else os.path.join(
        animation_paths(animation)[1], animation["name"], "_view_tests"
    )

    if warmup:
        waited, probes, stable = wait_for_stable_view(
            os.path.join(out_dir, "_probes"), main_frame=main_frame,
            min_probes=8, min_wait_s=12.0,
        )
        if not stable:
            print(f"Warning: view not stable after {waited:.1f} s - snapshot may be stale.")

    # --- snapshot at the script's aspect ratio
    w, h = int(animation["width"]), int(animation["height"])
    k = float(size) / max(w, h)
    snap_settings = dict(animation, width=max(16, int(w * k)), height=max(16, int(h * k)))

    if track is not None and any(v["kind"] == "camera" for _, v, _ in track):
        zoom_text = "savedcam"
    else:
        zoom_text = "nozoom" if entity is None else f"{_field(zoom_entity)[:24]}-Z{_num(zoom_factor, 1)}"
    file_name = f"viewtest_{_field(tag)}_{zoom_text}.png"
    path = _save_screenshot(out_dir, file_name, snap_settings)

    probe_dir = os.path.join(out_dir, "_probes")
    if os.path.isdir(probe_dir) and not os.listdir(probe_dir):
        os.rmdir(probe_dir)

    if not _quiet:
        # Read back the camera actually in use (pan/zoom numbers).
        now = describe_camera(XRenderer.SaveCamera("_anim_viewtest"))
        print(f"View {tag}   |   {state_text}")
        if t is not None:
            print("Read back: " + scene_state(animation)[1])
        print(f"Camera now: viewpoint {now['viewpoint']}, distance {now['distance']:.4g}")
        if zoom_text != "savedcam":
            print(f"Zoom: {zoom_entity!r} x {zoom_factor}")
        print(f"Saved: {path}")
        print("\nTo use these settings:")
        print(f'    render_animation(..., view={view!r})')
        if zoom_text != "savedcam":
            print(f'    "zoom_entity": {zoom_entity!r},')
            print(f'    "zoom_factor": {zoom_factor},')
        print("To keep this exact framing as a camera: capture_gui_view(\"name\")")
        if show:
            display(IPImage(filename=path, width=min(size, 600)))

    return path


def compare_views(
    animation,
    views=("POST", "LATR", "ANT"),
    zoom_factors=(USE_SCRIPT,),
    zoom_entity=USE_SCRIPT,
    at=None,
    size=512,
    columns=None,
    show=True,
):
    """
    Snapshot every view x zoom_factor combination and tile them into
    one labelled contact sheet (rows = views, columns = zooms unless
    `columns` is given). Same arguments as test_view. For saved
    cameras, the zoom is relative to the camera as saved (relative to
    the script's zoom_factor, so the script's value = as saved).

    Example:
        compare_views(MASTER_ANIMATION, views=["POST", (1, 0.4, 0.3)],
                      zoom_factors=[0.8, 1.0, 1.5])
    """
    if zoom_entity is USE_SCRIPT:
        zoom_entity = animation.get("zoom_entity")
    zooms = [animation.get("zoom_factor", 1.0) if z is USE_SCRIPT else z for z in zoom_factors]

    _view_test_dir(animation)
    tiles = []
    total = len(views) * len(zooms)

    saved = set(saved_view_names())

    for view in views:
        for z in zooms:
            print(f"\rSnapshot {len(tiles) + 1}/{total}: view={view!r} zoom={z}   ", end="")
            v = view
            if isinstance(view, str) and view.upper() not in VIEW_PRESETS and view in saved:
                # Saved cameras carry their own zoom: scale it relative to the camera.
                base = animation.get("zoom_factor", 1.0) or 1.0
                v = {"camera": view, "zoom": float(z) / float(base)}
            path = test_view(
                animation, view=v, zoom_entity=zoom_entity, zoom_factor=z,
                at=at, size=size, show=False, _quiet=True,
            )
            tiles.append((path, f"view={view!r}  zoom={z}"))
    print("")

    columns = columns or len(zooms)
    rows = math.ceil(len(tiles) / columns)
    first = Image.open(tiles[0][0])
    tw, th = first.size
    bar = max(18, th // 14)

    sheet = Image.new("RGB", (columns * tw, rows * (th + bar)), (30, 30, 30))
    draw = ImageDraw.Draw(sheet)
    try:
        font = ImageFont.truetype("arial.ttf", int(bar * 0.6))
    except OSError:
        font = ImageFont.load_default()

    for i, (path, label) in enumerate(tiles):
        r, c = divmod(i, columns)
        x, y = c * tw, r * (th + bar)
        with Image.open(path) as im:
            sheet.paste(im.convert("RGB"), (x, y + bar))
        draw.text((x + 6, y + bar * 0.15), label, fill=(255, 255, 255), font=font)

    out_dir = _view_test_dir(animation)
    stamp = time.strftime("%Y%m%d-%H%M%S")
    sheet_path = os.path.join(out_dir, f"compare_{stamp}.png")
    sheet.save(sheet_path)

    print(f"Contact sheet: {sheet_path}")
    if show:
        display(IPImage(filename=sheet_path, width=min(sheet.width, 1000)))
    return sheet_path


DEFAULT_STAGES = [
    "full_body",            # start: opaque body, shroud hidden, nothing selected
    "zoom_in:mid",          # halfway through the zoom: shroud fading in
    "zoom_in:end",          # zoomed in: shroud at its final transparency
    "pause_at_0mA",         # shroud shown at its transparency, not yet selected
    "ramp_0_100",           # ramp starts (1 mA): shroud + hotspots selected
    "ramp_0_100:end",       # 100 mA
    "hold_500mA",           # 500 mA
]


def check_stages(animation, view=SCRIPT_VIEW, stages=DEFAULT_STAGES, size=512, columns=3, show=True):
    """
    Walk through key moments of the script and, at each one, set the
    scene exactly as a render would (camera, body, current, shroud,
    selection, default scale bar off), take a snapshot and read back
    the real state. Prints a table and makes one labelled contact
    sheet - a pre-flight check before a long render.

    stages: scene names (their first frame), "scene:mid", "scene:end",
            or seconds.
    """
    results = []
    for k, at in enumerate(stages, start=1):
        print(f"\rStage {k}/{len(stages)}: {at}   ", end="")
        path = test_view(animation, view=view, at=at, size=size, show=False, _quiet=True)
        t = _resolve_time(animation, at)
        f = _frame_at(animation, view, t)
        st, summary = scene_state(animation)
        expected_sel = bool(f.get("select_shroud_hotspots"))
        sel_ok = (st.get("shroud", {}).get("selected", expected_sel) == expected_sel
                  and (st["hotspots"]["selected"] == st["hotspots"]["total"]) == expected_sel
                  if st["hotspots"]["total"] else True)
        bar_ok = not any(v is True for v in st["default_scalar_bar"].values())
        results.append((at, f, st, summary, path, sel_ok, bar_ok))
    print("\n")

    for at, f, st, summary, path, sel_ok, bar_ok in results:
        flags = ("" if sel_ok else "  <-- SELECTION NOT AS SCRIPTED") + ("" if bar_ok else "  <-- DEFAULT BAR ON")
        print(f"{str(at):<16} {f['scene']:<14} {f['current_mA']:6.1f} mA  {summary}{flags}")

    # contact sheet
    with Image.open(results[0][4]) as im:
        tw, th = im.size
    bar = max(18, th // 12)
    rows = math.ceil(len(results) / columns)
    sheet = Image.new("RGB", (columns * tw, rows * (th + 2 * bar)), (30, 30, 30))
    draw = ImageDraw.Draw(sheet)
    try:
        font = ImageFont.truetype("arial.ttf", int(bar * 0.55))
    except OSError:
        font = ImageFont.load_default()
    for k, (at, f, st, summary, path, sel_ok, bar_ok) in enumerate(results):
        r, c = divmod(k, columns)
        x, y = c * tw, r * (th + 2 * bar)
        with Image.open(path) as im:
            sheet.paste(im.convert("RGB"), (x, y + 2 * bar))
        sh = st.get("shroud", {})
        line1 = f"{at}  |  {f['current_mA']:.0f} mA"
        line2 = (f"shroud {'on' if sh.get('visible') else 'off'}"
                 f"{' SEL' if sh.get('selected') else ''}  |  "
                 f"hotspots sel {st['hotspots']['selected']}/{st['hotspots']['total']}"
                 f"{'' if bar_ok else '  | BAR ON'}")
        colour = (255, 255, 255) if (sel_ok and bar_ok) else (255, 90, 90)
        draw.text((x + 6, y + 2), line1, fill=colour, font=font)
        draw.text((x + 6, y + bar), line2, fill=colour, font=font)

    out = os.path.join(_view_test_dir(animation), f"stages_{time.strftime('%Y%m%d-%H%M%S')}.png")
    sheet.save(out)
    print(f"\nStage sheet: {out}")
    if show:
        display(IPImage(filename=out, width=min(sheet.width, 1100)))
    return results


# ============================================================
# EXAMPLES (run from a notebook cell)
# ============================================================

# PRE-FLIGHT before a render: snapshot + read-back at 6 key moments
# (shroud hidden/shown/selected, hotspots selected, default bar off):
# check_stages(MASTER_ANIMATION)
# check_stages(MASTER_ANIMATION, view=FRONT_VIEW)

# One moment, with the read-back printed:
# test_view(MASTER_ANIMATION, at="ramp_0_100")      # selection should be ON here
# test_view(MASTER_ANIMATION, at="pause_at_0mA")    # shroud shown, NOT selected yet

# What is selected / visible right now (no changes made):
# scene_state(MASTER_ANIMATION)[1]

# Frame a shot by hand in the GUI (rotate, pan, zoom), then save it:
# capture_gui_view("back_spine")

# Check it / use it:
# test_view(MASTER_ANIMATION, view="back_spine", at="ramp_current:end")
# render_animation(MASTER_ANIMATION, view="back_spine", overwrite=True)

# Same camera, 1.5x closer and shifted (model units):
# test_view(MASTER_ANIMATION, view={"camera": "back_spine", "zoom": 1.5, "pan": (0, 0, 20)})

# Move between two saved cameras during the fade (angle, pan and zoom all glide):
# test_view(MASTER_ANIMATION, view=[("fade_body", "full_body_back"),
#                                   ("fade_body:end", "back_spine")], at=3.5)

# Presets still work, with the script's zoom_entity/zoom_factor:
# test_view(MASTER_ANIMATION, view="POST", zoom_factor=1.5)

# Grid of options (saved cameras and presets can be mixed):
# compare_views(MASTER_ANIMATION, views=["POST", "back_spine", (1, 0.5, 0.3)],
#               zoom_factors=[0.8, 1.0, 1.5], at=13.5)

# What's saved?
# saved_view_names()