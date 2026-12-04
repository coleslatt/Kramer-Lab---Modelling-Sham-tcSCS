# ============================================================
# ANIMATION: SCRIPT-DRIVEN FRAME CAPTURE
#
# An animation is written like a movie script: an ordered list
# of scenes. Each scene lasts a set time and says what changes
# during it (body transparency and/or stimulation current).
# Anything a scene doesn't mention carries over unchanged.
#
# The camera is chosen when rendering, with render_animation's
# `view` argument (default "POST" = from behind): a preset, a
# direction, a camera saved from the GUI (capture_gui_view), or a
# list of keyframes to move between any of these.
#
# The script is rendered frame by frame:
#     set state + camera -> redraw -> screenshot -> next frame
# Timing comes from the frame count, not wall-clock time, so a
# slow render never makes the animation stutter.
#
# Output (folders are created only if they don't exist):
#   <RESULTS_ROOT>/<config>/Animations/<name>/<view label>/
#       frames/<descriptive frame names, see FRAME NAMES>
#       manifest.csv   one row per frame
#   Preview renders (only_scenes / frame_step / max_frames) go to
#   "<view label>_preview" so they never mix with a full render.
#
# Requires: run the "Current Slider: Function Definitions" cell
# first (set_stimulation_current, refresh_gui, ...).
# ============================================================

import csv
import json
import glob
import math
import os
import re
import shutil
import time

import XCoreUI
from PIL import Image, ImageChops, ImageStat
import s4l_v1.document as document
import s4l_v1.model as model
import s4l_v1.renderer as renderer
from s4l_v1.model import Vec3


RESULTS_ROOT = (
    r"C:\Users\kramerlab\Documents\ZMT\Sim4Life\9.2"
    r"\Simulation_Results\Publication_Results_Final"
)

from current_slider import (
    set_stimulation_current, refresh_gui, prepare_projection_animation,
    parse_hotspot_name, get_hotspot_spheres, PROJECTION_REFERENCE_CURRENT_MA,
    default_projection_name,
)


# ============================================================
# EASING (u runs 0 -> 1)
# ============================================================

EASINGS = {
    "linear": lambda u: u,
    "ease_in_out": lambda u: 0.5 - 0.5 * math.cos(math.pi * u),
    "ease_in": lambda u: 1.0 - math.cos(0.5 * math.pi * u),
    "ease_out": lambda u: math.sin(0.5 * math.pi * u),
}

# State keys a scene may animate, as (start, end) tuples.
ANIMATED_KEYS = ("body_transparency", "current_mA", "shroud_transparency")

# State keys a scene sets to one value for the whole scene
# (carried over to later scenes until changed).
SET_KEYS = ("shroud_visible", "select_shroud_hotspots")


# ============================================================
# SHROUD + SELECTION
#
# "shroud_visible"          True/False: the shroud entity (script:
#                           "shroud_entity") shown, or hidden.
# "shroud_transparency"     its Transparency while shown; a scene can
#                           animate it as (start, end), e.g. a fade-in
#                           (0.0, 0.9). Without one, the script's
#                           "shroud_transparency" value is used.
# "select_shroud_hotspots"  True/False: the shroud AND this config's
#                           hotspot spheres (script diameter) selected,
#                           exactly as by hand:
#                               shroud = model.AllEntities['shroud block']
#                               shroud.Selected = True
#
# The selection is re-applied on every rendered frame (the
# projection refresh changes the Analysis-tree selection) and read
# back, so a selection that doesn't stick is reported.
# ============================================================

def find_entity(name):
    """model.AllEntities[name]; falls back to a case-insensitive match."""
    try:
        return model.AllEntities[name]
    except Exception:
        pass
    matches = [e for e in model.AllEntities() if str(getattr(e, "Name", "")).lower() == name.lower()]
    if len(matches) == 1:
        return matches[0]
    raise KeyError(f"No model entity named '{name}'" + (" (several case-insensitive matches)" if matches else ""))


class ShroudControl:
    def __init__(self, animation):
        self.animation = animation
        self.entity = find_entity(animation["shroud_entity"]) if animation.get("shroud_entity") else None
        self.transparency = float(animation.get("shroud_transparency", 0.9))
        self._hotspots = None
        self.reported = False

    def hotspots(self):
        if self.animation.get("show_hotspots", True) is False:
            return []   # sphere-free render: nothing to select
        if self._hotspots is None:
            self._hotspots = [
                ent for ent, _ in get_hotspot_spheres(
                    self.animation["config"], self.animation.get("diameter_um")
                )
            ]
        return self._hotspots

    def apply(self, visible, selected=None, transparency=None):
        if self.entity is not None and visible is not None:
            if visible:
                self.entity.Visible = True
                self.entity.Transparency = self.transparency if transparency is None else float(transparency)
            else:
                self.entity.Visible = False

        if selected is None:
            return
        targets = ([self.entity] if self.entity is not None else []) + self.hotspots()
        for ent in targets:
            ent.Selected = bool(selected)

        if selected and not self.reported:
            self.reported = True
            ok = self.check()
            if not ok["all_selected"]:
                print(f"\nWARNING: selection did not stick - {ok['summary']}")

    def check(self):
        """Read back what is selected right now."""
        shroud_sel = None if self.entity is None else bool(self.entity.Selected)
        hs = self.hotspots()
        hs_sel = sum(1 for e in hs if bool(e.Selected))
        summary = (f"shroud selected: {shroud_sel}, "
                   f"hotspots selected: {hs_sel}/{len(hs)}")
        return {"all_selected": shroud_sel in (None, True) and hs_sel == len(hs),
                "summary": summary}


def default_scalar_bars(context):
    """{viewer key: ScalarBarVisible} for the projection viewers."""
    out = {}
    for key in ("surface_viewer", "trajectory_viewer"):
        try:
            out[key] = bool(context[key].Visualization.ScalarBarVisible)
        except Exception as e:
            out[key] = f"unreadable ({e})"
    return out


def hide_default_scalar_bars(context, verify=True):
    """
    Hide Sim4Life's own scale bar on both projection viewers, push
    the change (UpdateAttributes) and read it back.
    """
    for key in ("surface_viewer", "trajectory_viewer"):
        viewer = context[key]
        try:
            viewer.Visualization.ScalarBarVisible = False
            try:
                viewer.UpdateAttributes()
            except Exception:
                pass
        except Exception as e:
            print(f"Note: could not hide the default scale bar on {key}: {e}")
    state = default_scalar_bars(context)
    if verify and any(v is True for v in state.values()):
        raise RuntimeError(f"Default scale bar still on after hiding it: {state}")
    return state


# ============================================================
# CAMERA VIEWS
#
# Two kinds of view can be used anywhere a `view` is accepted:
#
# 1. Direction presets / vectors (renderer.SetViewDirection, then
#    renderer.ZoomToEntity on the script's "zoom_entity").
#    Directions are where the camera LOOKS. +x points out of the
#    body's front, so looking along +x shows the back.
#
# 2. Saved GUI cameras (XRenderer.SaveCamera). Frame a shot by
#    hand in the GUI, then capture_gui_view("name"). The camera
#    keeps everything: angle, pan (Viewpoint) and zoom (Distance).
#    Saved cameras are written to XML in CAMERA_DIR so they
#    survive restarts and work for every config.
#
# Moves between keyframes use XRenderer.InterpolateCameras, so
# angle, pan and zoom all change smoothly together.
# ============================================================

import XRenderer

VIEW_PRESETS = {
    "POST": (1.0, 1e-5, 0.0),        # from behind (default)
    "ANT":  (-1.0, 1e-5, 0.0),       # from the front
    "LATR": (0.0, 1.0, 0.0),         # side-on (your XZ captures)
    "LATL": (0.0, -1.0, 0.0),        # opposite side
    "SUP":  (-0.001, 0.0001, -1.0),  # from above (your XY captures)
}

DEFAULT_VIEW = "POST"

# Default for every `view` argument: use the script's "view" entry
# (MASTER_ANIMATION["view"]), or DEFAULT_VIEW if the script has none.
SCRIPT_VIEW = "<script view>"

CAMERA_DIR = os.path.join(RESULTS_ROOT, "Animation_Cameras")

_INTERPOLATION_STEPS = 1001   # resolution of camera moves


# ------------------------------------------------------------
# Saved GUI cameras
# ------------------------------------------------------------

def _camera_tag(name):
    return re.sub(r"[^A-Za-z0-9]", "", str(name)) or "CAM"


def _camera_xml(name):
    return os.path.join(CAMERA_DIR, f"{name}.xml")


def saved_view_names():
    """Names of saved cameras: XML files in CAMERA_DIR + this session's cameras."""
    names = set()
    if os.path.isdir(CAMERA_DIR):
        names.update(
            os.path.splitext(f)[0] for f in os.listdir(CAMERA_DIR) if f.lower().endswith(".xml")
        )
    try:
        names.update(n for n in XRenderer.ListCameras() if not n.startswith("_anim"))
    except Exception:
        pass
    return sorted(names)


def load_saved_view(name):
    """Return the CameraSettings saved under `name` (XML file first, then session)."""
    path = _camera_xml(name)
    if os.path.exists(path):
        return XRenderer.XmlReadCamera(path)
    if name in XRenderer.ListCameras():
        return XRenderer.GetCamera(name)
    raise ValueError(
        f"No saved camera '{name}'. Saved cameras: {', '.join(saved_view_names()) or 'none'}"
    )


def describe_camera(cam):
    """Plain-Python summary of a CameraSettings object."""
    return {
        "viewpoint": str(cam.Viewpoint),          # orbit centre: changes when you pan
        "distance": float(cam.Distance),          # changes when you zoom
        "view_direction": list(cam.ViewDirection),  # orientation (4 numbers)
        "perspective": bool(cam.PerspectiveMode),
    }


def capture_gui_view(name, overwrite=False):
    """
    Save the camera exactly as it is in the GUI right now (angle,
    pan and zoom) under `name`, and write it to CAMERA_DIR/<name>.xml.

    Then use it anywhere a view is accepted: view="name".
    """
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_\-]*", name):
        raise ValueError("Use letters, digits, '-' or '_' for camera names.")
    if name.upper() in VIEW_PRESETS:
        raise ValueError(f"'{name}' is a preset name - pick another.")

    path = _camera_xml(name)
    if os.path.exists(path) and not overwrite:
        raise FileExistsError(f"Camera '{name}' already saved:\n{path}\nPass overwrite=True to replace it.")

    cam = XRenderer.SaveCamera(name)
    ensure_folder(CAMERA_DIR, "Cameras folder")
    XRenderer.XmlWriteCamera(cam, path)

    d = describe_camera(cam)
    print(f"Saved camera '{name}' -> {path}")
    print(f"  viewpoint (pan):  {d['viewpoint']}")
    print(f"  distance (zoom):  {d['distance']:.4g}")
    print(f"  orientation:      {[round(v, 5) for v in d['view_direction']]}")
    print(f'\nUse it with: view="{name}"   (frame names will show "{_camera_tag(name)}")')
    return cam


def show_saved_view(name, animate=False):
    """Move the GUI camera to a saved camera (handy for checking it)."""
    XRenderer.RestoreCamera(load_saved_view(name), animate)
    XRenderer.UpdateRenderer()
    XCoreUI.GetUIApp().MainFrame.UpdateView()
    _pump_gui_for(0.5)


def delete_saved_view(name):
    """Remove a saved camera's XML file."""
    path = _camera_xml(name)
    if os.path.exists(path):
        os.remove(path)
        print(f"Deleted {path}")
    else:
        print(f"No saved camera file for '{name}'.")


# ------------------------------------------------------------
# View specs
# ------------------------------------------------------------

def _unit(v):
    x, y, z = (float(c) for c in v)
    n = math.sqrt(x * x + y * y + z * z)
    if n == 0:
        raise ValueError("View direction cannot be (0, 0, 0).")
    return (x / n, y / n, z / n)


def _direction_tag(d):
    """Tag for a custom direction, e.g. V+1p00+0p00+0p00."""
    return "V" + "".join(f"{c:+.2f}".replace(".", "p") for c in d)


def resolve_view(spec):
    """
    Normalise one view to a dict with a "kind" and a "tag".

        "POST"                              preset direction
        (1, 0, 0)                           custom direction
        {"direction": (1, 0, 0), "tag": "BACK"}
        "back_spine"                        saved GUI camera
        {"camera": "back_spine",            saved camera, adjusted:
         "zoom": 1.5,                         closer (>1) / further (<1)
         "pan": (0, 0, 20),                   shift the orbit centre
         "facing": "ANT",                     look from another side, keeping
                                              the same pan + zoom (preset or
                                              (x, y, z) direction)
         "tag": "spineClose"}                 (model units)
    """
    if isinstance(spec, str):
        key = spec.upper()
        if key in VIEW_PRESETS:
            return {"kind": "direction", "direction": _unit(VIEW_PRESETS[key]), "tag": key}
        if spec in saved_view_names():
            return {"kind": "camera", "name": spec, "zoom": 1.0, "pan": None, "tag": _camera_tag(spec)}
        raise ValueError(
            f"Unknown view '{spec}'. Presets: {', '.join(VIEW_PRESETS)}. "
            f"Saved cameras: {', '.join(saved_view_names()) or 'none'}"
        )

    if isinstance(spec, dict) and "camera" in spec:
        load_saved_view(spec["camera"])  # fail early if missing
        zoom = float(spec.get("zoom", 1.0))
        pan = tuple(float(c) for c in spec["pan"]) if spec.get("pan") else None
        facing, facing_tag = None, ""
        if spec.get("facing") is not None:
            f = resolve_view(spec["facing"])
            if f["kind"] != "direction":
                raise ValueError('"facing" must be a preset (e.g. "ANT") or an (x, y, z) direction.')
            facing, facing_tag = f["direction"], f["tag"]
        tag = spec.get("tag")
        if not tag:
            tag = _camera_tag(spec["camera"])
            if zoom != 1.0:
                tag += "Z" + f"{zoom:.2f}".replace(".", "p")
            if pan:
                tag += "P"
            tag += facing_tag
        return {"kind": "camera", "name": spec["camera"], "zoom": zoom, "pan": pan,
                "facing": facing, "tag": re.sub(r"[^A-Za-z0-9]", "", tag)}

    if isinstance(spec, dict):
        direction = _unit(spec["direction"])
        tag = spec.get("tag") or _direction_tag(direction)
        return {"kind": "direction", "direction": direction, "tag": re.sub(r"[^A-Za-z0-9]", "", tag)}

    direction = _unit(spec)
    return {"kind": "direction", "direction": direction, "tag": _direction_tag(direction)}


def _same_view(a, b):
    keys = ("kind", "direction", "name", "zoom", "pan", "facing")
    return all(a.get(k) == b.get(k) for k in keys)


def _scene_steps(scene):
    """Current values for a stepped scene ("step_mA"), excluding the start."""
    a, b = (float(v) for v in scene["current_mA"])
    step = abs(float(scene["step_mA"]))
    n = max(1, int(round(abs(b - a) / step)))
    return [a + (b - a) * k / n for k in range(1, n + 1)]


def _scene_frame_count(scene, fps):
    """Frames in a scene: one per current step (stepped scenes) or duration x fps."""
    if "step_mA" in scene:
        return len(_scene_steps(scene)) * max(1, int(scene.get("frames_per_step", 1)))
    return max(1, int(round(float(scene["duration_s"]) * fps)))


def _scene_start_times(animation):
    fps = float(animation["fps"])
    t, starts = 0.0, {}
    for scene in animation["scenes"]:
        n = _scene_frame_count(scene, fps)
        starts[scene["name"]] = (t, t + n / fps)
        t += n / fps
    return starts


def build_view_track(animation, view):
    """
    Turn a `view` argument into keyframes [(time_s, view_dict, easing)].

    view may be:
        None               keep the GUI camera as it is
        one view           (any form resolve_view accepts) for the whole animation
        [(time, view), (time, view, easing), ...]
                           move between views. time is seconds from the
                           start, a scene name (= its start) or "scene:end".
                           Easing applies to the move INTO that keyframe
                           (default "ease_in_out").
    """
    if isinstance(view, str) and view == SCRIPT_VIEW:
        view = animation.get("view", DEFAULT_VIEW)

    if view is None:
        return None

    if not isinstance(view, list):
        return [(0.0, resolve_view(view), "linear")]

    scene_times = _scene_start_times(animation)
    track = []

    for entry in view:
        when, spec = entry[0], entry[1]
        easing = entry[2] if len(entry) > 2 else "ease_in_out"

        if isinstance(when, str):
            name, _, edge = when.partition(":")
            if name not in scene_times:
                raise ValueError(f"View keyframe refers to unknown scene '{name}'.")
            when = scene_times[name][1 if edge == "end" else 0]

        track.append((float(when), resolve_view(spec), easing))

    track.sort(key=lambda k: k[0])
    return track


def view_at(track, t):
    """
    Camera state at time t:
        {"a": keyframe index, "b": next index or None (static),
         "u": 0..1 progress of the move, "tag": ..., "key": ...}
    """
    def static(i):
        return {"a": i, "b": None, "u": 0.0, "tag": track[i][1]["tag"], "key": (i,)}

    if t <= track[0][0]:
        return static(0)

    for i, ((t0, v0, _), (t1, v1, easing)) in enumerate(zip(track, track[1:])):
        if t0 <= t <= t1:
            if t == t0:
                return static(i)
            if t1 == t0 or t == t1 or _same_view(v0, v1):
                return static(i + 1)
            u = EASINGS[easing]((t - t0) / (t1 - t0))
            return {
                "a": i, "b": i + 1, "u": u,
                "tag": f"{v0['tag']}to{v1['tag']}{int(round(100 * u)):03d}",
                "key": (i, i + 1, round(u, 6)),
            }

    return static(len(track) - 1)


def view_label(track):
    """Folder label for a view track: POST, or POSTtobackspine."""
    if track is None:
        return "GUIVIEW"
    tags = []
    for _, v, _ in track:
        if not tags or tags[-1] != v["tag"]:
            tags.append(v["tag"])
    return "to".join(tags)


# ------------------------------------------------------------
# Applying views
# ------------------------------------------------------------

def _apply_direction(direction, zoom_entity=None, zoom_factor=1.0):
    """Point the camera along `direction` and (optionally) fit an entity."""
    renderer.SetViewDirection(Vec3(*direction))
    if zoom_entity is not None:
        renderer.ZoomToEntity(zoom_entity, zoom_factor)
    refresh_gui()


def apply_camera(direction, zoom_entity=None, zoom_factor=1.0):
    """Kept for compatibility: same as _apply_direction."""
    _apply_direction(direction, zoom_entity, zoom_factor)


def _adjusted_camera(cam, spec):
    """Copy of a saved camera with zoom/pan/facing adjustments applied."""
    if spec.get("zoom", 1.0) == 1.0 and not spec.get("pan") and spec.get("facing") is None:
        return cam
    cam = cam.Clone()
    if spec.get("facing") is not None:
        # Same orbit centre (pan) and distance (zoom), new direction.
        # right = (0, 0, 0) lets Sim4Life pick the "up" orientation,
        # as renderer.SetViewDirection does for the presets.
        viewpoint, distance = cam.Viewpoint, float(cam.Distance)
        cam.SetViewDirection(Vec3(*spec["facing"]), Vec3(0, 0, 0))
        cam.Viewpoint, cam.Distance = viewpoint, distance
    if spec.get("zoom", 1.0) != 1.0:
        cam.Distance = float(cam.Distance) / float(spec["zoom"])
    if spec.get("pan"):
        cam.Viewpoint = cam.Viewpoint + Vec3(*spec["pan"])
    return cam


class CameraRig:
    """
    Applies a view track frame by frame.

    Static direction views use SetViewDirection + ZoomToEntity
    directly. Anything involving a saved camera or a move is
    turned into CameraSettings keyframes and applied with
    XRenderer.RestoreCamera (moves via XRenderer.InterpolateCameras).
    """

    def __init__(self, track, zoom_entity=None, zoom_factor=1.0):
        self.track = track
        self.zoom_entity = zoom_entity
        self.zoom_factor = zoom_factor
        self._cams = {}
        self._moves = {}
        self.uses_cameras = track is not None and (
            any(v["kind"] == "camera" for _, v, _ in track)
            or any(not _same_view(a[1], b[1]) for a, b in zip(track, track[1:]))
        )

    def prepare(self):
        """Build a CameraSettings for every keyframe (camera mode only)."""
        if not self.uses_cameras:
            return
        for i, (_, spec, _) in enumerate(self.track):
            if spec["kind"] == "camera":
                cam = _adjusted_camera(load_saved_view(spec["name"]), spec)
            else:
                # Fit the direction view in the GUI, then record it.
                _apply_direction(spec["direction"], self.zoom_entity, self.zoom_factor)
                XRenderer.UpdateRenderer()
                cam = XRenderer.SaveCamera(f"_anim_key{i}_{spec['tag']}")
            self._cams[i] = cam

    def camera_at(self, state):
        if state["b"] is None:
            return self._cams[state["a"]]
        pair = (state["a"], state["b"])
        if pair not in self._moves:
            self._moves[pair] = XRenderer.InterpolateCameras(
                self._cams[pair[0]], self._cams[pair[1]], _INTERPOLATION_STEPS
            )
        steps = self._moves[pair]
        return steps[int(round(state["u"] * (len(steps) - 1)))]

    def apply(self, state):
        if self.uses_cameras:
            XRenderer.RestoreCamera(self.camera_at(state), False)
        else:
            spec = self.track[state["a"]][1]
            _apply_direction(spec["direction"], self.zoom_entity, self.zoom_factor)
        XRenderer.UpdateRenderer()
        refresh_gui()


# ============================================================
# FRAME NAMES
#
# Every frame name records what was on screen, so frames can be
# re-sorted, filtered or re-encoded later without the manifest:
#
#   DV-U_master_f00123_POST_D15_ramp-current_I0250p00mA_T0p0000.png
#   |    |      |      |    |   |            |          |
#   |    |      |      |    |   |            |          body transparency (4 decimals)
#   |    |      |      |    |   |            current (mA), "p" = decimal point
#   |    |      |      |    |   scene
#   |    |      |      |    fibre diameter of the hotspots (Dall = all)
#   |    |      |      camera: preset tag, custom direction (V+1p00+0p00+0p00),
#   |    |      |      or a move in progress (POSTtoLATR040 = 40% of the way)
#   |    |      frame number on the full timeline (so names sort in
#   |    |      playback order; a preview of a later scene starts mid-way)
#   |    animation name
#   config
#
# Fields are separated by "_" (underscores inside a field become
# "-"). "p" replaces "." because SaveScreenCapture may treat a
# dot in the prefix as an extension.
# ============================================================

FRAME_NAME_PATTERN = re.compile(
    r"^(?P<config>[^_]+)_(?P<animation>[^_]+)_f(?P<frame>\d+)_(?P<view>[^_]+)"
    r"_D(?P<diameter>\d+|all)_(?P<scene>[^_]+)"
    r"_I(?P<current_mA>\d+p\d+)mA_T(?P<transparency>\d+p\d+|NA)\.png$"
)


def _field(text):
    """Make text safe as one filename field."""
    text = str(text).strip().replace("_", "-").replace(" ", "-")
    text = re.sub(r"[^A-Za-z0-9+\-]", "", text)
    return re.sub(r"-{2,}", "-", text) or "NA"


def _num(value, int_digits, decimals=2):
    """1.5 -> '0001p50' style fixed-width number."""
    text = f"{float(value):0{int_digits + decimals + 1}.{decimals}f}"
    return text.replace(".", "p")


def frame_file_name(animation, frame_index, scene, current_mA, transparency, view_tag):
    diameter = animation.get("diameter_um")
    return (
        f"{_field(animation['config'])}"
        f"_{_field(animation['name'])}"
        f"_f{int(frame_index):05d}"
        f"_{_field(view_tag)}"
        f"_D{'all' if diameter is None else int(diameter)}"
        f"_{_field(scene)}"
        f"_I{_num(current_mA, 4)}mA"
        f"_T{'NA' if transparency is None else _num(transparency, 1, 4)}"
        f".png"
    )


def parse_frame_name(file_name):
    """
    Decode a frame name back into its fields, or None if it isn't
    a frame. Example:

        parse_frame_name("DV-U_master_f00123_POST_D15_ramp-current_I0250p00mA_T0p0000.png")
        -> {"config": "DV-U", "animation": "master", "view": "POST",
            "diameter_um": 15, "frame": 123, "scene": "ramp-current",
            "current_mA": 250.0, "transparency": 0.0}
    """
    match = FRAME_NAME_PATTERN.match(os.path.basename(file_name))
    if match is None:
        return None

    d = match.groupdict()
    return {
        "config": d["config"],
        "animation": d["animation"],
        "view": d["view"],
        "diameter_um": None if d["diameter"] == "all" else int(d["diameter"]),
        "frame": int(d["frame"]),
        "scene": d["scene"],
        "current_mA": float(d["current_mA"].replace("p", ".")),
        "transparency": (
            None if d["transparency"] == "NA"
            else float(d["transparency"].replace("p", "."))
        ),
    }


def list_frame_files(frames_dir):
    """All frame PNGs in a folder, in playback order."""
    found = []
    for path in glob.glob(os.path.join(frames_dir, "*.png")):
        info = parse_frame_name(path)
        if info is not None:
            found.append((info["frame"], path))
    return [path for _, path in sorted(found)]


# ============================================================
# FOLDERS
# ============================================================

def ensure_folder(path, label="Folder"):
    """Create `path` only if it doesn't already exist."""
    if os.path.isdir(path):
        print(f"{label} exists:  {path}")
    else:
        os.makedirs(path)
        print(f"{label} created: {path}")
    return path


def animation_paths(animation, view=SCRIPT_VIEW, preview=False):
    """
    Return (config_dir, animations_dir, render_dir, frames_dir).
    No side effects. render_dir = Animations/<name>/<view label>.
    """
    label = view_label(build_view_track(animation, view))
    if preview:
        label += "_preview"
    config_dir = os.path.join(RESULTS_ROOT, animation["config"])
    animations_dir = os.path.join(config_dir, "Animations")
    render_dir = os.path.join(animations_dir, animation["name"], label)
    frames_dir = os.path.join(render_dir, "frames")
    return config_dir, animations_dir, render_dir, frames_dir


def animation_folders(animation, view=SCRIPT_VIEW, preview=False):
    """
    Create Animations/<name>/<view label>/frames inside the config's
    results folder, only where folders don't exist yet. The config
    folder itself must already exist. Returns (render_dir, frames_dir).
    """
    config_dir, animations_dir, render_dir, frames_dir = animation_paths(
        animation, view, preview
    )

    if not os.path.isdir(config_dir):
        raise FileNotFoundError(
            f"Results folder for config '{animation['config']}' "
            f"not found:\n{config_dir}"
        )

    ensure_folder(animations_dir, "Animations folder")
    ensure_folder(os.path.dirname(render_dir), "Animation folder")
    ensure_folder(render_dir, "View folder")
    ensure_folder(frames_dir, "Frames folder")

    return render_dir, frames_dir


# ============================================================
# SCRIPT -> FRAME PLAN
# ============================================================

def plan_frames(animation, view=SCRIPT_VIEW):
    """
    Expand the script into one state dict per frame.

    Each scene gets round(duration_s * fps) frames (at least 1).
    Animated values reach their end value on the scene's last
    frame; the start value was already shown by the previous
    frame (or the initial state).

    Stepped scenes ("step_mA") instead get one frame per current
    step (x "frames_per_step"), e.g. current_mA (0, 100) with
    step_mA 1 -> exactly 1, 2, 3, ... 100 mA.
    """
    fps = float(animation["fps"])
    track = build_view_track(animation, view)

    state = {"body_transparency": None, "current_mA": 0.0,
             "shroud_visible": None, "select_shroud_hotspots": None,
             "shroud_transparency": None}
    state.update(animation.get("initial", {}))

    frames = []

    for scene in animation["scenes"]:
        n = _scene_frame_count(scene, fps)
        ease = EASINGS[scene.get("easing", "linear")]

        for key in SET_KEYS:
            if key in scene:
                state[key] = scene[key]

        start = dict(state)
        targets = {k: scene[k] for k in ANIMATED_KEYS if k in scene}

        for key, value in targets.items():
            if not (isinstance(value, (tuple, list)) and len(value) == 2):
                raise ValueError(
                    f"Scene '{scene['name']}': {key} must be (start, end)."
                )

        stepped = None
        if "step_mA" in scene:
            if "current_mA" not in scene:
                raise ValueError(f"Scene '{scene['name']}': step_mA needs current_mA (start, end).")
            hold = max(1, int(scene.get("frames_per_step", 1)))
            stepped = [c for c in _scene_steps(scene) for _ in range(hold)]

        for k in range(n):
            u = ease((k + 1) / n)
            frame_state = dict(start)

            for key, (a, b) in targets.items():
                frame_state[key] = float(a) + (float(b) - float(a)) * u

            if stepped is not None:
                frame_state["current_mA"] = stepped[k]

            frame_state["scene"] = scene["name"]
            frames.append(frame_state)

        for key, (a, b) in targets.items():
            state[key] = float(b)

    for i, f in enumerate(frames):
        f["frame"] = i
        f["time_s"] = i / fps

        if track is None:
            f["view"], f["view_tag"], f["view_key"] = None, "GUIVIEW", None
        else:
            f["view"] = view_at(track, f["time_s"])
            f["view_tag"], f["view_key"] = f["view"]["tag"], f["view"]["key"]

        f["file"] = frame_file_name(
            animation, i, f["scene"], f["current_mA"],
            f["body_transparency"], f["view_tag"],
        )

        prev = frames[i - 1] if i > 0 else None
        f["repeat_of_previous"] = prev is not None and all(
            f[k] == prev[k] for k in ANIMATED_KEYS + SET_KEYS + ("view_key",)
        )

    return frames, track


def print_shot_list(animation, frames, track):
    """Print a per-scene summary of the plan."""
    fps = animation["fps"]
    print(f"Animation: {animation['name']}  ({animation['config']})")
    print(f"{len(frames)} frames at {fps} fps = {len(frames) / fps:.1f} s")
    print(f"Frame size: {animation['width']} x {animation['height']}")

    if track is None:
        print("Camera: current GUI view (not changed)")
    elif len(track) == 1:
        v = track[0][1]
        detail = v["direction"] if v["kind"] == "direction" else f"saved camera '{v['name']}'"
        print(f"Camera: {v['tag']} {detail}")
    else:
        moves = "  ->  ".join(f"{v['tag']} @ {t:.2f}s" for t, v, _ in track)
        print(f"Camera: {moves}")
    print("")

    for scene in animation["scenes"]:
        rows = [f for f in frames if f["scene"] == scene["name"]]
        if not rows:
            continue
        renders = sum(1 for f in rows if not f["repeat_of_previous"])
        first, last = rows[0], rows[-1]

        changes = []
        for key in ANIMATED_KEYS:
            if key in scene:
                changes.append(f"{key} {first[key]:.3g} -> {last[key]:.3g}")
        if first["view_tag"] != last["view_tag"]:
            changes.append(f"camera {first['view_tag']} -> {last['view_tag']}")
        for key in SET_KEYS:
            if key in scene:
                changes.append(f"{key} = {scene[key]}")

        print(
            f"  {scene['name']:<18} {len(rows):>4} frames "
            f"({renders} rendered)  "
            + ("; ".join(changes) if changes else "hold")
        )


# ============================================================
# CAPTURE
# ============================================================

def _pump_gui_for(seconds):
    """Let Sim4Life process GUI events for `seconds` (no hard sleep)."""
    end = time.perf_counter() + max(0.0, float(seconds))
    while True:
        refresh_gui()
        if time.perf_counter() >= end:
            break
        time.sleep(0.001)


def _save_screenshot(frames_dir, file_name, animation, timeout_s=30.0):
    """
    Capture the 3-D view to frames_dir/file_name.

    SaveScreenCapture appends its own counter (e.g. 'name-001.png')
    and returns the file name, so we capture with a unique prefix,
    find the new file, then rename it to the clean frame name.
    """
    prefix = os.path.splitext(file_name)[0]
    final_path = os.path.join(frames_dir, file_name)
    pattern = os.path.join(frames_dir, f"{prefix}*.png")

    before = set(glob.glob(pattern))

    renderer.SaveScreenCapture(
        width=int(animation["width"]),
        height=int(animation["height"]),
        output_folder=frames_dir,
        output_prefix=prefix,
        transparent_background=bool(animation.get("transparent_background", False)),
    )

    deadline = time.perf_counter() + timeout_s
    while True:
        new = sorted(set(glob.glob(pattern)) - before - {final_path})
        if new:
            break
        if time.perf_counter() > deadline:
            raise RuntimeError(f"No screenshot appeared for {prefix} in:\n{frames_dir}")
        _pump_gui_for(0.01)

    os.replace(new[-1], final_path)
    return final_path


# ============================================================
# NOTEBOOK NAMESPACE ACCESS
# Variables defined in notebook cells (electrode_combinations,
# MASTER_ANIMATION, BACK_VIEW, ...) live in the kernel's user
# namespace, which in Sim4Life's kernel is NOT necessarily
# __main__. Look there first, then __main__, then the call stack.
# ============================================================

_MISSING = object()


def notebook_namespace():
    """The notebook's global namespace (IPython user_ns), or __main__'s."""
    try:
        from IPython import get_ipython
        ip = get_ipython()
        if ip is not None:
            return ip.user_ns
    except Exception:
        pass
    import __main__
    return __main__.__dict__


def nb_var(name, default=None):
    """Value of a notebook-level variable, or default if not defined."""
    val = notebook_namespace().get(name, _MISSING)
    if val is not _MISSING:
        return val
    import __main__
    val = getattr(__main__, name, _MISSING)
    if val is not _MISSING:
        return val
    import inspect
    for fr in reversed(inspect.stack()):        # outermost frames first
        g = fr.frame.f_globals
        if name in g and g.get("__name__") != __name__:
            return g[name]
    return default


class RenderStopped(Exception):
    """Raised when a STOP file aborts a render, so the whole notebook cell stops."""


def _stop_files(render_dir):
    """
    STOP files that abort a render: a file named STOP (any case, with
    or without an extension such as .txt) in the render's own folder
    (Animations/<name>/<view>/) or in the config's Animations folder.
    """
    folders = [render_dir, os.path.dirname(os.path.dirname(render_dir))]
    found = []
    for folder in folders:
        if os.path.isdir(folder):
            found += [
                os.path.join(folder, f) for f in os.listdir(folder)
                if os.path.splitext(f)[0].upper() == "STOP" and os.path.isfile(os.path.join(folder, f))
            ]
    return found


def _clear_old_frames(frames_dir, render_dir):
    """Remove frames/manifest written by a previous render."""
    old = list_frame_files(frames_dir)
    for path in old:
        os.remove(path)

    manifest = os.path.join(render_dir, "manifest.csv")
    if os.path.exists(manifest):
        os.remove(manifest)

    if old:
        print(f"Removed {len(old)} old frames.")


# ============================================================
# VIEW STABILITY CHECK
#
# Sim4Life's view can lag behind property changes. In testing,
# the first ~4 captures after the body goes from opaque to
# see-through came out with the body missing (the renderer
# switching to its transparency mode). So we warm up before the
# first frame AND whenever the body crosses opaque / see-through /
# invisible.
#
# Rather than only guess a delay, we look: take small probe
# screenshots until consecutive probes are identical, i.e. the
# view has caught up with the state we just set.
#
# A view that is stuck on the OLD state also gives identical
# probes, so the check only counts after a minimum number of
# probes and seconds (defaults are above the ~4-capture lag
# seen in testing). Raise them if the first frames are stale.
# ============================================================

def _probe_screenshot(probe_dir, index, size):
    prefix = f"probe_{index:05d}"
    pattern = os.path.join(probe_dir, f"{prefix}*.png")
    for old in glob.glob(pattern):
        os.remove(old)

    renderer.SaveScreenCapture(
        width=size, height=size, output_folder=probe_dir,
        output_prefix=prefix, transparent_background=False,
    )

    deadline = time.perf_counter() + 30.0
    while True:
        found = glob.glob(pattern)
        if found:
            return found[0]
        if time.perf_counter() > deadline:
            raise RuntimeError(f"No probe screenshot appeared in:\n{probe_dir}")
        _pump_gui_for(0.01)


def wait_for_stable_view(
    probe_dir,
    probe_size=256,
    matches_needed=2,
    min_probes=6,
    min_wait_s=3.0,
    pause_s=0.2,
    tolerance=0.5,
    timeout_s=60.0,
    main_frame=None,
):
    """
    Capture probes until `matches_needed` consecutive probes match
    (mean pixel difference <= tolerance, on a 0-255 scale), and at
    least `min_probes` probes / `min_wait_s` seconds have passed.

    Returns (seconds waited, probes taken, stable: bool).
    """
    os.makedirs(probe_dir, exist_ok=True)
    t0 = time.perf_counter()
    previous = None
    matches = 0
    probes = 0

    while True:
        if main_frame is not None:
            main_frame.UpdateView()
        _pump_gui_for(pause_s)

        path = _probe_screenshot(probe_dir, probes, probe_size)
        with Image.open(path) as im:
            current = im.convert("L")
            current.load()
        os.remove(path)
        probes += 1

        if previous is not None:
            diff = ImageStat.Stat(ImageChops.difference(current, previous)).mean[0]
            matches = matches + 1 if diff <= tolerance else 0
        previous = current

        waited = time.perf_counter() - t0
        if matches >= matches_needed and probes >= min_probes and waited >= min_wait_s:
            return waited, probes, True
        if waited > timeout_s:
            return waited, probes, False


def _parent_chain(ent):
    """Parent groups of an entity, innermost first (empty if none)."""
    chain = []
    cur = ent
    for _ in range(20):
        try:
            par = cur.ParentGroup()
        except Exception:
            break
        if par is None or par in chain:
            break
        chain.append(par)
        cur = par
    return chain


_ELECTRODE_RE = re.compile(r"^(Cathode|Anode)_.+_(electrode|gel)$")


_REVERSED_RE = re.compile(r"[\s_\-]*reversed\s*$", re.IGNORECASE)


def electrode_combo(sim_name, ec=None):
    """
    electrode_combinations entry for sim_name, or None.

    A reversed-polarity config ("DM-C - Reversed", "DM-C Reversed", ...)
    that has no entry of its own uses the normal config's electrodes with
    cathodes and anodes swapped - same physical electrodes, so the same
    ones are shown and selected. An explicit "... Reversed" entry in the
    dict still wins.
    """
    if ec is None:
        ec = nb_var("electrode_combinations") or {}
    if sim_name in ec:
        return ec[sim_name]
    base = _REVERSED_RE.sub("", str(sim_name))
    if base != sim_name and base in ec:
        c = ec[base]
        return {"cathodes": list(c.get("anodes", [])), "anodes": list(c.get("cathodes", [])),
                "reversed_from": base}
    return None


def _electrode_names(sim_name, ents=None):
    """
    (active, every, combo) for sim_name.
    active: this config's <base>_electrode / <base>_gel names.
    every:  all electrode/gel names of every config in electrode_combinations,
            plus any entity in the model named Cathode_..._electrode/_gel or
            Anode_..._electrode/_gel that isn't in the dict (so stray
            electrodes get hidden too).
    combo:  the dict entry, or None if sim_name isn't in electrode_combinations.
    """
    ec = nb_var("electrode_combinations") or {}
    combo = electrode_combo(sim_name, ec)
    names = lambda c: {f"{b}{sx}" for b in list(c.get("cathodes", [])) + list(c.get("anodes", []))
                       for sx in ("_electrode", "_gel")}
    active = names(combo) if combo else set()
    every = set().union(*[names(c) for c in ec.values()]) if ec else set()
    for ent in (ents if ents is not None else model.AllEntities()):
        n = getattr(ent, "Name", "")
        if _ELECTRODE_RE.match(n):
            every.add(n)
    return active, every, combo


def select_electrodes(sim_name, ents=None):
    """
    Select this config's electrode + gel entities (Selected=True) so they
    stand out in the 3D view; deselect every other electrode/gel.
    Returns the number of this config's entities that are selected.
    """
    ents = list(ents if ents is not None else model.AllEntities())
    active, every, _ = _electrode_names(sim_name, ents)
    n = 0
    for ent in ents:
        name = getattr(ent, "Name", "")
        if name not in every:
            continue
        want = name in active
        try:
            if bool(ent.Selected) != want:
                ent.Selected = want
            n += want and bool(ent.Selected)
        except Exception:
            pass
    return n


def apply_electrode_transparency(sim_name, transparency, ents=None, verbose=True):
    """
    Set Transparency on this config's electrode + gel entities (the ones
    _apply_electrode_visibility shows), so hotspot spheres behind them
    show through. Sim4Life Transparency is an opacity: 1 = opaque,
    0 = invisible. None = do nothing.
    Returns the number of entities set. (Not undone by
    prepare_render_scene(undo=True).)
    """
    if transparency is None:
        return 0
    t = float(transparency)
    if not 0.0 <= t <= 1.0:
        raise ValueError(f"electrode_transparency must be between 0 and 1, got {transparency}")
    ents = list(model.AllEntities()) if ents is None else list(ents)
    active, _, _ = _electrode_names(sim_name, ents)
    n = 0
    for ent in ents:
        if getattr(ent, "Name", "") in active:
            ent.Transparency = t
            n += 1
    if verbose:
        print(f"  Electrode/gel transparency set to {t:g} on {n} entities of {sim_name}")
    return n


def _apply_electrode_visibility(sim_name, record=None):
    """
    Show the electrode and gel entities that belong to sim_name; hide the
    electrodes/gels of every other config in electrode_combinations.

    - Matches by name over ALL entities, so duplicates with the same name
      (e.g. from imported models) are all handled.
    - Only electrode/gel entities are changed; parent groups are never
      touched.
    - record: optional dict; the previous Visible state of everything
      changed is stored in it as {name: bool} (used by prepare_render_scene
      for undo).
    """
    ec = nb_var("electrode_combinations") or {}
    if not ec:
        print("WARNING: electrode_combinations not defined in the notebook - "
              "skipping electrode visibility.")
        return

    combo = electrode_combo(sim_name, ec)
    if combo and combo.get("reversed_from"):
        print(f"Note: {sim_name!r} has no electrode_combinations entry - using the electrodes of "
              f"{combo['reversed_from']!r} (polarity reversed).")
    if not combo:
        print(f"WARNING: config {sim_name!r} not in electrode_combinations "
              f"(keys: {', '.join(ec)}) - skipping electrode visibility. "
              "Re-run the electrode_combinations cell that includes it.")
        return

    ents_all = list(model.AllEntities())
    active_names, all_names, _ = _electrode_names(sim_name, ents_all)

    def set_vis(ent, value):
        name = getattr(ent, "Name", "")
        try:
            prev = bool(ent.Visible)
        except Exception:
            prev = None
        if record is not None and prev is not None:
            record.setdefault(name, prev)
        ent.Visible = value

    ents = ents_all
    matched = {}
    for ent in ents:
        n = getattr(ent, "Name", "")
        if n in all_names:
            matched.setdefault(n, []).append(ent)

    # Only the electrode / gel entities themselves are changed. Parent
    # groups are never touched (making a group visible shows everything
    # inside it).
    shown, hidden, failed = [], [], []
    for n in sorted(all_names):
        want = n in active_names
        for ent in matched.get(n, []):
            try:
                set_vis(ent, want)
                (shown if want else hidden).append(n)
            except Exception as e:
                failed.append(f"{n} ({e})")

    missing_active = sorted(active_names - set(matched))

    print(f"Electrode visibility ({sim_name}):")
    print(f"  Shown   ({len(shown):2d}): " + (", ".join(shown) or "-"))
    if hidden:
        print(f"  Hidden  ({len(hidden):2d}): " + ", ".join(sorted(set(hidden))))
    if failed:
        print(f"  FAILED: " + ", ".join(failed))
    for n in missing_active:
        base = n.rsplit("_", 1)[0].lower()
        similar = sorted({getattr(e, "Name", "") for e in ents
                          if base in getattr(e, "Name", "").lower()})
        print(f"  MISSING: no entity named {n!r}."
              + (f" Similar names in model: {', '.join(similar)}" if similar else ""))
    for n in sorted(active_names & set(matched)):
        if len(matched[n]) > 1:
            print(f"  Note: {len(matched[n])} entities named {n!r} - all set visible.")


def _apply_projection_visibility(sim_name, projection_name=None):
    """
    Show DEDSPROJ viewers for projection_name; hide all others.

    projection_name defaults to "{sim_name} - Anisotropic Conductivity".
    Only algorithms whose name matches DEDSPROJ::*::VIEWER are touched;
    everything else is left as-is.
    """
    if projection_name is None:
        projection_name = default_projection_name(sim_name)
    active_prefix = f"DEDSPROJ::{projection_name}::"

    shown, hidden, skipped = [], [], []
    for alg in document.AllAlgorithms:
        name = getattr(alg, "Name", "")
        if not (name.startswith("DEDSPROJ::") and name.endswith("::VIEWER")):
            continue
        want = name.startswith(active_prefix)
        if set_viewer_3d(alg, want):
            (shown if want else hidden).append(name)
        else:
            skipped.append(name)

    print(f"Projection visibility ({sim_name}):")
    if shown:
        print(f"  Shown   ({len(shown):2d}): " + ", ".join(shown))
    if hidden:
        print(f"  Hidden  ({len(hidden):2d}): " + ", ".join(hidden))
    if skipped:
        print(f"  Skipped ({len(skipped):2d}): " + ", ".join(skipped) + "  (no .Visible)")


def _apply_hotspot_visibility(sim_name, diameter_um=None, hide_all=False):
    """
    Hide hotspot spheres that belong to any config other than sim_name,
    or to a different diameter when diameter_um is given.

    Spheres that DO match are left as-is; set_stimulation_current will
    show/hide them correctly on a per-frame basis during rendering.
    """
    hidden, kept, skipped = [], [], []
    for ent in model.AllEntities():
        meta = parse_hotspot_name(getattr(ent, "Name", ""))
        if meta is None:
            continue  # not a hotspot sphere
        config_match = (meta["config"] == sim_name)
        diam_match = (diameter_um is None or meta["diameter_um"] == int(diameter_um))
        if config_match and diam_match and not hide_all:
            kept.append(ent.Name)   # belongs to this render — left to set_stimulation_current
        else:
            try:
                ent.Visible = False
                hidden.append(ent.Name)
            except Exception:
                skipped.append(ent.Name)

    print(f"Hotspot sphere visibility ({sim_name}"
          + (f", D{int(diameter_um)}µm" if diameter_um else "") + "):")
    if kept:
        print(f"  Kept    ({len(kept):2d}): managed per-frame by set_stimulation_current")
    if hidden:
        print(f"  Hidden  ({len(hidden):2d}): "
              + ("ALL, incl. this config's (sphere-free render)" if hide_all else "other config/diameter"))
    if skipped:
        print(f"  Skipped ({len(skipped):2d}): no .Visible")



def _is_viewer(alg):
    """True for algorithms that actually draw something in the 3D view."""
    name = getattr(alg, "Name", "") or ""
    return "viewer" in name.lower() or "Viewer" in type(alg).__name__


def _find_grid_attr():
    """Return the name of the renderer's grid property, or None."""
    for attr in ("ShowGrid", "GridVisible", "IsGridVisible"):
        try:
            val = getattr(renderer, attr)
        except Exception:
            continue
        if isinstance(val, bool):
            return attr
    return None


# ------------------------------------------------------------
# 3D visibility of analysis viewers
#   alg.Visible            -> only the analysis tree / panel
#   alg.raw.Visibility     -> what is actually drawn in the 3D view
# (found by diffing a viewer before/after toggling it in the GUI)
# ------------------------------------------------------------

def get_viewer_3d(alg):
    """True if the algorithm is drawn in the 3D view (None if n/a)."""
    try:
        return bool(alg.raw.Visibility)
    except Exception:
        return None


def set_viewer_3d(alg, visible):
    """Show/hide an algorithm in the 3D view. Returns True on success."""
    try:
        alg.raw.Visibility = bool(visible)
        return bool(alg.raw.Visibility) == bool(visible)
    except Exception:
        return False


def _snapshot_entities():
    """[(index, name, Visible, depth, is_group)] for every model entity. Read-only."""
    out = []
    for i, ent in enumerate(model.AllEntities()):
        try:
            vis = bool(ent.Visible)
        except Exception:
            continue
        out.append((i, getattr(ent, "Name", ""), vis,
                    len(_parent_chain(ent)), "Group" in type(ent).__name__))
    return out


def _restore_entities(entries):
    """
    Put entity Visible flags back from _snapshot_entities() output.
    Groups first (outermost first), then everything else, so that if
    setting a group cascades to its children, the children are then
    corrected. Only entities whose value differs are touched.
    """
    ents = list(model.AllEntities())
    by_name = {}
    for e in ents:
        by_name.setdefault(getattr(e, "Name", ""), e)

    order = sorted(entries, key=lambda t: (0 if t[4] else 1, t[3]))
    ok, miss = 0, 0
    for idx, name, vis, _depth, _grp in order:
        if idx < len(ents) and getattr(ents[idx], "Name", "") == name:
            ent = ents[idx]
        else:
            ent = by_name.get(name)
        if ent is None:
            miss += 1
            continue
        try:
            if bool(ent.Visible) != vis:
                ent.Visible = vis
                ok += 1
        except Exception:
            miss += 1
    return ok, miss


def prepare_render_scene(sim_name=None, projection_name=None, undo=False, diameter_um=None,
                         electrode_transparency=None, show_hotspots=True):
    """
    Prepare (or restore) the 3D scene for animation rendering.

    prepare_render_scene("DV-I")
        In the 3D view (alg.raw.Visibility), hides every viewer algorithm
        ("Viewer" in its name or class) except the two DEDSPROJ viewers for
        this config, which are shown. The analysis-tree flag (alg.Visible)
        is NOT touched, and no non-viewer algorithm is touched.
        Also shows this config's electrodes/gels (hiding other configs'),
        hides other configs' hotspot spheres, and hides the grid if the
        renderer exposes it. Everything changed is saved for undo.

    prepare_render_scene(undo=True)
        Restores exactly what the last call changed. Also understands the
        snapshot left by the older version (which changed alg.Visible) and
        restores that.

    The snapshot is stored in the notebook namespace, so it survives the
    importlib.reload() in the startup cell.
    """
    ns = notebook_namespace()
    all_algs = list(document.AllAlgorithms)

    def find_alg(idx, name):
        if 0 <= idx < len(all_algs) and getattr(all_algs[idx], "Name", "") == name:
            return all_algs[idx]
        for a in all_algs:                       # order changed: first name match
            if getattr(a, "Name", "") == name:
                return a
        return None

    # ---------------- UNDO ----------------
    if undo:
        snap = ns.get("_RENDER_SCENE_SNAPSHOT")
        if not snap:
            print("No snapshot found - nothing to undo "
                  "(prepare_render_scene hasn't run since the last undo/kernel restart).")
            return

        restored, missing, failed = 0, [], []

        # New format: 3D visibility per viewer
        for idx, name, prev in snap.get("viewers3d", []):
            alg = find_alg(idx, name)
            if alg is None:
                missing.append(name)
            elif set_viewer_3d(alg, prev):
                restored += 1
            else:
                failed.append(name)

        # Old format: alg.Visible by name (restore every alg with that name)
        for name, prev in snap.get("algorithms", {}).items():
            hits = [a for a in all_algs if getattr(a, "Name", "") == name]
            if not hits:
                missing.append(name)
            for a in hits:
                try:
                    a.Visible = prev
                    restored += 1
                except Exception:
                    failed.append(name)

        if snap.get("entities_all"):
            n_ok, n_miss = _restore_entities(snap["entities_all"])
            restored += n_ok
            if n_miss:
                missing.append(f"{n_miss} entities")
        elif snap.get("entities"):
            print("  Entities: old-format snapshot (unreliable) - entity "
                  "visibility NOT restored.")

        grid_attr, grid_prev = snap.get("grid", (None, None))
        if grid_attr is not None:
            try:
                setattr(renderer, grid_attr, grid_prev)
                print(f"  Grid    : restored ({grid_attr} = {grid_prev})")
            except Exception as e:
                print(f"  Grid    : could not restore ({e})")

        try:
            refresh_gui()
        except Exception:
            pass
        print(f"Scene restored (snapshot from '{snap.get('sim_name')}'): "
              f"{restored} item(s) reset")
        if missing:
            print(f"  No longer exist: {', '.join(sorted(set(missing)))}")
        if failed:
            print(f"  Could not reset: {', '.join(sorted(set(failed)))}")
        ns["_RENDER_SCENE_SNAPSHOT"] = None
        return

    # ---------------- PREPARE ----------------
    if sim_name is None:
        raise ValueError("sim_name is required unless undo=True")
    if projection_name is None:
        projection_name = default_projection_name(sim_name)

    keep_names = {
        f"DEDSPROJ::{projection_name}::SURFACE::VIEWER",
        f"DEDSPROJ::{projection_name}::TRAJECTORIES::VIEWER",
    }

    # Keep the ORIGINAL state across repeated prepares (until undo).
    prior = ns.get("_RENDER_SCENE_SNAPSHOT") or {}
    saved_3d = {(i, n): v for i, n, v in prior.get("viewers3d", [])}

    shown, hidden, skipped = [], [], []
    for idx, alg in enumerate(all_algs):
        if not _is_viewer(alg):
            continue
        name = getattr(alg, "Name", "")
        prev = get_viewer_3d(alg)
        if prev is None:
            skipped.append(f"{name} [{type(alg).__name__}]")
            continue
        want = name in keep_names
        if prev != want:
            saved_3d.setdefault((idx, name), prev)
            if not set_viewer_3d(alg, want):
                skipped.append(f"{name} [{type(alg).__name__}] (did not change)")
                continue
        (shown if want else hidden).append(name)

    # Entities: record Visible of EVERY entity (read-only) before changing
    # anything, so undo can put the model back exactly. Kept from the first
    # prepare until undo.
    if prior.get("version", 0) >= 3 and prior.get("entities_all"):
        entities_all = prior["entities_all"]
    else:
        entities_all = _snapshot_entities()

    # Only electrodes/gels and hotspot spheres are changed.
    print()
    _apply_electrode_visibility(sim_name)
    n_sel = select_electrodes(sim_name)
    print(f"  Selected {n_sel} electrode/gel entities of {sim_name} (so they stand out)")
    if electrode_transparency is not None:
        apply_electrode_transparency(sim_name, electrode_transparency)
    _apply_hotspot_visibility(sim_name, diameter_um, hide_all=not show_hotspots)

    # Grid
    grid_attr = _find_grid_attr()
    grid_entry = prior.get("grid", (None, None))
    if grid_attr is not None:
        try:
            if grid_entry[0] is None:
                grid_entry = (grid_attr, getattr(renderer, grid_attr))
            setattr(renderer, grid_attr, False)
            grid_msg = f"hidden ({grid_attr} = False)"
        except Exception as e:
            grid_msg = f"could not hide ({e})"
    else:
        grid_msg = "no grid property found on renderer - hide it via the View menu"

    ns["_RENDER_SCENE_SNAPSHOT"] = {
        "version": 3,
        "sim_name": sim_name,
        "viewers3d": [(i, n, v) for (i, n), v in saved_3d.items()],
        "algorithms": prior.get("algorithms", {}),   # legacy (.Visible), kept for undo
        "entities_all": entities_all,
        "grid": grid_entry,
    }

    try:
        refresh_gui()
    except Exception:
        pass

    print(f"Render scene prepared ({sim_name}):")
    for n in shown:
        print(f"  Shown in 3D : {n}")
    for n in sorted(keep_names - set(shown)):
        print(f"  MISSING     : {n}  (viewer not found)")
    print(f"  Hidden in 3D: {len(hidden)} other viewer(s)")
    if skipped:
        print(f"  Skipped     : {', '.join(skipped)}")
    print(f"  Grid        : {grid_msg}")
    print("  Undo with: prepare_render_scene(undo=True)")


def scene_report(match=None):
    """
    Diagnostic: what is actually visible right now.

    scene_report()
        Lists every algorithm whose Visible is True, with its class name,
        so you can identify which algorithm draws something unexpected.
    scene_report("Cathode")
        Also lists every model entity whose name contains "Cathode"
        (case-insensitive) with its Visible flag, class, and the Visible
        flag of each parent group.
    """
    print("Algorithms drawn in the 3D view (raw.Visibility = True):")
    n = 0
    for alg in document.AllAlgorithms:
        if get_viewer_3d(alg):
            n += 1
            print(f"  {getattr(alg, 'Name', '?')}  [{type(alg).__name__}]")
    print(f"  ({n} drawn)")

    if match:
        print(f"\nEntities matching {match!r}:")
        for ent in model.AllEntities():
            name = getattr(ent, "Name", "")
            if match.lower() not in name.lower():
                continue
            try:
                vis = ent.Visible
            except Exception:
                vis = "n/a"
            chain = []
            for grp in _parent_chain(ent):
                try:
                    chain.append(f"{grp.Name} (Visible={grp.Visible})")
                except Exception:
                    chain.append("?")
            try:
                raw_vis = ent.raw.Visibility
            except Exception:
                raw_vis = "n/a"
            print(f"  {name}  Visible={vis}  raw.Visibility={raw_vis}  [{type(ent).__name__}]")
            if chain:
                print(f"      in: " + "  <  ".join(chain))
            extra = []
            for attr in ("Transparency", "Opacity", "Color", "MaterialColor"):
                try:
                    extra.append(f"{attr}={getattr(ent, attr)}")
                except Exception:
                    pass
            if extra:
                print("      " + ", ".join(extra))


# ============================================================
# PRE-RENDER VERIFICATION
#
# Read back the real scene before the first frame and check it
# matches what the script asks for at that frame:
#   - hotspot spheres: other configs/diameters hidden; this
#     config's shown only if MeanThreshold <= current; selection
#   - shroud: visible/hidden, transparency, selection
#   - electrodes/gels: this config's shown, all others hidden
#   - viewers: only this config's two DEDSPROJ viewers drawn
#   - body transparency
#   - camera: re-applying the view gives the same camera; in a
#     patch, the camera matches the one recorded in the manifest
# ============================================================

class RenderCheckFailed(RuntimeError):
    """The scene did not match the script before rendering started."""


_NUM_RE = re.compile(r"[-+]?\d*\.?\d+(?:[eE][-+]?\d+)?")


def _read_camera():
    """(distance, [viewpoint xyz], [direction 4]) of the GUI camera now."""
    d = describe_camera(XRenderer.SaveCamera("_anim_check"))
    vp = [float(x) for x in _NUM_RE.findall(d["viewpoint"])][-3:]
    return float(d["distance"]), vp, [float(x) for x in d["view_direction"]]


def _camera_differs(a, b, rel_tol=2e-3, dir_tol=1e-3):
    """Text describing how camera a differs from b, or '' if the same."""
    (da, va, ra), (db, vb, rb) = a, b
    scale = max(abs(da), abs(db), 1e-9)
    out = []
    if abs(da - db) > rel_tol * scale:
        out.append(f"zoom/distance {db:.6g} -> {da:.6g}")
    if len(va) == len(vb) and max(abs(x - y) for x, y in zip(va, vb)) > rel_tol * scale:
        out.append(f"pan/viewpoint {[round(x, 3) for x in vb]} -> {[round(x, 3) for x in va]}")
    if len(ra) == len(rb) and max(abs(x - y) for x, y in zip(ra, rb)) > dir_tol:
        out.append(f"angle {[round(x, 4) for x in rb]} -> {[round(x, 4) for x in ra]}")
    return ", ".join(out)


def _camera_cols(cam):
    d, vp, r = cam
    return {"cam_distance": f"{d:.6g}",
            "cam_viewpoint": " ".join(f"{x:.6g}" for x in vp),
            "cam_direction": " ".join(f"{x:.6g}" for x in r)}


def _camera_from_row(row):
    try:
        return (float(row["cam_distance"]),
                [float(x) for x in row["cam_viewpoint"].split()],
                [float(x) for x in row["cam_direction"].split()])
    except (KeyError, TypeError, ValueError):
        return None


def _verify_render_state(animation, f, projection_name, shroud, body):
    """List of problems (empty = scene matches frame f of the script)."""
    sim_name = animation["config"]
    diameter = animation.get("diameter_um")
    current = float(f["current_mA"])
    problems, notes = [], []

    # --- hotspot spheres (all hidden in a sphere-free render)
    show_spheres = animation.get("show_hotspots", True) is not False
    n_this = n_shown = 0
    for ent in model.AllEntities():
        meta = parse_hotspot_name(getattr(ent, "Name", ""))
        if meta is None:
            continue
        mine = meta["config"] == sim_name and (diameter is None or meta["diameter_um"] == int(diameter))
        vis = bool(ent.Visible)
        if not mine:
            if vis:
                problems.append(f"hotspot from another config/diameter is visible: {ent.Name}")
            continue
        n_this += 1
        want = show_spheres and meta["mean_threshold_mA"] <= current
        n_shown += want
        if vis != want:
            problems.append(f"hotspot {'hidden' if want else 'visible'} but should be "
                            f"{'visible' if want else 'hidden'} at {current:g} mA: {ent.Name}")
        sel = f.get("select_shroud_hotspots")
        if show_spheres and sel is not None and bool(ent.Selected) != bool(sel):
            problems.append(f"hotspot selection is {bool(ent.Selected)}, script says {bool(sel)}: {ent.Name}")
    if n_this == 0 and show_spheres:
        problems.append(f"no hotspot spheres found for {sim_name}"
                        + (f" D{int(diameter)}" if diameter else ""))
    notes.append(f"hotspots: {n_shown}/{n_this} should be shown at {current:g} mA" if show_spheres
                 else f"hotspots: all {n_this} hidden (sphere-free render)")

    # --- shroud
    if shroud.entity is not None and f.get("shroud_visible") is not None:
        want_vis = bool(f["shroud_visible"])
        if bool(shroud.entity.Visible) != want_vis:
            problems.append(f"shroud is {'shown' if shroud.entity.Visible else 'hidden'}, "
                            f"script says {'shown' if want_vis else 'hidden'}")
        if want_vis:
            want_t = shroud.transparency if f.get("shroud_transparency") is None else float(f["shroud_transparency"])
            have_t = float(shroud.entity.Transparency)
            if abs(have_t - want_t) > 1e-3:
                problems.append(f"shroud transparency {have_t:.4f}, script says {want_t:.4f}")
            notes.append(f"shroud: shown, transparency {have_t:.3f}")
        else:
            notes.append("shroud: hidden")
        sel = f.get("select_shroud_hotspots")
        if sel is not None and bool(shroud.entity.Selected) != bool(sel):
            problems.append(f"shroud selection is {bool(shroud.entity.Selected)}, script says {bool(sel)}")

    # --- body
    if body is not None and f["body_transparency"] is not None:
        have = float(body.Transparency)
        if abs(have - float(f["body_transparency"])) > 1e-3:
            problems.append(f"body transparency {have:.4f}, script says {float(f['body_transparency']):.4f}")

    # --- electrodes / gels
    all_ents = list(model.AllEntities())
    active, every, combo = _electrode_names(sim_name, all_ents)
    select_el = animation.get("select_electrodes", True)
    if not combo:
        problems.append(f"{sim_name!r} not in electrode_combinations (and no normal-polarity "
                        "config to take a reversed one from) - electrodes can't be checked")
    elif not active:
        problems.append(f"electrode_combinations[{sim_name!r}] lists no cathodes/anodes")
    else:
        found = set()
        for ent in all_ents:
            n = getattr(ent, "Name", "")
            if n not in every:
                continue
            found.add(n)
            want = n in active
            if bool(ent.Visible) != want:
                problems.append(f"electrode {n} is {'shown' if ent.Visible else 'hidden'}, should be "
                                f"{'shown' if want else 'hidden'}")
            et = animation.get("electrode_transparency")
            if want and et is not None:
                try:
                    have_t = float(ent.Transparency)
                except Exception:
                    have_t = None
                if have_t is None or abs(have_t - float(et)) > 1e-3:
                    problems.append(f"electrode {n} transparency is {have_t}, script says {float(et):g}")
            raw = None
            try:
                raw = bool(ent.raw.Visibility)
            except Exception:
                pass
            if want and raw is False:
                problems.append(f"electrode {n}: Visible=True but raw.Visibility=False (not drawn)")
            if select_el and want and not bool(ent.Selected):
                problems.append(f"electrode {n} is not selected")
        for n in sorted(active - found):
            problems.append(f"electrode entity missing from the model: {n}")
        if animation.get("electrode_transparency") is not None:
            notes.append(f"electrode/gel transparency: {float(animation['electrode_transparency']):g}")
        notes.append(f"electrodes: {', '.join(sorted(active & found))} shown"
                     + (" + selected" if select_el else "")
                     + f"; {len(found - active)} other electrode/gel entities hidden")

    # --- viewers drawn in 3D
    keep = {f"DEDSPROJ::{projection_name}::SURFACE::VIEWER",
            f"DEDSPROJ::{projection_name}::TRAJECTORIES::VIEWER"}
    drawn_keep = set()
    for alg in document.AllAlgorithms:
        if not _is_viewer(alg):
            continue
        name = getattr(alg, "Name", "")
        drawn = get_viewer_3d(alg)
        if name in keep:
            if drawn:
                drawn_keep.add(name)
        elif drawn:
            problems.append(f"other viewer drawn in 3D: {name} [{type(alg).__name__}]")
    for n in sorted(keep - drawn_keep):
        problems.append(f"projection viewer not drawn: {n}")

    return problems, notes


def _image_difference(path_a, path_b):
    """(mean abs difference 0-255, fraction of pixels differing by > 40)."""
    with Image.open(path_a) as a, Image.open(path_b) as b:
        a, b = a.convert("L"), b.convert("L")
        if a.size != b.size:
            b = b.resize(a.size)
        diff = ImageChops.difference(a, b)
    hist = diff.histogram()
    total = sum(hist) or 1
    mean = sum(i * n for i, n in enumerate(hist)) / total
    big = sum(hist[41:]) / total
    return mean, big


# ============================================================
# MAIN RENDER
# ============================================================

def render_animation(
    animation,
    view=SCRIPT_VIEW,
    overwrite=False,
    dry_run=False,
    only_scenes=None,
    frame_step=1,
    max_frames=None,
    sample_fps=None,
    patch=False,
    subset=False,
    warmup=True,
    warmup_probes=8,
    warmup_min_s=12.0,
    verify_each_frame=False,
    verify_probes=2,
    verify=True,
    patch_diff_max=(2.0, 0.005),
    projection_min_change=0.25,
):
    """
    Render an animation script to PNG frames.

    view         camera. Default "POST" (from behind). One of:
                   "POST", "ANT", "LATR", "LATL", "SUP"   preset
                   (x, y, z)                             custom direction
                   {"direction": (x, y, z), "tag": "BACK45"}
                   "my_camera"                           camera saved with
                                                         capture_gui_view()
                   {"camera": "my_camera", "zoom": 1.5, "pan": (0, 0, 20)}
                   [(time, view), ...]                   move between views,
                       time in seconds, a scene name, or "scene:end"
                   None                                  keep the GUI camera
    overwrite    replace frames from an earlier render
    dry_run      only print the shot list (nothing rendered)

    Preview options (render into "<view>_preview"):
    only_scenes  list of scene names to render, e.g. ["fade_body"]
    frame_step   render every Nth frame (4 = quarter the frames)
    max_frames   stop after N frames
    sample_fps   quick look at the whole animation: render about this
                 many frames per second of animation (sets frame_step).
                 sample_fps=3 at 24 fps = every 8th frame.

    patch        re-render only `only_scenes` INSIDE an existing full
                 render (not a preview): those frames are replaced and
                 the manifest updated, everything else is kept.
                 e.g. render_animation(A, only_scenes=["fade_body"], patch=True)
    subset       with only_scenes: render just those scenes as a normal
                 (not preview) render in the animation's own folder; the
                 manifest lists only those frames. Used for the sphere-free
                 current sweep (animation "show_hotspots": False).

    Animation keys used here:
    "electrode_transparency"  0-1 opacity (1 = opaque), set on this config's electrodes + gels
                              before rendering and checked by verify
    "show_hotspots": False    render with every hotspot sphere hidden

    View lag protection:
    warmup             before the first frame, and whenever the body
                       crosses opaque / see-through / invisible, set the
                       state and wait until probe screenshots stop
                       changing (default on)
    warmup_probes      minimum probes per warm-up (default 8)
    warmup_min_s       minimum warm-up time in seconds (default 12)
    verify_each_frame  also check before EVERY rendered frame. Slower
                       (adds `verify_probes` small probes per frame);
                       use it if stale frames appear mid-animation.

    Pre-render check (verify):
    verify             True (default): before the first frame, read back
                       hotspot spheres, shroud, electrodes, viewers, body
                       and camera and compare them with the script. If
                       something is wrong it is fixed once and re-checked;
                       if it is still wrong the render is NOT started
                       (RenderCheckFailed). "warn" = report only.
                       False = skip.
    projection_min_change  with verify: before rendering, snapshots of the
                       scene at 100 mA and at the top current must differ by
                       at least this mean grey level (0-255, at 384 px).
                       Catches a projection that doesn't respond to current
                       (frozen / all-black nerves). Good renders: ~0.4-2.0;
                       the broken DV-PU render: 0.02-0.09. None = skip.
    patch_diff_max     patch only: (mean pixel difference, fraction of
                       changed pixels) allowed between a re-rendered
                       un-patched neighbour frame and the existing one.
                       Larger = the scene/camera no longer matches the
                       original render, so the patch is not started.

    Returns the full frame plan (list of per-frame dicts).
    """
    plan, track = plan_frames(animation, view)
    print_shot_list(animation, plan, track)

    if dry_run:
        print("\nDry run only - nothing rendered.")
        return plan

    if sample_fps:
        frame_step = max(1, int(round(float(animation["fps"]) / float(sample_fps))))
        print(f"\nSample: every {frame_step}th frame "
              f"(~{float(animation['fps']) / frame_step:g} frames per second of animation)")

    frames = plan
    if only_scenes is not None:
        frames = [f for f in frames if f["scene"] in set(only_scenes)]
    frames = frames[:: max(1, int(frame_step))]
    if max_frames is not None:
        frames = frames[: int(max_frames)]

    if not frames:
        raise ValueError("Nothing to render with these preview settings.")

    preview = len(frames) < len(plan) and not patch and not subset
    if subset and (patch or only_scenes is None or int(frame_step) != 1
                   or max_frames is not None or sample_fps):
        raise ValueError("subset=True needs only_scenes=[...] and no patch / frame_step / "
                         "max_frames / sample_fps.")

    if patch:
        if only_scenes is None or int(frame_step) != 1 or max_frames is not None or sample_fps:
            raise ValueError("patch=True needs only_scenes=[...] and no frame_step / max_frames / sample_fps.")
        _, _, render_dir, frames_dir = animation_paths(animation, view, preview=False)
        if not os.path.exists(os.path.join(render_dir, "manifest.csv")):
            raise FileNotFoundError(f"patch=True needs an existing full render in:\n{render_dir}")
        print(f"\nPatch: re-rendering {len(frames)} frames ({', '.join(only_scenes)}) in\n{frames_dir}")

    print("")
    if not patch:
        render_dir, frames_dir = animation_folders(animation, view, preview)

    if not patch and list_frame_files(frames_dir):
        if not overwrite:
            raise FileExistsError(
                "Frames from an earlier render are already in:\n"
                f"{frames_dir}\n"
                "Pass overwrite=True to replace them, or change the "
                "animation name."
            )
        _clear_old_frames(frames_dir, render_dir)

    if preview:
        print(f"Preview: rendering {len(frames)} of {len(plan)} frames.")

    sim_name = animation["config"]
    projection_name = animation.get(
        "projection_simulation_name",
        default_projection_name(sim_name),
    )
    settle_s = float(animation.get("settle_s", 0.05))

    body = None
    if animation.get("body_entity"):
        body = model.AllEntities[animation["body_entity"]]

    zoom_entity = None
    if animation.get("zoom_entity"):
        zoom_entity = model.AllEntities[animation["zoom_entity"]]
    zoom_factor = animation.get("zoom_factor", 1.0)

    main_frame = XCoreUI.GetUIApp().MainFrame

    # Resolve projection algorithms/TreeItems once, and force a
    # fresh projection update on the first frame.
    # rebuild_cache=True: never drive a stale cached projection (that froze
    # the first DV-I patch and the first DV-PU render).
    context = prepare_projection_animation(projection_name, rebuild_cache=True)
    context["last_scale"] = None

    # Replace Sim4Life's own scale bar with the overlay drawn when
    # stitching: record its range/reference, then hide it and check
    # that it really is off before rendering.
    colorbar_meta = {}
    try:
        viewer = context["surface_viewer"]
        colorbar_meta = {
            "scalar_range": [float(v) for v in viewer.ScalarRange],
            "decibel_reference": float(viewer.DecibelReference),
            "decibel_scale": float(viewer.DecibelScale),
        }
    except Exception as e:
        print(f"Note: could not read the scale range from the viewer ({e}); "
              "the overlay will use the script's \"colorbar\" settings.")
    hide_bars = animation.get("hide_default_scalar_bar", True)
    if hide_bars:
        print(f"Default scale bar: {hide_default_scalar_bars(context)}  (False = hidden)")

    probe_dir = os.path.join(render_dir, "_probes")
    applied = {"current": None, "view_key": None, "camera": None}

    rig = CameraRig(track, zoom_entity, zoom_factor)
    rig.prepare()

    shroud = ShroudControl(animation)
    electrode_ents = [e for e in model.AllEntities()
                      if _ELECTRODE_RE.match(getattr(e, "Name", ""))]

    # Scene prep: only this config's electrodes, projection viewers and
    # hotspot spheres; every other viewer hidden in 3D. Undo afterwards
    # with prepare_render_scene(undo=True).
    _scene_kw = dict(
        diameter_um=animation.get("diameter_um"),
        electrode_transparency=animation.get("electrode_transparency"),
        show_hotspots=animation.get("show_hotspots", True) is not False,
    )
    prepare_render_scene(sim_name, projection_name, **_scene_kw)

    def apply_state(f):
        """Set camera, body transparency and current for frame f."""
        if f["view"] is not None and f["view_key"] != applied["view_key"]:
            rig.apply(f["view"])
            applied["view_key"] = f["view_key"]
            applied["camera"] = None
        if applied["camera"] is None:
            try:
                applied["camera"] = _read_camera()
            except Exception:
                applied["camera"] = ()

        if body is not None and f["body_transparency"] is not None:
            body.Transparency = f["body_transparency"]

        if f["current_mA"] != applied["current"]:
            set_stimulation_current(
                sim_name=sim_name,
                current_mA=f["current_mA"],
                diameter_um=animation.get("diameter_um"),
                control_projection=True,
                control_hotspots=animation.get("show_hotspots", True) is not False,
                projection_simulation_name=projection_name,
                verbose=False,
            )
            applied["current"] = f["current_mA"]

        # After the current update (which changes the Analysis-tree
        # selection), so the shroud + hotspot selection sticks.
        shroud.apply(f.get("shroud_visible"), f.get("select_shroud_hotspots"), f.get("shroud_transparency"))

        # This config's electrodes + gels selected so they stand out
        # (animation "select_electrodes": False to turn off).
        if animation.get("select_electrodes", True):
            select_electrodes(sim_name, electrode_ents)

        # Keep Sim4Life's own scale bar off (cheap read-back each frame).
        if hide_bars and any(v is True for v in default_scalar_bars(context).values()):
            print(f"\nDefault scale bar came back on at frame {f['frame']} - hiding it again.")
            hide_default_scalar_bars(context)

        main_frame.UpdateView()

    def _reapply(f):
        applied.update(current=None, view_key=None, camera=None)
        apply_electrode_transparency(sim_name, animation.get("electrode_transparency"), verbose=False)
        apply_state(f)
        if warmup:
            warm_up("Re-check warm-up")

    def _pre_render_check(f0):
        """Verify the scene at the first frame; fix once; abort if still wrong."""
        print("\nPre-render check:")
        for attempt in (1, 2):
            problems, notes = _verify_render_state(animation, f0, projection_name, shroud, body)

            # camera: re-applying the same view must give the same camera
            if f0["view"] is not None and applied["camera"]:
                rig.apply(f0["view"])
                again = _read_camera()
                diff = _camera_differs(again, applied["camera"])
                if diff:
                    problems.append(f"camera not reproducible on re-apply ({diff})")

            # patch: camera must match the one recorded for this frame
            if patch and applied["camera"]:
                with open(os.path.join(render_dir, "manifest.csv"), newline="", encoding="utf-8") as fh:
                    old_rows = {int(r["frame"]): r for r in csv.DictReader(fh)}
                rec = _camera_from_row(old_rows.get(int(f0["frame"]), {}))
                if rec is not None:
                    diff = _camera_differs(applied["camera"], rec)
                    if diff:
                        problems.append(f"camera differs from the original render ({diff})")
                    else:
                        notes.append("camera: matches the original render")
                else:
                    notes.append("camera: original render has no recorded camera "
                                 "(checked with a neighbour frame instead)")

            for n in notes:
                print(f"  ok    {n}")
            if not problems:
                print("  ok    everything matches the script" + (" (after one fix)" if attempt == 2 else ""))
                break
            for pr in problems[:25]:
                print(f"  WRONG {pr}")
            if len(problems) > 25:
                print(f"  ... and {len(problems) - 25} more")
            if attempt == 1:
                print("  Fixing: re-applying scene prep and the first frame's state, then re-checking ...")
                prepare_render_scene(sim_name, projection_name, **_scene_kw)
                _reapply(f0)
        else:
            if verify == "warn":
                print(f"  WARNING: {len(problems)} problem(s) still present after one fix - "
                      "rendering anyway (verify='warn').")
            else:
                raise RenderCheckFailed(
                    f"{len(problems)} problem(s) still present after one fix - render NOT started. "
                    f"First: {problems[0]}")

        # projection must respond to current: snapshot at ~100 mA and at the
        # top current, they must differ visibly.
        if projection_min_change is not None:
            ramp = [p for p in plan if float(p["current_mA"]) > 0]
            if ramp:
                lo = min(ramp, key=lambda p: abs(float(p["current_mA"]) - 100.0))
                hi = max(ramp, key=lambda p: float(p["current_mA"]))
                if float(hi["current_mA"]) > float(lo["current_mA"]):
                    os.makedirs(probe_dir, exist_ok=True)
                    shots = []
                    for fr in (lo, hi):
                        _reapply(fr)
                        shots.append(_save_screenshot(probe_dir, "_projcheck_" + fr["file"], animation))
                    with Image.open(shots[0]) as a, Image.open(shots[1]) as b:
                        a = a.convert("L").resize((384, 384))
                        b = b.convert("L").resize((384, 384))
                        change = ImageStat.Stat(ImageChops.difference(a, b)).mean[0]
                    ok = change >= projection_min_change
                    print(f"  {'ok   ' if ok else 'WRONG'} projection responds to current: "
                          f"{float(lo['current_mA']):g} vs {float(hi['current_mA']):g} mA change {change:.3f} "
                          f"(min {projection_min_change})")
                    if ok:
                        for pth in shots:
                            os.remove(pth)
                    else:
                        msg = ("the projection does not change with current (frozen or not drawn) - "
                               f"render NOT started. Snapshots kept in {probe_dir}. Check the "
                               f"DEDSPROJ viewers / voltage multiplier for {sim_name} in the GUI.")
                        if verify == "warn":
                            print(f"  WARNING: {msg}")
                        else:
                            raise RenderCheckFailed(msg)
                    _reapply(f0)

        # patch: re-render an untouched neighbour frame and compare it with
        # the existing file - catches any camera/scene drift since then.
        if patch:
            patched = {int(f["frame"]) for f in frames}
            first = min(patched)
            neighbours = [p for p in plan if int(p["frame"]) not in patched]
            if neighbours:
                nb = min(neighbours, key=lambda p: abs(int(p["frame"]) - first))
                existing = os.path.join(frames_dir, nb["file"])
                if os.path.exists(existing):
                    _reapply(nb)
                    os.makedirs(probe_dir, exist_ok=True)
                    probe = _save_screenshot(probe_dir, "_patchcheck_" + nb["file"], animation)
                    mean, frac = _image_difference(probe, existing)
                    ok = mean <= patch_diff_max[0] and frac <= patch_diff_max[1]
                    print(f"  {'ok   ' if ok else 'WRONG'} neighbour frame {nb['frame']} ({nb['scene']}) "
                          f"re-rendered vs existing: mean diff {mean:.2f}, changed pixels {frac:.2%}")
                    if not ok:
                        msg = ("the re-rendered neighbour frame does not match the original render "
                               f"(probe kept at {probe}) - patch NOT started.")
                        if verify == "warn":
                            print(f"  WARNING: {msg}")
                        else:
                            raise RenderCheckFailed(msg)
                    else:
                        os.remove(probe)
                    _reapply(f0)

    def report_stability(label, result):
        waited, probes, stable = result
        status = "stable" if stable else "NOT stable (timed out) - check the frames"
        print(f"{label}: view {status} after {waited:.1f} s ({probes} probes)")

    def regime(t):
        """Body drawing mode: invisible / see-through / opaque."""
        if t is None:
            return None
        return "invisible" if t <= 0.0 else "opaque" if t >= 1.0 else "see-through"

    def warm_up(label):
        os.makedirs(probe_dir, exist_ok=True)
        report_stability(
            label,
            wait_for_stable_view(
                probe_dir, min_probes=warmup_probes,
                min_wait_s=warmup_min_s, main_frame=main_frame,
            ),
        )

    if warmup:
        apply_state(frames[0])
        warm_up("Warm-up")
    elif verify:
        apply_state(frames[0])

    if verify:
        _pre_render_check(frames[0])
    last_regime = (regime(frames[0]["body_transparency"]), frames[0].get("shroud_visible"),
                   frames[0].get("select_shroud_hotspots"))

    for leftover in _stop_files(render_dir):
        os.remove(leftover)
        print(f"Removed leftover stop file: {leftover}")
    print(f"To stop this render cleanly, create a file named STOP in:\n  {render_dir}\n"
          f"  (or in {os.path.dirname(os.path.dirname(render_dir))})")

    last_path = None
    last_state = None
    manifest_rows = []
    stopped_early = False
    t_start = time.perf_counter()

    # Per-scene timing
    _scene_timings = []          # [(name, n_frames, seconds), ...]
    _cur_scene = None
    _scene_t0 = None
    _scene_frames = 0

    for done, f in enumerate(frames, start=1):
        stops = _stop_files(render_dir)
        if stops:
            for path in stops:
                os.remove(path)
            print(f"\nSTOP file found - stopping before frame {f['frame']} "
                  f"({done - 1} of {len(frames)} frames done).")
            stopped_early = True
            break

        out_path = os.path.join(frames_dir, f["file"])

        # Scene-change: flush the previous scene's timer, announce the new one.
        if f["scene"] != _cur_scene:
            if _cur_scene is not None:
                _elapsed = time.perf_counter() - _scene_t0
                _scene_timings.append((_cur_scene, _scene_frames, _elapsed))
                print(f"\n  → '{_cur_scene}': {_scene_frames} frames in "
                      f"{_elapsed / 60:.1f} min ({_scene_frames / _elapsed:.2f} fr/s)")
            _cur_scene = f["scene"]
            _scene_t0 = time.perf_counter()
            _scene_frames = 0
            print(f"\nScene: {_cur_scene}")
        _scene_frames += 1


        # A frame identical to the last one written is copied, not
        # re-rendered.
        state_key = (f["body_transparency"], f["current_mA"], f.get("shroud_visible"), f.get("shroud_transparency"),
                     f.get("select_shroud_hotspots"), f["view_key"])
        same_as_last = last_path is not None and state_key == last_state

        if same_as_last:
            shutil.copyfile(last_path, out_path)

        else:
            apply_state(f)
            _pump_gui_for(settle_s)

            now_regime = (regime(f["body_transparency"]), f.get("shroud_visible"),
                          f.get("select_shroud_hotspots"))
            if warmup and now_regime != last_regime:
                what = []
                if now_regime[0] != last_regime[0] and now_regime[0] is not None:
                    what.append(f"body {last_regime[0]} -> {now_regime[0]}")
                if now_regime[1] != last_regime[1]:
                    what.append("shroud " + ("shown" if now_regime[1] else "hidden"))
                if now_regime[2] != last_regime[2]:
                    what.append("shroud + hotspots " + ("selected" if now_regime[2] else "deselected"))
                if what:
                    print("")
                    warm_up(f"Frame {f['frame']}: {', '.join(what)}, warm-up")
            last_regime = now_regime

            if verify_each_frame:
                _, _, stable = wait_for_stable_view(
                    probe_dir, matches_needed=1, min_probes=verify_probes,
                    min_wait_s=0.0, pause_s=0.05, timeout_s=20.0,
                    main_frame=main_frame,
                )
                if not stable:
                    print(f"\nWarning: view not stable at frame {f['frame']}")

            _save_screenshot(frames_dir, f["file"], animation)

        last_path = out_path
        last_state = state_key

        v = f["view"]
        manifest_rows.append({
            "frame": f["frame"],
            "file": f["file"],
            "scene": f["scene"],
            "time_s": f"{f['time_s']:.4f}",
            "view_tag": f["view_tag"],
            "view_from": "" if v is None else track[v["a"]][1]["tag"],
            "view_to": "" if v is None or v["b"] is None else track[v["b"]][1]["tag"],
            "view_progress": "" if v is None else f"{v['u']:.4f}",
            "diameter_um": animation.get("diameter_um"),
            "body_transparency": (
                "" if f["body_transparency"] is None
                else f"{f['body_transparency']:.4f}"
            ),
            "current_mA": f"{f['current_mA']:.3f}",
            "projection_scale": f"{f['current_mA'] / PROJECTION_REFERENCE_CURRENT_MA:.5f}",
            "shroud_visible": "" if f.get("shroud_visible") is None else int(bool(f["shroud_visible"])),
            "shroud_transparency": "" if f.get("shroud_transparency") is None else f"{f['shroud_transparency']:.4f}",
            "selected": "" if f.get("select_shroud_hotspots") is None else int(bool(f["select_shroud_hotspots"])),
            "copied_from_previous": int(same_as_last),
            **(_camera_cols(applied["camera"]) if applied["camera"] else {}),
        })

        elapsed = time.perf_counter() - t_start
        eta = elapsed / done * (len(frames) - done)
        print(
            f"\rFrame {done}/{len(frames)} | {f['scene']} | {f['view_tag']} | "
            f"{f['current_mA']:.1f} mA | ETA {eta / 60:.1f} min   ",
            end="",
        )

    if not manifest_rows:
        print("Nothing rendered.")
        return plan

    # Flush the last (or only) scene.
    if _cur_scene is not None:
        _elapsed = time.perf_counter() - _scene_t0
        _scene_timings.append((_cur_scene, _scene_frames, _elapsed))

    if os.path.isdir(probe_dir) and not os.listdir(probe_dir):
        os.rmdir(probe_dir)

    manifest_path = os.path.join(render_dir, "manifest.csv")

    if patch:
        with open(manifest_path, newline="", encoding="utf-8") as fh:
            existing = {int(r["frame"]): r for r in csv.DictReader(fh)}
        for r in manifest_rows:
            existing[int(r["frame"])] = r
        manifest_rows = [existing[k] for k in sorted(existing)]

    with open(manifest_path, "w", newline="", encoding="utf-8") as fh:
        fieldnames = []
        for r in manifest_rows:
            fieldnames += [k for k in r if k not in fieldnames]
        writer = csv.DictWriter(fh, fieldnames=fieldnames, restval="")
        writer.writeheader()
        writer.writerows(manifest_rows)

    if colorbar_meta:
        with open(os.path.join(render_dir, "colorbar.json"), "w", encoding="utf-8") as fh:
            json.dump(colorbar_meta, fh, indent=1)

    if stopped_early:
        last = manifest_rows[-1]
        print(f"Stopped early. Frames up to {last['frame']} ({last['scene']}) are saved, with their manifest.")
        print("Stitching needs a complete render: re-run it, or patch the remaining scenes with "
              "render_animation(..., only_scenes=[...], patch=True).")

    total_min = (time.perf_counter() - t_start) / 60
    print(
        f"\n{'Stopped' if stopped_early else 'Done'}: {len(manifest_rows)} frames "
        f"{'patched' if patch else 'rendered'} in {total_min:.1f} min"
    )
    if _scene_timings:
        print("\nPer-scene timing:")
        col = max(len(s[0]) for s in _scene_timings)
        for sname, sn, st in _scene_timings:
            rate = f"{sn / st:.2f} fr/s" if st > 0 else "  -   "
            print(f"  {sname:<{col}}  {sn:4d} frames  {st / 60:5.1f} min  ({rate})")
        print(f"  {'TOTAL':<{col}}  {len(manifest_rows):4d} frames  {total_min:5.1f} min")
    print(f"Frames:   {frames_dir}")
    print(f"Manifest: {manifest_path}")

    if stopped_early:
        # Abort the whole cell (later views, stitching, other calls).
        raise RenderStopped(
            f"Render stopped by STOP file after {len(manifest_rows)} frames - "
            "rest of the cell skipped.")

    return plan