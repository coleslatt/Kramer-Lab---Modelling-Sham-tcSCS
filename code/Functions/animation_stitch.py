# ============================================================
# STITCH FRAMES INTO GIF / MP4
#
# Adapted from make_gif / make_gif_with_blend ("The Goat") in
# full_body_sim_notebook. Changes:
#   - frame order comes from manifest.csv (falls back to a
#     natural sort of the PNG names)
#   - optional current label stamped on each frame ("250 mA")
#   - frames are streamed, so full-size renders don't fill RAM
#   - optional MP4 (needs imageio + imageio-ffmpeg)
#
# Output goes next to the frames:
#   final:   <config>/Animations/<name>/<view>/<config>_<name>_<view>.gif / .mp4
#   sample:  <config>/Animations/<name>/<view>_preview/<config>_<name>_<view>_SAMPLE.gif
#   side by side: <config>/Animations/<name>/<config>_<name>_<view1>_vs_<view2>.mp4
#   interactive:  <config>/Animations/<name>/<config>_<name>_<view1>_vs_<view2>_interactive.html
# (file names always start with the config name)
#
# The camera path comes from the script's "view" (pass `view` only
# if you rendered with a different one). sample=True
# stitches the preview frames (only_scenes / frame_step /
# max_frames renders) instead of a full render, names the file
# _SAMPLE and stamps "SAMPLE" top-centre so it can't be
# mistaken for the final.
# ============================================================

import csv
import json
import math
import os
import re
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont
from animation_capture import (
    SCRIPT_VIEW, list_frame_files, animation_paths, parse_frame_name,
    view_label, build_view_track,
)


def natural_key(s):
    """Split a string into text/number chunks for natural sorting."""
    return [int(t) if t.isdigit() else t.lower() for t in re.findall(r"\d+|\D+", s)]


def _load_frame_list(animation_dir, frames_dir):
    """Return [(path, manifest_row_or_None), ...] in playback order."""
    manifest = Path(animation_dir) / "manifest.csv"

    if manifest.exists():
        with open(manifest, newline="", encoding="utf-8") as fh:
            rows = list(csv.DictReader(fh))
        return [(Path(frames_dir) / r["file"], r) for r in rows]

    # No manifest: use the frame numbers encoded in the names.
    files = [Path(p) for p in list_frame_files(frames_dir)]
    if not files:
        files = sorted(Path(frames_dir).glob("*.png"), key=lambda p: natural_key(p.name))
    return [(p, None) for p in files]


def _target_size(first_size, scale):
    if isinstance(scale, (tuple, list)) and len(scale) == 2:
        return tuple(map(int, scale))
    if isinstance(scale, (int, float)) and scale > 0:
        return (int(first_size[0] * scale), int(first_size[1] * scale))
    return first_size


def _get_font(size_px):
    for name in ("arial.ttf", "Arial.ttf", "DejaVuSans.ttf"):
        try:
            return ImageFont.truetype(name, size_px)
        except OSError:
            pass
    return ImageFont.load_default()


# Text size for all labels (fraction of frame height): current,
# config/diameter, Back/Front titles, SAMPLE.
LABEL_TEXT_FRAC = 0.032


def _stamp_lines(image, lines, font, position="bottom_right", spacing=1.3):
    """Stamp several lines stacked in one corner (first line on top)."""
    lines = [l for l in lines if l]
    if not lines:
        return image
    step = int(font.size * spacing) if hasattr(font, "size") else 16
    for k, line in enumerate(lines):
        if "bottom" in position:
            offset = -(len(lines) - 1 - k) * step   # move up from the bottom
        else:
            offset = k * step                       # move down from the top
        _stamp_label(image, line, font, position, y_offset=offset)
    return image


def _stamp_label(image, text, font, position="bottom_left", y_offset=0):
    """Draw `text` with a dark outline so it reads on any background."""
    draw = ImageDraw.Draw(image)
    margin = int(0.03 * image.height)
    bbox = draw.textbbox((0, 0), text, font=font)
    w, h = bbox[2] - bbox[0], bbox[3] - bbox[1]

    if "center" in position:
        x = (image.width - w) // 2
    else:
        x = margin if "left" in position else image.width - w - margin
    y = image.height - h - margin if "bottom" in position else margin
    y += int(y_offset)

    stroke = max(1, int(0.08 * h))
    draw.text((x, y), text, font=font, fill=(255, 255, 255),
              stroke_width=stroke, stroke_fill=(0, 0, 0))
    return image


def _frames_source(animation, view, sample):
    """(render_dir, frames_dir) for the final render or the sample/preview."""
    _, _, render_dir, frames_dir = animation_paths(animation, view, preview=sample)

    if not list_frame_files(frames_dir):
        _, _, other_dir, other_frames = animation_paths(animation, view, preview=not sample)
        hint = ""
        if list_frame_files(other_frames):
            hint = (
                "\nFrames DO exist in:\n" + other_frames
                + ("\nUse sample=False for the full render." if sample
                   else "\nThat's a preview render - use sample=True for a sample GIF.")
            )
        raise FileNotFoundError(f"No frames in:\n{frames_dir}{hint}")

    return render_dir, frames_dir


def _frame_number(path, row):
    if row is not None:
        return int(row["frame"])
    info = parse_frame_name(str(path))
    return info["frame"] if info else -1


def _effective_fps(animation, view, sample):
    """
    Playback rate that keeps real time. For a sample rendered every
    Nth frame, that's fps / N (read from the manifest's time stamps).
    """
    fps = float(animation["fps"])
    if not sample:
        return fps
    render_dir, _ = _frames_source(animation, view, sample)
    manifest = Path(render_dir) / "manifest.csv"
    if not manifest.exists():
        return fps
    with open(manifest, newline="", encoding="utf-8") as fh:
        times = [float(r["time_s"]) for r in csv.DictReader(fh)]
    gaps = sorted(b - a for a, b in zip(times, times[1:]) if b > a)
    if not gaps:
        return fps
    return 1.0 / gaps[len(gaps) // 2]


def _out_path(animation, view, sample, ext):
    render_dir, _ = _frames_source(animation, view, sample)
    label = view_label(build_view_track(animation, view))
    suffix = "_SAMPLE" if sample else ""
    return os.path.join(render_dir, f"{animation['config']}_{animation['name']}_{label}{suffix}.{ext}")


def _speed_for(row, speed):
    """Playback speed for one manifest row (1.0 = real time)."""
    if not speed or row is None:
        return 1.0
    scenes = speed.get("scenes")
    if scenes is not None and row["scene"] not in scenes:
        return 1.0
    c = float(row["current_mA"])
    segments = speed["segments"]
    for k, (lo, hi, factor) in enumerate(segments):
        last = k == len(segments) - 1
        if lo <= c < hi or (last and c == hi):
            return float(factor)
    return 1.0


def _playback_plan(rows, fps_out, speed, source_fps):
    """
    Map output frames to source frames: [(source index, fraction), ...].

    Each source frame normally lasts its own time step; dividing by
    the playback speed stretches (slow motion) or shrinks (fast) it.
    Output frames are then sampled at fps_out, so slowed parts repeat
    or cross-fade frames and fast parts skip frames.
    """
    times = [float(r["time_s"]) if r is not None else i / source_fps for i, r in enumerate(rows)]
    steps = [b - a for a, b in zip(times, times[1:]) if b > a]
    typical = sorted(steps)[len(steps) // 2] if steps else 1.0 / source_fps
    dts = [(b - a) if b > a else typical for a, b in zip(times, times[1:])] + [typical]

    durations = [dt / _speed_for(r, speed) for dt, r in zip(dts, rows)]
    starts, t = [], 0.0
    for d in durations:
        starts.append(t)
        t += d
    total = t

    plan, i = [], 0
    n_out = max(1, int(round(total * fps_out)))
    for k in range(n_out):
        tk = k / fps_out + 1e-9
        while i + 1 < len(rows) and starts[i + 1] <= tk:
            i += 1
        plan.append((i, min(1.0, max(0.0, (tk - starts[i]) / durations[i]))))
    return plan, total, sum(dts)


# ============================================================
# COLOUR SCALE OVERLAY
#
# Replaces Sim4Life's own scale bar (hidden during rendering).
# Colours: the default Sim4Life palette, sampled from its scale
# bar (30 levels, black at the minimum -> white at the maximum).
# Range and dB reference: read from the viewer at render time
# (colorbar.json next to the frames), falling back to the
# script's "colorbar" settings.
# ============================================================

SIM4LIFE_BAR_STOPS = [   # (position 0 = bottom/min .. 1 = top/max, RGB)
    (0.0000, (0, 0, 0)),
    (0.0333, (0, 19, 43)),
    (0.0667, (0, 38, 87)),
    (0.1037, (0, 55, 129)),
    (0.1370, (0, 44, 151)),
    (0.1704, (0, 33, 173)),
    (0.2074, (8, 23, 191)),
    (0.2407, (52, 14, 191)),
    (0.2741, (96, 6, 191)),
    (0.3111, (134, 0, 184)),
    (0.3444, (156, 0, 162)),
    (0.3778, (178, 0, 140)),
    (0.4148, (198, 0, 109)),
    (0.4481, (215, 0, 65)),
    (0.4815, (233, 0, 21)),
    (0.5185, (244, 21, 0)),
    (0.5519, (248, 65, 0)),
    (0.5852, (253, 109, 0)),
    (0.6222, (255, 140, 0)),
    (0.6556, (255, 162, 0)),
    (0.6889, (255, 184, 0)),
    (0.7259, (255, 202, 15)),
    (0.7593, (255, 219, 37)),
    (0.7926, (255, 236, 59)),
    (0.8296, (255, 243, 92)),
    (0.8630, (255, 249, 128)),
    (0.8963, (255, 254, 164)),
    (0.9333, (255, 255, 195)),
    (0.9667, (255, 255, 225)),
    (1.0000, (255, 255, 255)),
]

COLORBAR_DEFAULTS = {
    "scalar_range": (-40.0, 0.0),
    "decibel_reference": 1e4,
    "title": "|dE_parallel/ds|",
    "units": "dB({ref} V/m²)",   # {ref} -> e.g. 1e+4
}


def _bar_colour(pos):
    pos = min(1.0, max(0.0, pos))
    for (p0, c0), (p1, c1) in zip(SIM4LIFE_BAR_STOPS, SIM4LIFE_BAR_STOPS[1:]):
        if pos <= p1:
            u = 0.0 if p1 == p0 else (pos - p0) / (p1 - p0)
            return tuple(int(round(a + (b - a) * u)) for a, b in zip(c0, c1))
    return SIM4LIFE_BAR_STOPS[-1][1]


def _format_ref(ref):
    """10000 -> '1e+4' (the way Sim4Life's bar writes it)."""
    ref = float(ref)
    if ref <= 0:
        return f"{ref:g}"
    exp = int(math.floor(math.log10(ref)))
    mant = ref / 10 ** exp
    return (f"{mant:g}" if mant != 1 else "1") + f"e{'+' if exp >= 0 else '-'}{abs(exp)}"


def colorbar_settings(animation, render_dir):
    """Range/reference/title for the overlay of one render."""
    meta = dict(COLORBAR_DEFAULTS)
    path = os.path.join(render_dir, "colorbar.json")
    if os.path.exists(path):
        with open(path, encoding="utf-8") as fh:
            meta.update(json.load(fh))
    meta.update(animation.get("colorbar", {}))   # script settings win
    return meta


def _nice_ticks(lo, hi, target=5):
    span = abs(hi - lo) or 1.0
    raw = span / (target - 1)
    mag = 10 ** math.floor(math.log10(raw))
    step = min((m * mag for m in (1, 2, 2.5, 5, 10)), key=lambda v: abs(v - raw))
    start = math.ceil(min(lo, hi) / step) * step
    ticks, v = [], start
    while v <= max(lo, hi) + 1e-9:
        ticks.append(round(v, 6))
        v += step
    return ticks


def build_colorbar_overlay(frame_size, meta, height_frac=0.36, scale=0.8):
    """
    RGBA image of the scale bar, sized for a frame of `frame_size`:
    title + units on top, gradient bar, ticks with values on the right.
    `scale` shrinks text and bar width (0.8 = 20% smaller);
    `height_frac` is the bar height as a fraction of the frame.
    """
    W, H = frame_size
    lo, hi = (float(v) for v in meta["scalar_range"])
    title = meta["title"]
    units = meta["units"].format(ref=_format_ref(meta["decibel_reference"]))

    title_font = _get_font(max(9, int(0.032 * scale * H)))
    tick_font = _get_font(max(8, int(0.03 * scale * H)))
    bar_w = max(6, int(0.04 * scale * W))
    bar_h = max(40, int(height_frac * H))
    pad = max(2, int(0.006 * H))
    stroke = max(1, int(0.003 * H))

    probe = ImageDraw.Draw(Image.new("RGBA", (1, 1)))
    def size(text, font):
        b = probe.textbbox((0, 0), text, font=font, stroke_width=stroke)
        return b[2] - b[0], b[3] - b[1]

    ticks = _nice_ticks(lo, hi)
    tick_labels = [f"{t:g}" for t in ticks]
    tw = max(size(t, tick_font)[0] for t in tick_labels)
    th = size("0", tick_font)[1]
    t1w, t1h = size(title, title_font)
    t2w, t2h = size("[" + units + "]", title_font)

    head = t1h + t2h + 3 * pad
    width = max(bar_w + pad * 3 + tw, t1w, t2w) + 2 * stroke
    height = head + bar_h + th
    overlay = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)

    def text(xy, t, font):
        draw.text(xy, t, font=font, fill=(255, 255, 255, 255),
                  stroke_width=stroke, stroke_fill=(0, 0, 0, 255))

    text((stroke, 0), title, title_font)
    text((stroke, t1h + pad), "[" + units + "]", title_font)

    x0, y0 = stroke, head + th // 2
    for y in range(bar_h):
        pos = 1.0 - y / max(1, bar_h - 1)     # top = max
        draw.line([(x0, y0 + y), (x0 + bar_w - 1, y0 + y)], fill=_bar_colour(pos) + (255,))
    draw.rectangle([x0 - 1, y0 - 1, x0 + bar_w, y0 + bar_h], outline=(0, 0, 0, 255), width=max(1, stroke // 2))

    for t, label in zip(ticks, tick_labels):
        frac = (t - min(lo, hi)) / (abs(hi - lo) or 1.0)
        y = y0 + int(round((1.0 - frac) * (bar_h - 1)))
        draw.line([(x0 + bar_w, y), (x0 + bar_w + pad, y)], fill=(255, 255, 255, 255), width=max(1, stroke))
        text((x0 + bar_w + 2 * pad, y - th // 2 - stroke), label, tick_font)

    return overlay


# ============================================================
# HOTSPOT SPHERE LEGEND  (sphere colour = activation threshold, log scale)
# ============================================================

SPHERE_LEGEND_TITLE = "Hotspot threshold"
SPHERE_LEGEND_UNITS = "mA, log scale"
SPHERE_LEGEND_TICKS = (5, 10, 20, 50, 100, 200, 500)
_FALLBACK_SPHERE_PALETTE = [          # hotspot_marking "lime_purple"
    (0.00, (0.70, 1.00, 0.00)),
    (0.35, (0.00, 1.00, 0.55)),
    (0.65, (0.10, 0.45, 1.00)),
    (1.00, (0.72, 0.15, 1.00)),
]


def hotspot_palette_stops(palette=None):
    """
    ([(pos, (r, g, b) 0-255), ...], min_mA, max_mA) for the hotspot sphere
    palette (hotspot_marking.HOTSPOT_PALETTES). Positions are fractions of
    the log10 scale from min_mA to max_mA - the same mapping the spheres use.
    """
    raw, lo, hi = None, 5.0, 500.0
    try:
        from hotspot_marking import HOTSPOT_PALETTES, HOTSPOT_COLOR_MIN_MA, HOTSPOT_COLOR_MAX_MA
        raw = HOTSPOT_PALETTES.get(palette or "lime_purple")
        lo, hi = float(HOTSPOT_COLOR_MIN_MA), float(HOTSPOT_COLOR_MAX_MA)
    except Exception:
        pass
    try:
        stops = [(float(p), tuple(int(round(255 * float(c))) for c in rgb)) for p, rgb in raw]
        assert len(stops) >= 2 and 0 < lo < hi
    except Exception:
        stops = [(p, tuple(int(round(255 * c)) for c in rgb)) for p, rgb in _FALLBACK_SPHERE_PALETTE]
        lo, hi = 5.0, 500.0
    return stops, lo, hi


def _palette_colour(stops, pos):
    pos = min(1.0, max(0.0, pos))
    for (p0, c0), (p1, c1) in zip(stops, stops[1:]):
        if pos <= p1:
            u = 0.0 if p1 == p0 else (pos - p0) / (p1 - p0)
            return tuple(int(round(a + (b - a) * u)) for a, b in zip(c0, c1))
    return stops[-1][1]


def build_sphere_legend_overlay(frame_size, palette=None, height_frac=0.24, scale=0.65):
    """
    RGBA legend for the hotspot sphere colours (activation threshold, log
    scale), drawn in the same style and size as the |dE/ds| bar overlay.
    """
    W, H = frame_size
    stops, lo, hi = hotspot_palette_stops(palette)
    span = math.log10(hi) - math.log10(lo)

    title_font = _get_font(max(9, int(0.032 * scale * H)))
    tick_font = _get_font(max(8, int(0.03 * scale * H)))
    bar_w = max(6, int(0.04 * scale * W))
    bar_h = max(40, int(height_frac * H))
    pad = max(2, int(0.006 * H))
    stroke = max(1, int(0.003 * H))

    probe = ImageDraw.Draw(Image.new("RGBA", (1, 1)))
    def size(text, font):
        b = probe.textbbox((0, 0), text, font=font, stroke_width=stroke)
        return b[2] - b[0], b[3] - b[1]

    ticks = [t for t in SPHERE_LEGEND_TICKS if lo <= t <= hi]
    labels = [f"{t:g}" for t in ticks]
    units = "[" + SPHERE_LEGEND_UNITS + "]"
    tw = max(size(t, tick_font)[0] for t in labels)
    th = size("0", tick_font)[1]
    t1w, t1h = size(SPHERE_LEGEND_TITLE, title_font)
    t2w, t2h = size(units, title_font)

    head = t1h + t2h + 3 * pad
    width = max(bar_w + pad * 3 + tw, t1w, t2w) + 2 * stroke
    height = head + bar_h + th
    overlay = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)

    def text(xy, t, font):
        draw.text(xy, t, font=font, fill=(255, 255, 255, 255),
                  stroke_width=stroke, stroke_fill=(0, 0, 0, 255))

    text((stroke, 0), SPHERE_LEGEND_TITLE, title_font)
    text((stroke, t1h + pad), units, title_font)

    x0, y0 = stroke, head + th // 2
    for y in range(bar_h):
        pos = 1.0 - y / max(1, bar_h - 1)     # top = highest threshold
        draw.line([(x0, y0 + y), (x0 + bar_w - 1, y0 + y)], fill=_palette_colour(stops, pos) + (255,))
    draw.rectangle([x0 - 1, y0 - 1, x0 + bar_w, y0 + bar_h], outline=(0, 0, 0, 255), width=max(1, stroke // 2))

    for t, label in zip(ticks, labels):
        frac = (math.log10(t) - math.log10(lo)) / span
        y = y0 + int(round((1.0 - frac) * (bar_h - 1)))
        draw.line([(x0 + bar_w, y), (x0 + bar_w + pad, y)], fill=(255, 255, 255, 255), width=max(1, stroke))
        text((x0 + bar_w + 2 * pad, y - th // 2 - stroke), label, tick_font)

    return overlay


def sphere_legend_html(palette=None):
    """HTML block for the interactive page (same layout as the |dE/ds| bar)."""
    stops, lo, hi = hotspot_palette_stops(palette)
    span = math.log10(hi) - math.log10(lo)
    grad = ", ".join(f"rgb{c} {p * 100:.2f}%" for p, c in stops)
    ticks = "".join(
        f'<span style="bottom:{(math.log10(t) - math.log10(lo)) / span * 100:.2f}%">{t:g}</span>'
        for t in SPHERE_LEGEND_TICKS if lo <= t <= hi)
    return (f'<div class="bartitle">{SPHERE_LEGEND_TITLE}<br><small>[{SPHERE_LEGEND_UNITS}]</small></div>'
            f'<div class="barbody"><div class="grad" style="background:linear-gradient(to top, {grad})"></div>'
            f'<div class="ticks">{ticks}</div></div>')


def iter_stitch_frames(
    animation,
    view=SCRIPT_VIEW,
    sample=False,
    frame_range=None,
    scale=None,
    blend_steps=0,
    label_format="{current_mA:.0f} mA",
    label_scenes=None,
    label_position="bottom_left",
    speed=None,
    fps_out=None,
    smooth_slowmo=True,
    config_label="Config: {config}",
    diameter_label="Diameter: {diameter}",
    title=None,
    colorbar=True,
    colorbar_scenes="same as label_scenes",
    colorbar_height=0.24,
    colorbar_scale=0.65,
    sphere_legend=True,
    end_hold_s=1.5,
    only_outputs=None,
):
    """
    Yield RGB frames ready for encoding, in playback order.
    (only_outputs: set of output-frame indices to produce - used to
    sample frames for the GIF palette without building them all.)

    sample:        use the preview frames and stamp "SAMPLE"
    frame_range:   (first, last) timeline frame numbers to include,
                   e.g. (52, 119) to drop frames at the start
    scale:         None, a factor (0.5), or (width, height)
    blend_steps:   cross-faded in-between frames per pair (ignored
                   when `speed` is used)
    label_format:  text stamped on each frame, using manifest
                   columns (current_mA, scene, ...). None = no label.
    label_scenes:  only label these scene names (None = all)
    speed:         variable playback speed by current, e.g.
                     {"scenes": ["ramp_current"],
                      "segments": [(0, 50, 0.3), (50, 500, 1.5)]}
                   = 0-50 mA at 0.3x (slow), 50-500 mA at 1.5x.
                   Everything else plays in real time.
    fps_out:       output frame rate (needed with `speed`)
    smooth_slowmo: cross-fade between frames in slowed sections
                   instead of holding each frame
    config_label:  bottom-right, top line ({config} = "DV-U"). None = off.
    diameter_label: bottom-right, under it ({diameter} = "15 µm"). None = off.
    title:         optional text stamped top-right (e.g. "Back")
    colorbar:      overlay the colour scale (top-left). False = none.
    colorbar_scenes: scenes that show it; default = label_scenes
    colorbar_height: bar height as a fraction of the frame height
                   (0.24; was 0.36 - both legends made smaller 2026-11-24)
    colorbar_scale: text / bar-width scale of both legends (0.65; was 0.8)
    sphere_legend: hotspot-sphere colour legend under the |dE/ds| bar
                   (same scenes; skipped for a sphere-free render)
    end_hold_s:    the final, unchanging stretch (the 500 mA hold) is
                   played for exactly this many seconds. None = as rendered.
    """
    animation_dir, frames_dir = _frames_source(animation, view, sample)
    frame_list = _load_frame_list(animation_dir, frames_dir)

    if frame_range is not None:
        lo, hi = frame_range
        frame_list = [
            (p, r) for p, r in frame_list
            if lo <= _frame_number(p, r) <= hi
        ]

    if not frame_list:
        raise ValueError(f"No frames found in {frames_dir} (frame_range={frame_range})")

    if sample:
        print(f"SAMPLE from {len(frame_list)} preview frames in:\n{frames_dir}")

    rows = [r for _, r in frame_list]

    # Final hold: find the trailing run of identical frames (same
    # current, transparency and camera) and replace it with exactly
    # end_hold_s seconds of the first frame of that run.
    hold_frames = 0
    if end_hold_s is not None and rows and rows[-1] is not None:
        key = lambda r: (r.get("current_mA"), r.get("body_transparency"), r.get("view_tag"))
        tail = len(rows) - 1
        while tail > 0 and key(rows[tail - 1]) == key(rows[-1]):
            tail -= 1
        frame_list, rows = frame_list[:tail + 1], rows[:tail + 1]
        hold_frames = max(0, int(round(float(end_hold_s) * float(fps_out or animation["fps"]))) - 1)

    if speed:
        source_fps = float(animation["fps"])
        plan, out_len, in_len = _playback_plan(rows, fps_out or source_fps, speed, source_fps)
        print(f"Variable speed: {in_len:.1f} s of animation -> {out_len:.1f} s of playback "
              f"({len(plan)} output frames)")
    else:
        plan = []
        for i in range(len(frame_list)):
            if i > 0 and blend_steps > 0:
                plan += [(i - 1, step / (blend_steps + 1)) for step in range(1, blend_steps + 1)]
            plan.append((i, 0.0))

    plan += [(len(frame_list) - 1, 0.0)] * hold_frames

    size = None
    font = None
    cache = {}
    bar_overlay = None
    sphere_overlay = None
    if colorbar_scenes == "same as label_scenes":
        colorbar_scenes = label_scenes
    d = animation.get("diameter_um")
    diameter = "all" if d is None else f"{float(d):g} µm"

    def load(i):
        if i not in cache:
            im = Image.open(frame_list[i][0]).convert("RGB")
            if im.size != size:
                im = im.resize(size, Image.Resampling.LANCZOS)
            cache[i] = im
            for old in [k for k in cache if k < i - 1]:
                del cache[old]
        return cache[i]

    if only_outputs == "count":
        yield len(plan)
        return

    for n_out, (i, frac) in enumerate(plan):
        if only_outputs is not None and n_out not in only_outputs:
            continue
        if size is None:
            with Image.open(frame_list[0][0]) as first:
                size = _target_size(first.size, scale)
            font = _get_font(max(10, int(LABEL_TEXT_FRAC * size[1])))
            if colorbar:
                bar_overlay = build_colorbar_overlay(
                    size, colorbar_settings(animation, animation_dir), colorbar_height, colorbar_scale
                )
                # Top-left corner.
                bar_xy = (int(0.03 * size[1]), int(0.03 * size[1]))
            if sphere_legend and animation.get("show_hotspots", True) is not False:
                sphere_overlay = build_sphere_legend_overlay(
                    size, animation.get("hotspot_palette"), colorbar_height, colorbar_scale)
                # Under the |dE/ds| bar (top-left if there is no bar).
                gap_px = int(0.03 * size[1])
                top = (gap_px + bar_overlay.height + gap_px) if bar_overlay is not None else gap_px
                sphere_xy = (gap_px, top)

        blend = frac > 1e-6 and i + 1 < len(frame_list) and (
            (not speed and blend_steps > 0)
            or (speed and smooth_slowmo and _speed_for(rows[i], speed) < 1.0)
        )
        out = Image.blend(load(i), load(i + 1), frac) if blend else load(i).copy()

        # Label from the nearest real frame, after blending (no ghosting).
        row = rows[i + 1] if blend and frac >= 0.5 else rows[i]
        if (
            label_format
            and row is not None
            and (label_scenes is None or row["scene"] in label_scenes)
        ):
            values = {
                k: (float(v) if k in ("current_mA", "projection_scale",
                                      "body_transparency") and v != "" else v)
                for k, v in row.items()
            }
            _stamp_label(out, label_format.format(**values), font, label_position)

        info = [
            config_label.format(config=animation["config"]) if config_label else None,
            diameter_label.format(diameter=diameter) if diameter_label else None,
        ]
        if any(info):
            _stamp_lines(out, info, font, "bottom_right")

        if bar_overlay is not None and row is not None and (
            colorbar_scenes is None or row["scene"] in colorbar_scenes
        ):
            out.paste(bar_overlay, bar_xy, bar_overlay)

        if sphere_overlay is not None and row is not None and (
            colorbar_scenes is None or row["scene"] in colorbar_scenes
        ):
            out.paste(sphere_overlay, sphere_xy, sphere_overlay)

        if title:
            _stamp_label(out, title, font, "top_right")

        if sample:
            _stamp_label(out, "SAMPLE", font, "top_center")

        yield out


def build_shared_palette(sample_frames, colors=256):
    """
    One palette for the whole GIF, from a montage of sample frames.
    Every frame is then mapped to the SAME colours, so anything that
    doesn't change on screen (scale bar, labels, spheres) stays
    pixel-identical between frames - no shimmer.
    """
    thumbs = [f.convert("RGB") for f in sample_frames]
    w = max(t.width for t in thumbs)
    montage = Image.new("RGB", (w, sum(t.height for t in thumbs)))
    y = 0
    for t in thumbs:
        montage.paste(t, (0, y))
        y += t.height
    return montage.quantize(colors=colors, method=Image.Quantize.MEDIANCUT,
                            dither=Image.Dither.NONE)


def _sample_indices(total, n=40):
    if total <= n:
        return set(range(total))
    return {int(round(k * (total - 1) / (n - 1))) for k in range(n)}


def _write_gif(frames, out_path, fps, dither=False, palette=None):
    """
    palette: a shared palette image (build_shared_palette). None =
             a separate palette per frame (the old behaviour, which
             makes static gradients shimmer).
    dither:  False keeps identical pixels identical between frames
             (recommended); True adds noise that changes every frame.
    """
    dither_mode = Image.Dither.FLOYDSTEINBERG if dither else Image.Dither.NONE
    if palette is not None:
        quantized = (fr.quantize(palette=palette, dither=dither_mode) for fr in frames)
    else:
        quantized = (
            fr.quantize(colors=256, method=Image.Quantize.MEDIANCUT, dither=dither_mode)
            for fr in frames
        )
    first = next(quantized)
    first.save(
        out_path, save_all=True, append_images=quantized, loop=0,
        duration=int(round(1000.0 / fps)), optimize=True, disposal=2,
    )
    print(f"GIF saved to: {out_path}  ({fps:g} fps)")
    return out_path


def _write_mp4(frames, out_path, fps, quality=8):
    try:
        import imageio.v2 as imageio
        import numpy as np
    except ImportError:
        raise ImportError(
            "MP4 export needs imageio and imageio-ffmpeg. In a cell, run:\n"
            "%pip install imageio imageio-ffmpeg"
        )
    writer = imageio.get_writer(out_path, fps=fps, codec="libx264", quality=quality,
                                pixelformat="yuv420p", macro_block_size=2)
    n = 0
    try:
        for fr in frames:
            w, h = fr.size  # H.264 needs even dimensions
            if w % 2 or h % 2:
                fr = fr.crop((0, 0, w - w % 2, h - h % 2))
            writer.append_data(np.asarray(fr))
            n += 1
    finally:
        writer.close()
    print(f"MP4 saved to: {out_path} ({n} frames, {n / fps:.1f} s)")
    return out_path


def make_animation_gif(animation, view=SCRIPT_VIEW, sample=False, frame_range=None,
                       fps=None, scale=0.5, blend_steps=0, dither=False,
                       speed=None, smooth_slowmo=True, shared_palette=True, **label_kw):
    """
    GIF of the rendered frames (scaled down by default: GIFs get big).
    sample=True builds a clearly-marked sample from the preview frames.
    speed=...   variable playback speed by current (see iter_stitch_frames).
    """
    fps = fps or _effective_fps(animation, view, sample)

    def frames(only=None):
        return iter_stitch_frames(animation, view, sample, frame_range, scale=scale,
                                  blend_steps=blend_steps, speed=speed, fps_out=fps,
                                  smooth_slowmo=smooth_slowmo, only_outputs=only, **label_kw)

    palette = None
    if shared_palette:
        total = next(frames("count"))
        palette = build_shared_palette(list(frames(_sample_indices(total))))
    return _write_gif(frames(), _out_path(animation, view, sample, "gif"), fps, dither, palette)


def make_animation_mp4(animation, view=SCRIPT_VIEW, sample=False, frame_range=None,
                       fps=None, scale=None, blend_steps=0, quality=8,
                       speed=None, smooth_slowmo=True, **label_kw):
    """MP4 (H.264) of the rendered frames. Needs imageio + imageio-ffmpeg."""
    fps = fps or _effective_fps(animation, view, sample)
    frames = iter_stitch_frames(animation, view, sample, frame_range, scale=scale,
                                blend_steps=blend_steps, speed=speed, fps_out=fps,
                                smooth_slowmo=smooth_slowmo, **label_kw)
    return _write_mp4(frames, _out_path(animation, view, sample, "mp4"), fps, quality)


def make_side_by_side(
    animation,
    views,
    titles=None,
    sample=False,
    fmt="gif",
    fps=None,
    scale=0.5,
    speed=None,
    smooth_slowmo=True,
    gap=8,
    shared_palette=True,
    config_label="Config: {config}",
    diameter_label="Diameter: {diameter}",
    colorbar=True,
    sphere_legend=True,
    **label_kw,
):
    """
    Play several renders of the same script side by side, frame-locked
    (e.g. back and front). Each panel uses the same speed profile and
    labels; the colour scale is drawn once on the first panel (top-left)
    and the config/diameter labels once on the last panel (bottom-right).

        make_side_by_side(MASTER_ANIMATION, [BACK_VIEW, FRONT_VIEW],
                          titles=["Back", "Front"], speed=RAMP_SPEED)

    fmt: "gif" or "mp4". Output goes to Animations/<name>/.
    """
    views = list(views)
    titles = list(titles) if titles else [None] * len(views)
    fps = fps or _effective_fps(animation, views[0], sample)

    # Same script -> same timeline; check before encoding.
    lengths = []
    for v in views:
        render_dir, frames_dir = _frames_source(animation, v, sample)
        lengths.append(len(_load_frame_list(render_dir, frames_dir)))
    if len(set(lengths)) != 1:
        raise ValueError(
            f"Renders have different frame counts {lengths} - render every view "
            "with the same script (and the same preview settings) first."
        )

    def streams(only=None):
        return [
            iter_stitch_frames(
                animation, v, sample, scale=scale, speed=speed, fps_out=fps,
                smooth_slowmo=smooth_slowmo, title=t,
                config_label=(config_label if k == len(views) - 1 else None),
                diameter_label=(diameter_label if k == len(views) - 1 else None),
                colorbar=(colorbar if k == 0 else False),
                sphere_legend=(sphere_legend if k == 0 else False),
                only_outputs=only,
                **label_kw,
            )
            for k, (v, t) in enumerate(zip(views, titles))
        ]

    def combined(only=None):
        for panels in zip(*streams(only)):
            w = sum(p.width for p in panels) + gap * (len(panels) - 1)
            h = max(p.height for p in panels)
            canvas = Image.new("RGB", (w, h), (0, 0, 0))
            x = 0
            for p in panels:
                canvas.paste(p, (x, 0))
                x += p.width + gap
            yield canvas

    labels = [view_label(build_view_track(animation, v)) for v in views]
    suffix = "_SAMPLE" if sample else ""
    out_dir = os.path.join(animation_paths(animation, views[0])[1], animation["name"])
    out_path = os.path.join(out_dir, f"{animation['config']}_{animation['name']}_{'_vs_'.join(labels)}{suffix}.{fmt}")

    if fmt == "gif":
        palette = None
        if shared_palette:
            total = next(streams("count")[0])
            palette = build_shared_palette(list(combined(_sample_indices(total))))
        return _write_gif(combined(), out_path, fps, dither=False, palette=palette)
    return _write_mp4(combined(), out_path, fps)


def side_by_side_outputs(animation, views):
    """(mp4 path, interactive html path) that make_side_by_side /
    make_interactive_html write for these views."""
    labels = [view_label(build_view_track(animation, v)) for v in views]
    out_dir = os.path.join(animation_paths(animation, views[0])[1], animation["name"])
    base = os.path.join(out_dir, f"{animation['config']}_{animation['name']}_{'_vs_'.join(labels)}")
    return base + ".mp4", base + "_interactive.html"


def make_contact_sheet(animation, view=SCRIPT_VIEW, sample=False, every_s=1.0,
                       columns=6, tile=320, show=True):
    """
    One frame per `every_s` seconds of animation, tiled into a single
    labelled image (time, scene, current, camera) - a storyboard of
    the render for a quick review.
    """
    render_dir, frames_dir = _frames_source(animation, view, sample)
    rows = _load_frame_list(render_dir, frames_dir)
    rows = [(p, r) for p, r in rows if r is not None]
    if not rows:
        raise ValueError("Contact sheet needs the manifest.csv from a render.")

    picks, next_t = [], 0.0
    for path, r in rows:
        t = float(r["time_s"])
        if t + 1e-9 >= next_t:
            picks.append((path, r))
            next_t = (math.floor(t / every_s + 1e-9) + 1) * every_s
    # Always include the last frame.
    if picks[-1][0] != rows[-1][0]:
        picks.append(rows[-1])

    with Image.open(picks[0][0]) as im:
        w, h = im.size
    tw, th = tile, int(tile * h / w)
    bar = max(16, tw // 14)
    n_rows = math.ceil(len(picks) / columns)
    sheet = Image.new("RGB", (columns * tw, n_rows * (th + bar)), (25, 25, 25))
    draw = ImageDraw.Draw(sheet)
    font = _get_font(int(bar * 0.62))

    for k, (path, r) in enumerate(picks):
        rr, cc = divmod(k, columns)
        x, y = cc * tw, rr * (th + bar)
        with Image.open(path) as im:
            sheet.paste(im.convert("RGB").resize((tw, th), Image.Resampling.LANCZOS), (x, y + bar))
        label = (f"{float(r['time_s']):.1f}s  {r['scene']}  "
                 f"{float(r['current_mA']):.0f} mA  {r['view_tag']}")
        draw.text((x + 4, y + 2), label, fill=(255, 255, 255), font=font)

    suffix = "_SAMPLE" if sample else ""
    out = os.path.join(render_dir, f"{animation['config']}_{animation['name']}_{os.path.basename(render_dir)}{suffix}_sheet.png")
    sheet.save(out)
    print(f"Contact sheet ({len(picks)} frames, every {every_s:g}s): {out}")

    if show:
        try:
            from IPython.display import Image as IPImage, display
            display(IPImage(filename=out, width=min(sheet.width, 1100)))
        except ImportError:
            pass
    return out


# ============================================================
# INTERACTIVE HTML  (current slider over the close-up frames)
#
# One self-contained .html: the back and front renders side by
# side, one frame per whole mA (0..500), chosen with a slider, a
# number box, a play button or the arrow keys (Shift = 10 mA).
# Only the close-up scenes are used (pause_at_0mA, the ramps,
# hold_500mA). Frames are cropped to the content, downscaled and
# stored as WebP inside the page.
#
#   make_interactive_html(DV_U_ANIM, [BACK_VIEW, FRONT_VIEW])
#   make_interactive_html(render_dirs=[r"...\POSTtocheckcamP",
#                                      r"...\ANTtocheckcamPANT"])
#
# Encoded frames are cached in Animations/<name>/_interactive_cache,
# so re-running (e.g. with another page title) only rebuilds the page.
# ============================================================

import base64
import io
import time

from PIL import ImageChops

INTERACTIVE_SCENES = ("pause_at_0mA", "ramp_0_100", "ramp_100_500", "hold_500mA")


def _frames_by_current(render_dir, scenes):
    """{whole mA: frame path} from manifest rows in `scenes` (first frame per mA)."""
    manifest = os.path.join(render_dir, "manifest.csv")
    if not os.path.exists(manifest):
        raise FileNotFoundError(f"No manifest.csv in {render_dir}")
    frames_dir = os.path.join(render_dir, "frames")
    out, first_row = {}, None
    with open(manifest, newline="", encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            first_row = first_row or r
            if r.get("scene") not in scenes:
                continue
            try:
                mA = int(round(float(r["current_mA"])))
            except (KeyError, TypeError, ValueError):
                continue
            path = os.path.join(frames_dir, r["file"])
            if mA not in out and os.path.exists(path):
                out[mA] = path
    if not out:
        raise ValueError(f"No frames from scenes {sorted(scenes)} found in {render_dir}")
    return out, first_row or {}


def _content_bbox(paths, threshold=12, margin=0.02, corner=0.10):
    """
    Crop box for the interactive page, centred on the camera axis.

    Finds the union of non-background pixels (background = top-left
    pixel) over the sample frames, ignoring the four corners (the axis
    triad sits in one and would otherwise drag the box sideways). The
    box is then made symmetric about the image's vertical centre line,
    so the camera target stays in the middle of the panel. Vertically
    it just trims empty space above/below the content.
    """
    box, size = None, None
    for p in paths:
        im = Image.open(p).convert("RGB")
        W, H = size = im.size
        bg = Image.new("RGB", im.size, im.getpixel((0, 0)))
        mask = (ImageChops.difference(im, bg).convert("L")
                .point(lambda v: 255 if v > threshold else 0))
        c = int(corner * min(W, H))
        draw = ImageDraw.Draw(mask)
        for x0, y0 in ((0, 0), (W - c, 0), (0, H - c), (W - c, H - c)):
            draw.rectangle([x0, y0, x0 + c, y0 + c], fill=0)
        b = mask.getbbox()
        if b:
            box = b if box is None else (min(box[0], b[0]), min(box[1], b[1]),
                                         max(box[2], b[2]), max(box[3], b[3]))
    if box is None:
        return None
    W, H = size
    mx, my = int(margin * W), int(margin * H)
    cx = W / 2
    half = max(cx - box[0], box[2] - cx) + mx
    x0, x1 = max(0, int(round(cx - half))), min(W, int(round(cx + half)))
    return (x0, max(0, box[1] - my), x1, min(H, box[3] + my))


def _data_uri(path, mime):
    with open(path, "rb") as fh:
        return f"data:{mime};base64," + base64.b64encode(fh.read()).decode("ascii")


def make_interactive_html(
    animation=None,
    views=None,
    titles=("Back", "Front"),
    *,
    render_dirs=None,
    out_path=None,
    scenes=INTERACTIVE_SCENES,
    max_current_mA=500,
    width=720,
    quality=80,
    crop=True,
    colorbar=True,
    page_title=None,
    time_budget_s=None,
    nosphere_dirs="auto",
    sphere_legend=True,
    palette=None,
):
    """
    Build the interactive current-slider page. Returns the .html path
    (or None if time_budget_s ran out - run again to continue).

    Frames: animation + views (as in make_side_by_side), or
            render_dirs = folders holding manifest.csv and frames/.
    titles:        one per view, shown above each panel.
    width:         panel width in px (720 -> ~20 KB/frame, ~25-30 MB page).
    quality:       WebP quality (0-100).
    crop:          crop both views to the area that has content.
    colorbar:      show the |dE/ds| colour scale (same as the GIF).
    time_budget_s: stop encoding after this many seconds; the cache
                   keeps what's done.
    nosphere_dirs: renders of the same views WITHOUT hotspot spheres
                   (one folder per view). "auto" = use
                   Animations/<name>-nospheres/<view> if complete. With them
                   the page gets a "Hotspot spheres" on/off switch (key S).
                   None = no switch.
    sphere_legend: show the hotspot-sphere colour legend.
    palette:       hotspot palette name (default: the animation's
                   "hotspot_palette", else "lime_purple").
    page_title:    default = the config name, e.g. "DO-C".
    """
    t0 = time.perf_counter()
    if render_dirs is None:
        if animation is None or views is None:
            raise ValueError("Pass animation + views, or render_dirs.")
        render_dirs = [animation_paths(animation, v)[2] for v in views]
    render_dirs = [os.path.normpath(str(d)) for d in render_dirs]
    titles = list(titles) if titles else [None] * len(render_dirs)
    titles += [None] * (len(render_dirs) - len(titles))
    labels = [os.path.basename(d) for d in render_dirs]

    anim_dir = os.path.dirname(render_dirs[0])
    anim_name = os.path.basename(anim_dir)
    config = (animation or {}).get("config") or os.path.basename(
        os.path.dirname(os.path.dirname(anim_dir)))
    if out_path is None:
        out_path = os.path.join(anim_dir, f"{config}_{anim_name}_{'_vs_'.join(labels)}_interactive.html")

    scenes = set(scenes)
    maps, diameter = [], (animation or {}).get("diameter_um")
    for d in render_dirs:
        fmap, row = _frames_by_current(d, scenes)
        maps.append(fmap)
        diameter = diameter or row.get("diameter_um")

    currents = list(range(0, int(max_current_mA) + 1))
    sources = []
    for lab, fmap in zip(labels, maps):
        have = sorted(fmap)
        missing = [m for m in currents if m not in fmap]
        if missing:
            print(f"  {lab}: no frame for {len(missing)} current(s) "
                  f"(e.g. {missing[:5]}) - using the nearest frame.")
        sources.append([fmap[m] if m in fmap else fmap[min(have, key=lambda h: abs(h - m))]
                        for m in currents])

    # Sphere-free renders for the on/off switch (same crop, own cache folder).
    ns_dirs = None
    if nosphere_dirs == "auto":
        cand = [os.path.join(anim_dir + "-nospheres", lab) for lab in labels]
        if all(os.path.exists(os.path.join(c, "manifest.csv")) for c in cand):
            ns_dirs = cand
    elif nosphere_dirs:
        ns_dirs = [os.path.normpath(str(d)) for d in nosphere_dirs]
        if len(ns_dirs) != len(render_dirs):
            raise ValueError("nosphere_dirs needs one folder per view.")
    ns_sources = []
    if ns_dirs:
        for d, main in zip(ns_dirs, render_dirs):
            fmap, _ = _frames_by_current(d, scenes)
            have = sorted(fmap)
            missing = [m for m in currents if m not in fmap]
            if missing:
                print(f"  {os.path.basename(d)} (no spheres): no frame for {len(missing)} current(s) "
                      f"(e.g. {missing[:5]}) - using the nearest frame.")
            ns_sources.append([fmap[m] if m in fmap else fmap[min(have, key=lambda h: abs(h - m))]
                               for m in currents])
            if os.path.getmtime(os.path.join(d, "manifest.csv")) < os.path.getmtime(os.path.join(main, "manifest.csv")):
                print(f"  WARNING: the sphere-free render {d} is older than {main} - "
                      "re-render it so both match.")
        print(f"Sphere switch: using sphere-free renders in {os.path.dirname(ns_dirs[0])}")
    else:
        print("Sphere switch: no sphere-free renders - page built without the on/off switch.")

    box = None
    if crop:
        picks = [0, len(currents) // 2, len(currents) - 1]
        box = _content_bbox([src[i] for src in sources for i in picks])

    tag = f"w{width}_q{quality}_" + ("x".join(map(str, box)) if box else "full")
    cache_root = os.path.join(anim_dir, "_interactive_cache", tag)

    todo = done = 0
    out_h = None
    paths = []
    jobs = list(zip(labels, sources)) + [(lab + "-nospheres", src) for lab, src in zip(labels, ns_sources)]
    for lab, src in jobs:
        vdir = os.path.join(cache_root, lab)
        os.makedirs(vdir, exist_ok=True)
        vpaths = []
        for mA, frame in zip(currents, src):
            dst = os.path.join(vdir, f"{mA:04d}.webp")
            vpaths.append(dst)
            if os.path.exists(dst) and os.path.getmtime(dst) >= os.path.getmtime(frame):
                continue
            if time_budget_s is not None and time.perf_counter() - t0 > time_budget_s:
                todo += 1
                continue
            im = Image.open(frame).convert("RGB")
            if box:
                im = im.crop(box)
            h = max(1, round(im.height * width / im.width))
            tmp = dst + ".part"
            im.resize((width, h), Image.LANCZOS).save(tmp, "WEBP", quality=quality, method=4)
            os.replace(tmp, dst)   # never leave a half-written frame in the cache
            done += 1
            if done % 100 == 0:
                print(f"  encoded {done} frames ({time.perf_counter() - t0:.0f} s)")
        paths.append(vpaths)
    if todo:
        print(f"Encoded {done} frames; {todo} still to do - run again to continue.")
        return None
    print(f"Frames ready ({done} newly encoded, cache: {cache_root})")
    paths, ns_paths = paths[:len(labels)], paths[len(labels):]

    with Image.open(paths[0][0]) as im:
        out_h = im.height

    bar_html = ""
    if colorbar:
        meta = colorbar_settings(animation or {}, render_dirs[0])
        lo, hi = (float(v) for v in meta["scalar_range"])
        units = meta["units"].format(ref=_format_ref(meta["decibel_reference"]))
        grad = ", ".join(f"rgb{c} {p * 100:.2f}%" for p, c in SIM4LIFE_BAR_STOPS)
        ticks = "".join(
            f'<span style="bottom:{(t - min(lo, hi)) / (abs(hi - lo) or 1) * 100:.2f}%">{t:g}</span>'
            for t in _nice_ticks(lo, hi))
        bar_html = (f'<div class="bartitle">{meta["title"]}<br><small>[{units}]</small></div>'
                    f'<div class="barbody"><div class="grad" style="background:linear-gradient(to top, {grad})"></div>'
                    f'<div class="ticks">{ticks}</div></div>')

    frames_js = json.dumps([[_data_uri(p, "image/webp") for p in vp] for vp in paths])
    ns_js = json.dumps([[_data_uri(p, "image/webp") for p in vp] for vp in ns_paths]) if ns_paths else "null"
    sphere_html = sphere_legend_html(palette or (animation or {}).get("hotspot_palette")) if sphere_legend else ""
    sub = f"Config: {config}" + (f" · Diameter: {int(float(diameter))} µm" if diameter else "")
    page = (_INTERACTIVE_TEMPLATE
            .replace("%%TITLE%%", page_title or config)
            .replace("%%SUBTITLE%%", sub)
            .replace("%%MAX%%", str(int(max_current_mA)))
            .replace("%%W%%", str(width))
            .replace("%%H%%", str(out_h))
            .replace("%%TITLES%%", json.dumps(titles))
            .replace("%%BAR%%", bar_html)
            .replace("%%SPHERE_BAR%%", sphere_html)
            .replace("%%NS_FRAMES%%", ns_js)
            .replace("%%FRAMES%%", frames_js))
    with open(out_path, "w", encoding="utf-8") as fh:
        fh.write(page)
    mb = os.path.getsize(out_path) / 1e6
    print(f"Interactive page ({len(currents)} currents x {len(paths)} views"
          + (" x 2 (spheres on/off)" if ns_paths else "") + f", {mb:.1f} MB, "
          f"{time.perf_counter() - t0:.0f} s): {out_path}")
    return out_path


_INTERACTIVE_TEMPLATE = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>%%TITLE%%</title>
<style>
  :root { --bg:#262626; --panel:#3a3a3a; --text:#eee; --muted:#aaa; --accent:#8fd14f; }
  * { box-sizing:border-box; }
  body { margin:0; background:var(--bg); color:var(--text);
         font:15px/1.4 system-ui, -apple-system, "Segoe UI", Arial, sans-serif; }
  header { padding:16px 20px 4px; }
  h1 { margin:0; font-size:20px; font-weight:600; }
  .sub { color:var(--muted); font-size:13px; }
  .controls { position:sticky; top:0; z-index:2; background:var(--bg);
              display:flex; align-items:center; gap:12px; padding:12px 20px; flex-wrap:wrap; }
  button, select { background:#444; color:var(--text); border:1px solid #666; border-radius:6px;
                   padding:6px 12px; font:inherit; cursor:pointer; }
  button:hover, select:hover { border-color:#999; }
  #play { min-width:86px; }
  #slider { flex:1 1 260px; accent-color:var(--accent); height:28px; }
  .num { display:flex; align-items:center; gap:6px; }
  #num { width:84px; background:#1b1b1b; color:var(--text); border:1px solid #666; border-radius:6px;
         padding:6px 8px; font:600 16px/1 inherit; text-align:right; }
  .hint { color:var(--muted); font-size:12px; padding:0 20px 8px; }
  .tog { display:flex; align-items:center; gap:6px; cursor:pointer; user-select:none; }
  .tog input { width:18px; height:18px; accent-color:var(--accent); cursor:pointer; }
  .stage { display:flex; gap:14px; padding:4px 20px 24px; align-items:flex-start; justify-content:center; }
  .bar { flex:0 0 auto; padding-top:28px; font-size:11px; display:flex; flex-direction:column; gap:20px; }
  .bartitle { font-weight:600; margin-bottom:8px; }
  .bartitle small { font-weight:400; color:var(--muted); }
  .barbody { position:relative; display:flex; height:min(28vh, 220px); }
  .grad { width:14px; border:1px solid #000; }
  .ticks { position:relative; width:36px; }
  .ticks span { position:absolute; left:4px; transform:translateY(50%); white-space:nowrap; }
  .ticks span::before { content:""; position:absolute; left:-4px; top:50%; width:4px; border-top:1px solid #ddd; }
  .panels { display:flex; gap:10px; flex:0 1 auto; min-width:0; }
  figure { margin:0; flex:1 1 0; min-width:0;
           width:min(%%W%%px, calc((100vh - 200px) * %%W%% / %%H%%)); }
  figcaption { font-weight:600; margin:0 0 6px; height:22px; }
  figure img { display:block; width:100%; height:auto; aspect-ratio:%%W%% / %%H%%;
               background:var(--panel); border-radius:4px; }
  @media (max-width:700px) { .controls, .stage, header, .hint { padding-left:12px; padding-right:12px; }
                              .stage, .panels { flex-direction:column; align-items:stretch; }
                              figure { width:100%; }
                              .bar { display:none; } }
</style>
</head>
<body>
<header>
  <h1>%%TITLE%%</h1>
  <div class="sub">%%SUBTITLE%%</div>
</header>
<div class="controls">
  <button id="play" type="button">&#9654; Play</button>
  <select id="speed" title="Playback speed">
    <option value="10">10 mA/s</option>
    <option value="25" selected>25 mA/s</option>
    <option value="50">50 mA/s</option>
    <option value="100">100 mA/s</option>
  </select>
  <input id="slider" type="range" min="0" max="%%MAX%%" step="1" value="0" aria-label="Current (mA)">
  <label class="num"><input id="num" type="number" min="0" max="%%MAX%%" step="1" value="0"> mA</label>
  <label class="tog" id="togwrap"><input id="spheres" type="checkbox" checked> Hotspot spheres</label>
</div>
<div class="hint">Drag the slider or type a current (0&ndash;%%MAX%% mA). Keys: &larr; / &rarr; step 1 mA,
  Shift + arrow step 10 mA, Space play/pause, Home / End jump to 0 / %%MAX%% mA.<span id="toghint"> S shows / hides the hotspot spheres.</span></div>
<div class="stage">
  <div class="bar" id="barwrap"><div id="ebar">%%BAR%%</div><div id="sbar">%%SPHERE_BAR%%</div></div>
  <div class="panels" id="panels"></div>
</div>
<script>
const FRAMES = %%FRAMES%%;
const FRAMES_NS = %%NS_FRAMES%%;
const TITLES = %%TITLES%%;
const MAX = %%MAX%%;

const slider = document.getElementById("slider");
const num = document.getElementById("num");
const play = document.getElementById("play");
const speed = document.getElementById("speed");
const panels = document.getElementById("panels");
if (!document.getElementById("barwrap").textContent.trim()) document.getElementById("barwrap").style.display = "none";
const spheres = document.getElementById("spheres");
const sbar = document.getElementById("sbar");
if (!FRAMES_NS) {
  document.getElementById("togwrap").style.display = "none";
  document.getElementById("toghint").style.display = "none";
}
spheres.addEventListener("change", () => {
  sbar.style.visibility = spheres.checked ? "visible" : "hidden";
  show(current);
});

const imgs = FRAMES.map((_, i) => {
  const fig = document.createElement("figure");
  const cap = document.createElement("figcaption");
  cap.textContent = TITLES[i] || "";
  const img = document.createElement("img");
  img.alt = (TITLES[i] || "View " + (i + 1)) + " at current";
  fig.append(cap, img);
  panels.append(fig);
  return img;
});

let current = 0;
function show(mA) {
  mA = Math.max(0, Math.min(MAX, Math.round(Number(mA))));
  if (!Number.isFinite(mA)) return;
  current = mA;
  const set = (FRAMES_NS && !spheres.checked) ? FRAMES_NS : FRAMES;
  imgs.forEach((img, i) => { img.src = set[i][mA]; img.alt = (TITLES[i] || "View") + " at " + mA + " mA"; });
  slider.value = mA;
  if (document.activeElement !== num) num.value = mA;
}

slider.addEventListener("input", () => show(slider.value));
num.addEventListener("input", () => { if (num.value !== "") show(num.value); });
num.addEventListener("change", () => { show(num.value === "" ? current : num.value); num.value = current; });
num.addEventListener("blur", () => { num.value = current; });

let timer = null, last = 0, acc = 0;
function tick(t) {
  if (timer === null) return;
  const dt = last ? (t - last) / 1000 : 0;
  last = t;
  acc += dt * Number(speed.value);
  const step = Math.floor(acc);
  if (step > 0) {
    acc -= step;
    if (current >= MAX) { stop(); return; }
    show(Math.min(MAX, current + step));
  }
  timer = requestAnimationFrame(tick);
}
function start() {
  if (current >= MAX) show(0);
  last = 0; acc = 0;
  timer = requestAnimationFrame(tick);
  play.innerHTML = "&#10074;&#10074; Pause";
}
function stop() {
  if (timer !== null) cancelAnimationFrame(timer);
  timer = null;
  play.innerHTML = "&#9654; Play";
}
play.addEventListener("click", () => (timer === null ? start() : stop()));

document.addEventListener("keydown", (e) => {
  if (e.target === num || e.target === speed) return;
  const big = e.shiftKey ? 10 : 1;
  if (e.key === "ArrowRight" || e.key === "ArrowUp") { stop(); show(current + big); e.preventDefault(); }
  else if (e.key === "ArrowLeft" || e.key === "ArrowDown") { stop(); show(current - big); e.preventDefault(); }
  else if (e.key === "Home") { stop(); show(0); e.preventDefault(); }
  else if (e.key === "End") { stop(); show(MAX); e.preventDefault(); }
  else if ((e.key === "s" || e.key === "S") && FRAMES_NS) {
    spheres.checked = !spheres.checked; spheres.dispatchEvent(new Event("change")); e.preventDefault(); }
  else if (e.key === " " && e.target.tagName !== "BUTTON") { timer === null ? start() : stop(); e.preventDefault(); }
});

show(0);
</script>
</body>
</html>
"""


# ============================================================
# POLARITY PAGE: one current-slider page, several polarities
# ============================================================

def _complete_render_dirs(animation, views):
    """
    Render folders of animation for views, or None if any has no manifest.
    animation may also be a list of render folders (one per view), e.g.
    when building offline without Sim4Life.
    """
    if animation is None:
        return None
    if isinstance(animation, (list, tuple)):
        dirs = [os.path.normpath(str(d)) for d in animation]
    else:
        dirs = [os.path.normpath(str(animation_paths(animation, v)[2])) for v in views]
    return dirs if all(os.path.exists(os.path.join(d, "manifest.csv")) for d in dirs) else None


def make_polarity_html(
    variants,
    views,
    titles=("Back", "Front"),
    *,
    out_path=None,
    scenes=INTERACTIVE_SCENES,
    max_current_mA=500,
    width=720,
    quality=80,
    crop=True,
    colorbar=True,
    page_title=None,
    time_budget_s=None,
    sphere_legend=True,
    palette=None,
    step_mA=1,
):
    """
    step_mA: frame every N mA (2 = half the frames; the slider still moves in
             1 mA steps and shows the nearest frame). With width ~480 and
             quality ~60 this makes a "compact" page small enough to send
             (< 30 MB).

    The interactive current-slider page (as make_interactive_html) with a
    "Polarity" selector that swaps projection AND hotspot spheres together.
    Returns the .html path (or None if time_budget_s ran out).

    variants: [(label, animation, sphere_free_animation_or_None), ...]
              e.g. [("Normal",   ANIM_N, ANIM_N_NS),
                    ("Reversed", ANIM_R, ANIM_R_NS)]
              Each animation must be fully rendered for every view.
              Offline (no Sim4Life): give lists of render folders instead
              of animations, one folder per view, e.g.
              ("Normal", [<...>/depol/POSTtocheckcamP, <...>/depol/ANTtocheckcamPANT],
                         [<...>/depol-nospheres/POSTtocheckcamP, ...]).
              The "Hotspot spheres" switch appears only if every variant
              has a complete sphere-free render.
    The first variant is shown when the page opens. Same crop box for
    all variants, so flipping doesn't shift the picture. Frames are
    cached per animation folder (_interactive_cache), like the normal page.
    Default output: <first variant's animation folder>/
                    <config>_<name>_polarity_interactive.html
    """
    t0 = time.perf_counter()
    if not variants:
        raise ValueError("variants is empty.")
    labels_pol = [str(v[0]) for v in variants]
    if len(set(labels_pol)) != len(labels_pol):
        raise ValueError(f"Duplicate polarity labels: {labels_pol}")
    titles = list(titles) if titles else [None] * len(views)
    titles += [None] * (len(views) - len(titles))

    step_mA = max(1, int(step_mA))
    currents = list(range(0, int(max_current_mA) + 1, step_mA))
    if currents[-1] != int(max_current_mA):
        currents.append(int(max_current_mA))
    # every whole mA on the slider -> index of the nearest frame
    idx_map = [min(range(len(currents)), key=lambda k: abs(currents[k] - m))
               for m in range(int(max_current_mA) + 1)]
    scenes = set(scenes)

    def sources_for(dirs, what):
        out = []
        for d in dirs:
            fmap, row = _frames_by_current(d, scenes)
            have = sorted(fmap)
            missing = [m for m in currents if m not in fmap]
            if missing:
                print(f"  {what} {os.path.basename(d)}: no frame for {len(missing)} current(s) "
                      f"(e.g. {missing[:5]}) - using the nearest frame.")
            out.append([fmap[m] if m in fmap else fmap[min(have, key=lambda h: abs(h - m))]
                        for m in currents])
        return out, row

    per = []            # one dict per variant
    diameter = None
    for label, anim, anim_ns in variants:
        dirs = _complete_render_dirs(anim, views)
        if dirs is None:
            raise RuntimeError(f"{label}: render not complete (no manifest.csv) for every view.")
        srcs, row = sources_for(dirs, label)
        adict = anim if isinstance(anim, dict) else {}
        diameter = diameter or adict.get("diameter_um") or row.get("diameter_um")
        ns_dirs = _complete_render_dirs(anim_ns, views)
        ns_srcs = sources_for(ns_dirs, label + " (no spheres)")[0] if ns_dirs else None
        if ns_dirs:
            for d, main in zip(ns_dirs, dirs):
                if os.path.getmtime(os.path.join(d, "manifest.csv")) < os.path.getmtime(os.path.join(main, "manifest.csv")):
                    print(f"  WARNING: {d} is older than {main} - re-render it so both match.")
        per.append({"label": label, "anim": anim, "dirs": dirs, "src": srcs,
                     "ns_dirs": ns_dirs, "ns_src": ns_srcs})

    with_ns = all(p["ns_src"] for p in per)
    print("Sphere switch: " + ("on (sphere-free renders found for every polarity)" if with_ns
                               else "off (a polarity has no complete sphere-free render)"))

    box = None
    if crop:
        picks = [0, len(currents) // 2, len(currents) - 1]
        box = _content_bbox([src[i] for p in per for src in p["src"] for i in picks])
    tag = f"w{width}_q{quality}_" + ("x".join(map(str, box)) if box else "full")

    todo = done = 0
    for p in per:
        anim_dir = os.path.dirname(p["dirs"][0])
        cache_root = os.path.join(anim_dir, "_interactive_cache", tag)
        labs = [os.path.basename(d) for d in p["dirs"]]
        jobs = [(lab, src, "paths") for lab, src in zip(labs, p["src"])]
        if with_ns:
            jobs += [(lab + "-nospheres", src, "ns_paths") for lab, src in zip(labs, p["ns_src"])]
        p["paths"], p["ns_paths"] = [], []
        for lab, src, key in jobs:
            vdir = os.path.join(cache_root, lab)
            os.makedirs(vdir, exist_ok=True)
            vpaths = []
            for mA, frame in zip(currents, src):
                dst = os.path.join(vdir, f"{mA:04d}.webp")
                vpaths.append(dst)
                if os.path.exists(dst) and os.path.getmtime(dst) >= os.path.getmtime(frame):
                    continue
                if time_budget_s is not None and time.perf_counter() - t0 > time_budget_s:
                    todo += 1
                    continue
                im = Image.open(frame).convert("RGB")
                if box:
                    im = im.crop(box)
                h = max(1, round(im.height * width / im.width))
                tmp = dst + ".part"
                im.resize((width, h), Image.LANCZOS).save(tmp, "WEBP", quality=quality, method=4)
                os.replace(tmp, dst)   # never leave a half-written frame in the cache
                done += 1
                if done % 100 == 0:
                    print(f"  encoded {done} frames ({time.perf_counter() - t0:.0f} s)")
            p[key].append(vpaths)
    if todo:
        print(f"Encoded {done} frames; {todo} still to do - run again to continue.")
        return None
    print(f"Frames ready ({done} newly encoded)")

    with Image.open(per[0]["paths"][0][0]) as im:
        out_h = im.height

    first = per[0]["anim"] if isinstance(per[0]["anim"], dict) else {}
    # config: from the animation, else from the folder <config>/Animations/<name>/<view>
    config = first.get("config") or os.path.basename(os.path.dirname(os.path.dirname(os.path.dirname(per[0]["dirs"][0]))))
    anim_dir0 = os.path.dirname(per[0]["dirs"][0])
    if out_path is None:
        out_path = os.path.join(anim_dir0, f"{config}_{os.path.basename(anim_dir0)}_polarity_interactive.html")

    bar_html = ""
    if colorbar:
        meta = colorbar_settings(first, per[0]["dirs"][0])
        lo, hi = (float(v) for v in meta["scalar_range"])
        units = meta["units"].format(ref=_format_ref(meta["decibel_reference"]))
        grad = ", ".join(f"rgb{c} {pp * 100:.2f}%" for pp, c in SIM4LIFE_BAR_STOPS)
        ticks = "".join(
            f'<span style="bottom:{(t - min(lo, hi)) / (abs(hi - lo) or 1) * 100:.2f}%">{t:g}</span>'
            for t in _nice_ticks(lo, hi))
        bar_html = (f'<div class="bartitle">{meta["title"]}<br><small>[{units}]</small></div>'
                    f'<div class="barbody"><div class="grad" style="background:linear-gradient(to top, {grad})"></div>'
                    f'<div class="ticks">{ticks}</div></div>')

    frames_js = json.dumps({p["label"]: [[_data_uri(x, "image/webp") for x in vp] for vp in p["paths"]]
                            for p in per})
    ns_js = (json.dumps({p["label"]: [[_data_uri(x, "image/webp") for x in vp] for vp in p["ns_paths"]]
                         for p in per}) if with_ns else "null")
    sphere_html = sphere_legend_html(palette or first.get("hotspot_palette")) if sphere_legend else ""
    sub = f"Config: {config}" + (f" · Diameter: {int(float(diameter))} µm" if diameter else "")
    options = "".join(f'<option value="{lab}">{lab}</option>' for lab in labels_pol)

    page = _INTERACTIVE_TEMPLATE
    edits = [
        ('  <label class="tog" id="togwrap">',
         '  <label class="tog">Polarity <select id="polarity">%%POL_OPTIONS%%</select></label>\n'
         '  <label class="tog" id="togwrap">'),
        ('<span id="toghint"> S shows / hides the hotspot spheres.</span>',
         ' P flips the polarity.<span id="toghint"> S shows / hides the hotspot spheres.</span>'),
        ('const FRAMES = %%FRAMES%%;\nconst FRAMES_NS = %%NS_FRAMES%%;',
         'const ALL = %%FRAMES%%;\nconst ALL_NS = %%NS_FRAMES%%;\n'
         'const IDX = %%IDX%%;\n'
         'const polarity = document.getElementById("polarity");\n'
         'let FRAMES = ALL[polarity.value];\n'
         'let FRAMES_NS = ALL_NS ? ALL_NS[polarity.value] : null;'),
        ('const imgs = FRAMES.map(',
         'polarity.addEventListener("change", () => {\n'
         '  FRAMES = ALL[polarity.value];\n'
         '  FRAMES_NS = ALL_NS ? ALL_NS[polarity.value] : null;\n'
         '  show(current);\n'
         '});\n\n'
         'const imgs = FRAMES.map('),
        ('if (e.target === num || e.target === speed) return;',
         'if (e.target === num || e.target === speed || e.target === polarity) return;\n'
         '  if (e.key === "p" || e.key === "P") {\n'
         '    polarity.selectedIndex = (polarity.selectedIndex + 1) % polarity.options.length;\n'
         '    polarity.dispatchEvent(new Event("change")); e.preventDefault(); return; }'),
        ('img.src = set[i][mA];', 'img.src = set[i][IDX[mA]];'),
    ]
    for old, new in edits:
        if page.count(old) != 1:
            raise RuntimeError(f"Page template changed - can't place the polarity selector ({old[:40]!r}).")
        page = page.replace(old, new)
    page = (page
            .replace("%%POL_OPTIONS%%", options)
            .replace("%%IDX%%", json.dumps(idx_map))
            .replace("%%TITLE%%", page_title or config)
            .replace("%%SUBTITLE%%", sub)
            .replace("%%MAX%%", str(int(max_current_mA)))
            .replace("%%W%%", str(width))
            .replace("%%H%%", str(out_h))
            .replace("%%TITLES%%", json.dumps(titles))
            .replace("%%BAR%%", bar_html)
            .replace("%%SPHERE_BAR%%", sphere_html)
            .replace("%%NS_FRAMES%%", ns_js)
            .replace("%%FRAMES%%", frames_js))
    with open(out_path, "w", encoding="utf-8") as fh:
        fh.write(page)
    mb = os.path.getsize(out_path) / 1e6
    print(f"Polarity page ({len(per)} polarities x {len(currents)} currents x {len(views)} views"
          + (" x 2 (spheres on/off)" if with_ns else "") + f", {mb:.1f} MB, "
          f"{time.perf_counter() - t0:.0f} s): {out_path}")
    return out_path


# ============================================================
# SHARED CONSTANTS  (import these into the notebook: RAMP_SPEED, LABEL_SCENES)
# ============================================================

RAMP_SCENES = ["ramp_0_100", "ramp_100_500"]
LABEL_SCENES = ["pause_at_0mA"] + RAMP_SCENES + ["hold_500mA"]

# Playback speed: 0-50 mA slowest (every whole mA shown, cross-faded),
# 50-100 mA a little faster, 100-500 mA sped up. Outside the ramp
# scenes everything plays in real time.
RAMP_SPEED = {
    "scenes": RAMP_SCENES,
    "segments": [
        (0, 50, 0.30),     # 50 frames -> ~7 s   (was 0.35: ~17% slower)
        (50, 100, 0.60),   # 50 frames -> ~3.5 s (was 0.70: ~17% slower)
        (100, 500, 10 / 3),  # 400 frames (16.7 s at 24 fps) -> 5 s, same as before
    ],
}