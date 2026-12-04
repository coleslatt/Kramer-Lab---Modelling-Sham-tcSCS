"""
drg_locator.py - find the dorsal root ganglion (DRG) along a nerve fibre
=========================================================================

Purpose
-------
The spike-initiation tables (<cfg>_spike_locations.csv) say *where along a
fibre* a spike starts (Spike_Distance_mm, measured from node[0] = the root
entry zone at the cord). To classify those sites anatomically (root entry
zone / root / DRG / periphery) we need to know where the DRG sits on each
fibre.

The Jeduk (IT'IS ViP) model has NO separate DRG mesh. Each spinal level has
separate meshes for the dorsal root, the ventral root and the spinal nerve
("Nerve_dorsal_root_T11_right", "Nerve_spinal_T11_right", ...), plus one
combined "Nerve_root_<L3..S4>_<side>" mesh per side below L2. If the DRG is
modelled at all, it must be a *swelling* of the nerve near the point where the
dorsal root joins the spinal nerve (anatomically, in the intervertebral
foramen). This module measures how thick the nerve is all along a fibre and
looks for that swelling.

Why this method (and not reading the mesh directly)
---------------------------------------------------
The anatomy meshes are licence-protected: `mesh.Points` raises "Cannot access
points of protected entities". What *does* work on them is the signed
point-to-surface distance (XCoreModeling.GetTriangleMeshPointDistance):
negative = the point is inside the mesh, positive = outside. That is enough
to measure thickness:

  * Take a slice of the nerve perpendicular to the fibre at arc length s.
  * In that plane, find the point that lies *deepest* inside the nerve
    (most negative signed distance). Its depth is the radius of the largest
    circle that fits inside the cross-section (the "inscribed radius"), and
    the point itself is the local centre of the nerve.
  * Do this every `step_mm` along the fibre -> a radius profile r(s).
  * The DRG is the peak of r(s) near the dorsal-root -> spinal-nerve junction.

The inscribed radius is the *smallest* half-width of the cross-section, so an
oval DRG is measured by its short axis. That is fine for finding where the
swelling is; it is not an exact DRG size.

Main entry points (run inside the Sim4Life kernel)
--------------------------------------------------
    prof = nerve_profile("Nerve_dorsal_root_T11_nerve_eleventh_thoracic_right_01")
    drg  = find_drg(prof)                       # dict: s_mm, centre, radius ...
    mark_drg_point(drg)                         # adds a point in group "DRG_Centers"
    save_profile(prof, drg)                     # CSV in Publication_Results_Final/DRG_Localization
    snapshot_drg(drg)                           # optional picture for a visual check

Written 2026-12-01 (Claude, for Cole). First tested on dorsal root T11 right.
"""

import csv
import os
import re

import numpy as np

import QTech
import XCoreModeling as xcm
import s4l_v1 as s4l


# ---------------------------------------------------------------------------
# Settings
# ---------------------------------------------------------------------------

RESULTS_ROOT = (r"C:\Users\kramerlab\Documents\ZMT\Sim4Life\9.2"
                r"\Simulation_Results\Publication_Results_Final")
OUTPUT_DIR = os.path.join(RESULTS_ROOT, "DRG_Localization")

DRG_GROUP_NAME = "DRG_Centers"      # model group that holds the marked DRG points

# Ordinal words used in the fibre spline names (".._nerve_eleventh_thoracic_..").
# Not needed for the level itself (the level is also in the name as "T11"),
# kept here for reference.
LEVELS_WITH_SEPARATE_DORSAL_ROOT = (
    [f"C{i}" for i in range(1, 9)] + [f"T{i}" for i in range(1, 13)] + ["L1", "L2"]
)


# ---------------------------------------------------------------------------
# Step 1 - which meshes belong to a fibre
# ---------------------------------------------------------------------------

def fibre_meshes(spline_name):
    """
    Work out the spinal level, side and type of a fibre from its spline name,
    and return the anatomy meshes it can run through, in order from the cord
    outwards.

    Examples of spline names:
      Nerve_dorsal_root_T11_nerve_eleventh_thoracic_right_01  -> dorsal, T11, right
      Nerve_ventral_root_T12_nerve_twelfth_thoracic_left_02   -> ventral, T12, left
      Dorsal_root_L1_nerve_iliohypogastric_left_01            -> dorsal, L1, left
      Nerve_root_L3_nerve_femoral_left_07                     -> combined root, L3, left

    Returns a dict:
      kind    "dorsal" | "ventral" | "root" (combined L3-S4 root, no separate dorsal root)
      level   e.g. "T11"
      side    "left" | "right"
      meshes  {"root": <root mesh name>, "spinal": <spinal nerve mesh name>}
    """
    name = spline_name.split(" [")[0]
    low = name.lower()
    side = "left" if "_left" in low else "right" if "_right" in low else None
    m = re.search(r"_(C\d|T\d{1,2}|L\d|S\d)_", name + "_")
    if side is None or m is None:
        raise ValueError(f"Cannot read level/side from fibre name: {spline_name}")
    level = m.group(1)

    if "dorsal_root" in low:
        kind, root_mesh = "dorsal", f"Nerve_dorsal_root_{level}_{side}"
    elif "ventral_root" in low:
        kind, root_mesh = "ventral", f"Nerve_ventral_root_{level}_{side}"
    else:
        kind, root_mesh = "root", f"Nerve_root_{level}_{side}"

    return {
        "kind": kind,
        "level": level,
        "side": side,
        "meshes": {"root": root_mesh, "spinal": f"Nerve_spinal_{level}_{side}"},
    }


def find_mesh(name):
    """
    The anatomy TriangleMesh with this name.

    Name lookup alone is not safe: some trajectory GROUPS share a mesh's name
    (e.g. "Nerve_spinal_L1_left" is both a mesh under Peripheral_nervous_system
    and a group under Jeduk_..._trajectories/Lumbar_plexus), and
    model.AllEntities()[name] then raises "key is not unique". So pick the
    entity that has this name AND is a triangle mesh.
    """
    found = [e for e in s4l.model.AllEntities() if e.Name == name and xcm.IsTriangleMesh(e)]
    if len(found) != 1:
        raise KeyError(f"{len(found)} triangle meshes named {name!r}")
    return found[0]


# ---------------------------------------------------------------------------
# Step 2 - the fibre path, resampled evenly
# ---------------------------------------------------------------------------

def fibre_path(spline_name):
    """
    The fibre spline as an (N, 3) array of points in mm (world coordinates).

    The fibre splines are polylines (XCoreModeling.IsPolyline is True), so
    their vertices ARE the path. node[0] of the NEURON fibre sits on vertex 0
    (checked 2026-12-01: < 0.0001 mm), i.e. arc length 0 = root entry zone.
    """
    ent = s4l.model.AllEntities()[spline_name.split(" [")[0]]
    return np.array([[v.Position[0], v.Position[1], v.Position[2]]
                     for v in xcm.GetVertices(ent)], dtype=float)


def resample_path(points, step_mm):
    """
    Resample a polyline every `step_mm` along its length.

    Returns (s, P, T):
      s  arc length of each sample from the first vertex (mm)
      P  sample positions (n, 3)
      T  unit tangent at each sample (n, 3), smoothed over +-2 samples so the
         slicing planes don't flip at polyline corners
    """
    seg = np.diff(points, axis=0)
    seg_len = np.linalg.norm(seg, axis=1)
    s_vertex = np.concatenate([[0.0], np.cumsum(seg_len)])
    s = np.arange(0.0, s_vertex[-1], step_mm)
    P = np.column_stack([np.interp(s, s_vertex, points[:, k]) for k in range(3)])

    T = np.gradient(P, axis=0)
    kernel = np.ones(5) / 5.0
    T = np.column_stack([np.convolve(T[:, k], kernel, mode="same") for k in range(3)])
    T /= np.linalg.norm(T, axis=1, keepdims=True)
    return s, P, T


# ---------------------------------------------------------------------------
# Step 3 - signed distance to the nerve meshes
# ---------------------------------------------------------------------------

def signed_distance(mesh, points):
    """
    Signed distance (mm) from each point to a triangle mesh surface:
    negative = inside the mesh, positive = outside. One batched call.
    """
    vecs = [QTech.Vec3(float(x), float(y), float(z)) for x, y, z in points]
    return np.array([r.Distance for r in xcm.GetTriangleMeshPointDistance(mesh, vecs)])


def union_signed_distance(meshes, points):
    """
    Signed distance to the UNION of several meshes (min over the meshes).
    The DRG can sit in either the root mesh or the start of the spinal nerve
    mesh, so the cross-section is measured on both together.
    """
    return np.min([signed_distance(m, points) for m in meshes], axis=0)


# ---------------------------------------------------------------------------
# Step 4 - nerve thickness profile along the fibre
# ---------------------------------------------------------------------------

def _plane_basis(t):
    """Two unit vectors (u, v) spanning the plane perpendicular to tangent t."""
    helper = np.array([1.0, 0.0, 0.0]) if abs(t[0]) < 0.9 else np.array([0.0, 1.0, 0.0])
    u = np.cross(t, helper)
    u /= np.linalg.norm(u)
    v = np.cross(t, u)
    return u, v


def _deepest_point_in_plane(meshes, p, t, search_mm, coarse_mm, fine_mm):
    """
    Find the point deepest inside the nerve within the plane through p,
    perpendicular to t: a coarse grid search over +-search_mm, then a fine
    grid around the best coarse point.

    Only candidates whose inscribed circle CONTAINS THE FIBRE POINT are
    accepted (depth >= distance from p). The cross-section of the nerve the
    fibre runs in always contains the fibre, so this rule ignores spurious
    "inside" points elsewhere in the plane: neighbouring structures, or places
    where a not-quite-closed mesh gives the wrong sign (seen at L1 left on
    2026-12-01: a false 19 mm "radius" before this rule was added).

    Returns (centre_xyz, depth_mm) with depth > 0 meaning inside. If no
    candidate qualifies, returns (p, depth of p itself, which may be <= 0).
    """
    u, v = _plane_basis(t)

    def grid(centre, half, step):
        a = np.arange(-half, half + 1e-9, step)
        A, B = np.meshgrid(a, a)
        return centre + A.reshape(-1, 1) * u + B.reshape(-1, 1) * v

    # |depth of p|: the fibre point is this close to a surface point.
    p_abs = abs(float(union_signed_distance(meshes, p[None, :])[0]))

    def best_valid(pts):
        depth = -union_signed_distance(meshes, pts)
        dist_p = np.linalg.norm(pts - p, axis=1)
        # Rule 1: the inscribed circle must contain the fibre point.
        # Rule 2 (sanity): a true distance can never exceed |depth of p| plus
        # the distance to p (triangle inequality). Larger values mean the
        # distance query is broken there (mesh hole / flipped triangles; seen
        # in Nerve_spinal_L1_left), so such points are rejected.
        ok = (depth >= dist_p) & (depth <= dist_p + p_abs + 1e-6)
        if not ok.any():
            return None, None
        i = int(np.argmax(np.where(ok, depth, -np.inf)))
        return pts[i], float(depth[i])

    centre, depth = best_valid(grid(p, search_mm, coarse_mm))
    if centre is None:
        centre = p
    fine_centre, fine_depth = best_valid(grid(centre, coarse_mm, fine_mm))
    if fine_centre is None:
        return p, float(-union_signed_distance(meshes, p[None, :])[0])
    return fine_centre, fine_depth


def nerve_profile(spline_name, step_mm=0.5, max_s_mm=80.0,
                  search_mm=8.0, coarse_mm=1.0, fine_mm=0.125):
    """
    Measure the nerve around a fibre every `step_mm`, from the root entry zone
    (s = 0) out to `max_s_mm` (the DRG is expected within the first few cm).

    For each sample it records:
      s_mm            arc length along the fibre (same origin as Spike_Distance_mm)
      xyz             the fibre point
      d_root, d_spinal  signed distance of the FIBRE point to the root and spinal
                      nerve meshes (negative = the fibre is inside that mesh)
      in_mesh         "root" / "spinal" / "outside" - which mesh the fibre is in
      radius_mm       inscribed radius of the nerve cross-section (root + spinal
                      nerve together) in the plane perpendicular to the fibre
      centre          the deepest point of that cross-section (local nerve centre)

    Returns a dict with the fibre info and a list of per-sample rows.
    """
    info = fibre_meshes(spline_name)
    meshes = {k: find_mesh(n) for k, n in info["meshes"].items()}

    s, P, T = resample_path(fibre_path(spline_name), step_mm)
    keep = s <= max_s_mm
    s, P, T = s[keep], P[keep], T[keep]

    d_root = signed_distance(meshes["root"], P)
    d_spinal = signed_distance(meshes["spinal"], P)

    rows = []
    for i in range(len(s)):
        centre, radius = _deepest_point_in_plane(
            list(meshes.values()), P[i], T[i], search_mm, coarse_mm, fine_mm)
        if d_root[i] < 0:
            where = "root"
        elif d_spinal[i] < 0:
            where = "spinal"
        else:
            where = "outside"
        rows.append({
            "s_mm": float(s[i]),
            "x": P[i, 0], "y": P[i, 1], "z": P[i, 2],
            "d_root_mm": float(d_root[i]),
            "d_spinal_mm": float(d_spinal[i]),
            "in_mesh": where,
            "radius_mm": radius,
            "cx": centre[0], "cy": centre[1], "cz": centre[2],
        })
    return {"spline": spline_name.split(" [")[0], **info, "step_mm": step_mm, "rows": rows}


# ---------------------------------------------------------------------------
# Step 5 - locate the DRG on the profile
# ---------------------------------------------------------------------------

def find_drg(profile, window_mm=15.0, smooth_mm=1.5):
    """
    Locate the DRG as the thickest part of the nerve near the junction where
    the fibre leaves the root mesh and enters the spinal nerve mesh.

    Steps:
      1. junction = first sample where the fibre is in the spinal nerve mesh
         and no longer in the root mesh.
      2. smooth the radius profile (running mean over +-smooth_mm) to remove
         grid noise.
      3. the DRG centre = the radius maximum within +-window_mm of the
         junction.
      4. extent = where the radius falls back to half-way between the peak
         and the root's own (median) radius, on either side of the peak.

    Returns a dict (s_mm, centre xyz, radius, junction, extent, root radius),
    or None for ventral fibres (no DRG on a ventral root).
    """
    if profile["kind"] == "ventral":
        return None
    rows = profile["rows"]
    s = np.array([r["s_mm"] for r in rows])
    rad = np.array([r["radius_mm"] for r in rows])
    where = [r["in_mesh"] for r in rows]

    j = next((i for i, w in enumerate(where) if w == "spinal"), None)
    if j is None:
        raise ValueError(f"{profile['spline']}: fibre never enters {profile['meshes']['spinal']}")
    s_junction = s[j]

    n = max(1, int(round(smooth_mm / profile["step_mm"])))
    rad_s = np.convolve(rad, np.ones(2 * n + 1) / (2 * n + 1), mode="same")

    near = np.abs(s - s_junction) <= window_mm
    near_idx = np.where(near)[0]
    k = near_idx[np.argmax(rad_s[near_idx])]

    root_radius = float(np.median(rad[(np.array(where) == "root") & (s < s_junction - 2)])) \
        if any(w == "root" for w in where) else float("nan")
    half = root_radius + 0.5 * (rad_s[k] - root_radius)
    lo = k
    while lo > 0 and rad_s[lo - 1] > half:
        lo -= 1
    hi = k
    while hi < len(s) - 1 and rad_s[hi + 1] > half:
        hi += 1

    r = rows[k]
    return {
        "spline": profile["spline"],
        "level": profile["level"],
        "side": profile["side"],
        "s_mm": float(s[k]),
        "centre": (r["cx"], r["cy"], r["cz"]),
        "radius_mm": float(rad_s[k]),
        "root_radius_mm": root_radius,
        "swelling_ratio": float(rad_s[k] / root_radius) if root_radius == root_radius else float("nan"),
        "junction_s_mm": float(s_junction),
        "extent_s_mm": (float(s[lo]), float(s[hi])),
    }


# ---------------------------------------------------------------------------
# Step 6 - mark the DRG centre in the model, and save the numbers
# ---------------------------------------------------------------------------

def _drg_group():
    """The model group DRG_GROUP_NAME, created if it doesn't exist yet."""
    for e in s4l.model.AllEntities():
        if e.Name == DRG_GROUP_NAME and xcm.IsEntityGroup(e):
            return e
    group = xcm.CreateGroup(DRG_GROUP_NAME)
    return group


def mark_drg_point(drg, name=None, replace=True):
    """
    Add a point at the DRG centre, named e.g. "DRG_T11_right", inside the
    model group "DRG_Centers". An existing point of the same name is deleted
    first (replace=True), so re-running doesn't pile up duplicates.
    CHANGES THE MODEL (one point); save the project to keep it.
    """
    name = name or f"DRG_{drg['level']}_{drg['side']}"
    group = _drg_group()
    if replace:
        for e in list(s4l.model.AllEntities()):
            if e.Name == name and type(e).__name__ == "Vertex":
                e.Delete()
    point = xcm.CreatePoint(QTech.Vec3(*[float(c) for c in drg["centre"]]))
    point.Name = name
    group.Add(point)
    return point


def save_profile(profile, drg=None, out_dir=OUTPUT_DIR):
    """Write the radius profile (and the DRG result in the header) to CSV."""
    os.makedirs(out_dir, exist_ok=True)
    path = os.path.join(out_dir, f"profile_{profile['spline']}.csv")
    with open(path, "w", newline="") as f:
        if drg:
            f.write(f"# DRG centre s = {drg['s_mm']:.2f} mm, radius {drg['radius_mm']:.2f} mm "
                    f"(root {drg['root_radius_mm']:.2f} mm, x{drg['swelling_ratio']:.2f}), "
                    f"junction s = {drg['junction_s_mm']:.2f} mm, "
                    f"extent {drg['extent_s_mm'][0]:.1f}-{drg['extent_s_mm'][1]:.1f} mm\n")
        w = csv.DictWriter(f, fieldnames=list(profile["rows"][0]))
        w.writeheader()
        for r in profile["rows"]:
            w.writerow({k: (f"{v:.4f}" if isinstance(v, float) else v) for k, v in r.items()})
    return path


def print_profile(profile, drg=None, every_mm=2.0):
    """Short text version of the profile for a quick look."""
    step = max(1, int(round(every_mm / profile["step_mm"])))
    print(f"{profile['spline']}  ({profile['kind']} {profile['level']} {profile['side']})")
    print("   s_mm  in_mesh  radius_mm")
    for r in profile["rows"][::step]:
        mark = ""
        if drg and abs(r["s_mm"] - drg["s_mm"]) < every_mm / 2:
            mark = "  <- DRG"
        print(f"  {r['s_mm']:6.1f}  {r['in_mesh']:7}  {r['radius_mm']:6.2f}{mark}")
    if drg:
        print(f"DRG: s = {drg['s_mm']:.1f} mm, radius {drg['radius_mm']:.2f} mm vs root "
              f"{drg['root_radius_mm']:.2f} mm (x{drg['swelling_ratio']:.2f}); junction at "
              f"{drg['junction_s_mm']:.1f} mm; extent {drg['extent_s_mm'][0]:.1f}-"
              f"{drg['extent_s_mm'][1]:.1f} mm")


# ---------------------------------------------------------------------------
# Step 6b - all fibres of one spinal level
# ---------------------------------------------------------------------------

FIBRE_LIST_CSV = os.path.join(RESULTS_ROOT, "fiber_max_nodes.csv")   # every simulated fibre
DRG_TABLE_CSV = os.path.join(OUTPUT_DIR, "drg_per_fibre.csv")         # one row per fibre


def fibre_splines(kind="dorsal", level=None):
    """
    Spline names of the simulated fibres (from fiber_max_nodes.csv), optionally
    filtered by kind ("dorsal" / "ventral" / "root") and spinal level ("T11").
    """
    with open(FIBRE_LIST_CSV, newline="") as f:
        names = sorted({r["Fiber_Name"].split(" [")[0] for r in csv.DictReader(f)})
    out = []
    for n in names:
        try:
            info = fibre_meshes(n)
        except ValueError:      # name without a readable level/side: skip
            continue
        if (kind is None or info["kind"] == kind) and (level is None or info["level"] == level):
            out.append(n)
    return out


def locate_level(level, kind="dorsal", mark=True, save=True, sides=None, window_mm=15.0,
                 **profile_kwargs):
    """
    Find the DRG on every fibre of one spinal level (both sides).

    For each fibre: nerve_profile -> find_drg -> save its profile CSV.
    Then, per side, the DRG point is placed at the MEDIAN of the fibres' DRG
    centres, and the spread between fibres is reported: fibres of one root
    pass through the same ganglion, so their centres should agree within a
    few mm. A large spread means the method picked different bulges.

    Per-fibre results are merged into DRG_TABLE_CSV (existing rows for these
    fibres are replaced, other fibres are kept).

    sides           e.g. ("left",) to redo one side only
    window_mm       how far either side of the junction to look for the bulge
                    (find_drg). Narrow it where the spinal nerve has no clear
                    peak: T11 left uses 5 mm (Cole, 2026-12-01: its DRG is near
                    where the roots split, i.e. right at the junction; with
                    15 mm the search drifted to a plateau 13 mm further out)
    profile_kwargs  passed to nerve_profile, e.g. search_mm=3.0 to look for
                    the nerve centre only close to the fibre (used where a
                    mesh gives broken distances further out, e.g. L1 left)
    Returns {side: {"point": centre, "spread_mm": ..., "fibres": [drg, ...]}}.
    """
    results = {}
    for spline in fibre_splines(kind, level):
        if sides and fibre_meshes(spline)["side"] not in sides:
            continue
        prof = nerve_profile(spline, **profile_kwargs)
        drg = find_drg(prof, window_mm=window_mm)
        if save:
            save_profile(prof, drg)
        results.setdefault(prof["side"], []).append(drg)

    summary = {}
    for side, drgs in results.items():
        centres = np.array([d["centre"] for d in drgs])
        median = np.median(centres, axis=0)
        spread = float(np.max(np.linalg.norm(centres - median, axis=1)))
        summary[side] = {"point": tuple(median), "spread_mm": spread, "fibres": drgs}
        print(f"{level} {side}: {len(drgs)} fibres, DRG centre spread {spread:.1f} mm")
        for d in drgs:
            print(f"   {d['spline']:55} s={d['s_mm']:6.1f}  junction={d['junction_s_mm']:6.1f}  "
                  f"r={d['radius_mm']:.2f} (root {d['root_radius_mm']:.2f}, x{d['swelling_ratio']:.2f})")
        if mark:
            mark_drg_point({"level": level, "side": side, "centre": tuple(median)})

    if save:
        _merge_drg_table([d for drgs in results.values() for d in drgs])
    return summary


def locate_junctions(kind="ventral", step_mm=0.5, max_s_mm=300.0):
    """
    For fibres without a DRG (ventral roots, T7-L2), find only where the fibre
    leaves its root mesh and enters the spinal nerve mesh (the root/periphery
    boundary used by spike_site_classifier). Distance-only, no thickness
    search, so it is fast. Rows go into DRG_TABLE_CSV with the DRG columns
    left empty.
    """
    rows = []
    for spline in fibre_splines(kind):
        info = fibre_meshes(spline)
        s, P, _ = resample_path(fibre_path(spline), step_mm)
        keep = s <= max_s_mm
        s, P = s[keep], P[keep]
        d_root = signed_distance(find_mesh(info["meshes"]["root"]), P)
        d_spinal = signed_distance(find_mesh(info["meshes"]["spinal"]), P)
        hit = np.where((d_spinal < 0) & (d_root >= 0))[0]
        j = float(s[hit[0]]) if len(hit) else None
        rows.append({"spline": spline, "level": info["level"], "side": info["side"], "junction_s_mm": j})
        print(f"   {spline:55} junction={'none' if j is None else f'{j:6.1f}'}")
    _merge_drg_table(rows)
    return rows


def _merge_drg_table(drgs):
    """Add/replace these fibres' rows in DRG_TABLE_CSV."""
    cols = ["spline", "level", "side", "s_mm", "extent_lo_mm", "extent_hi_mm", "junction_s_mm",
            "radius_mm", "root_radius_mm", "swelling_ratio", "cx", "cy", "cz"]
    rows = {}
    if os.path.exists(DRG_TABLE_CSV):
        with open(DRG_TABLE_CSV, newline="") as f:
            rows = {r["spline"]: r for r in csv.DictReader(f)}
    for d in drgs:
        if "s_mm" not in d:                   # junction-only row (locate_junctions)
            j = d.get("junction_s_mm")
            rows[d["spline"]] = {c: "" for c in cols} | {
                "spline": d["spline"], "level": d["level"], "side": d["side"],
                "junction_s_mm": "" if j is None else f"{j:.2f}"}
            continue
        rows[d["spline"]] = {
            "spline": d["spline"], "level": d["level"], "side": d["side"],
            "s_mm": f"{d['s_mm']:.2f}",
            "extent_lo_mm": f"{d['extent_s_mm'][0]:.2f}", "extent_hi_mm": f"{d['extent_s_mm'][1]:.2f}",
            "junction_s_mm": f"{d['junction_s_mm']:.2f}",
            "radius_mm": f"{d['radius_mm']:.3f}", "root_radius_mm": f"{d['root_radius_mm']:.3f}",
            "swelling_ratio": f"{d['swelling_ratio']:.2f}",
            "cx": f"{d['centre'][0]:.3f}", "cy": f"{d['centre'][1]:.3f}", "cz": f"{d['centre'][2]:.3f}",
        }
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    with open(DRG_TABLE_CSV, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        w.writerows(rows[k] for k in sorted(rows))


# ---------------------------------------------------------------------------
# Step 7 - visual check: picture of the root, spinal nerve, fibre and DRG point
# ---------------------------------------------------------------------------

def snapshot_drg(drg, extra_entities=(), out_dir=OUTPUT_DIR, size=1024,
                 view_direction=(1.0, 1e-5, 0.0), zoom_factor=1.0, box_mm=15.0):
    """
    Show only the root mesh, the spinal nerve mesh, the fibre and the DRG
    point, zoom in, take a screenshot, then put every entity's visibility
    back exactly as it was.

    view_direction: the camera looks ALONG this vector. +x points out of the
    body's front, so (1, 0, 0) looks from behind (as the "POST" view).
    box_mm: frame a cube of +-box_mm around the DRG centre. None = fit the
    whole root mesh instead.
    The GUI camera and every entity's visibility are restored afterwards.
    """
    from animation_capture import _snapshot_entities, _restore_entities, _save_screenshot, _pump_gui_for
    import XCoreUI
    import XRenderer

    E = s4l.model.AllEntities()
    saved_camera = XRenderer.SaveCamera("drg_locator_saved_view")
    info = fibre_meshes(drg["spline"])
    root_mesh = find_mesh(info["meshes"]["root"])
    # Meshes are passed as entities (their names can be shared with groups);
    # everything else is looked up by name below.
    show = [root_mesh, find_mesh(info["meshes"]["spinal"]), drg["spline"],
            f"DRG_{drg['level']}_{drg['side']}", DRG_GROUP_NAME, *extra_entities]

    saved = _snapshot_entities()
    # Analysis viewers (e.g. the dE/ds surface projections) draw in the same
    # 3-D view but are not model entities: hide the visible ones too.
    viewers_on = []
    for alg in s4l.document.AllAlgorithms:
        try:
            if getattr(alg, "Visible", False):
                viewers_on.append(alg)
                alg.Visible = False
        except Exception:
            pass
    try:
        # 1. Which entities to keep: the targets and every group above them.
        keep_ids, ancestor_ids = set(), set()
        for n in show:
            try:
                ent = n if not isinstance(n, str) else E[n]
            except Exception:
                print(f"snapshot_drg: could not find {n!r}, not shown")
                continue
            keep_ids.add(ent.Id)
            p = ent.ParentGroup()
            while p is not None:
                ancestor_ids.add(p.Id)
                p = p.ParentGroup()
        # 2. Show the ancestor groups first (this can switch ALL their
        #    children on), then the targets ...
        for e in E:
            if e.Id in ancestor_ids or e.Id in keep_ids:
                try:
                    e.Visible = True
                except Exception:
                    pass
        # 3. ... then hide everything that is neither a target nor an
        #    ancestor of one. Hiding a group hides its children, which is fine:
        #    none of them are needed.
        for e in E:
            if e.Id not in ancestor_ids and e.Id not in keep_ids:
                try:
                    e.Visible = False
                except Exception:
                    pass

        s4l.renderer.SetViewDirection(QTech.Vec3(*view_direction))
        if box_mm is None:
            s4l.renderer.ZoomToEntity(root_mesh, zoom_factor)
        else:
            c = np.asarray(drg["centre"], dtype=float)
            s4l.renderer.ZoomTo(QTech.Vec3(*(c - box_mm)), QTech.Vec3(*(c + box_mm)), zoom_factor)
        XCoreUI.GetUIApp().MainFrame.UpdateView()
        _pump_gui_for(1.5)

        os.makedirs(out_dir, exist_ok=True)
        file_name = f"snapshot_DRG_{drg['level']}_{drg['side']}.png"
        return _save_screenshot(out_dir, file_name, {"width": size, "height": size})
    finally:
        _restore_entities(saved)
        for alg in viewers_on:
            try:
                alg.Visible = True
            except Exception:
                pass
        XRenderer.RestoreCamera(saved_camera, False)
        XCoreUI.GetUIApp().MainFrame.UpdateView()
