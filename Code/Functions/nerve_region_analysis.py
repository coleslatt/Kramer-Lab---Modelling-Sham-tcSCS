"""
nerve_region_analysis.py
========================

Where along the nerves does each electrode configuration drive the fibres, and
which way do the evoked spikes travel?

Written 2026-12-01 (Claude, with Cole). Plan and decisions:
`Functions/nerve_region_analysis_PLAN.md`; evidence behind the REZ handling:
`Simulation_Issues_Log.md`, Issue 6 (options A, B, D).

-------------------------------------------------------------------------------
WHAT THIS MODULE DOES
-------------------------------------------------------------------------------
1. Region analysis of the activating function ("drive") along the 263 nerve
   paths used for the projections, grouped into the anatomical regions of the
   figure (table below), per configuration and polarity.
2. Propagation classification of every NEURON fibre (1248 per config):
   where the spike started, whether it reached the cord end (node[0]) and/or the
   distal end, and what that means (orthodromic / antidromic / both).
3. Root-entry-zone (REZ) handling (options A + B agreed with Cole):
   spikes that start at node[0] get their own category, and every path gets an
   end-drive ratio that says how much that start depends on the cut fibre end.

Almost everything runs OFFLINE, outside Sim4Life, from files:
  * the anisotropic EMLF result `<uuid>_Output.h5` (potential on the voxel grid,
    tissue labels) in the `.smash_Results` folder;
  * the NEURON result `<uuid>_Output.h5` (Titration + Action Potential sensors);
  * the titration / spike-location CSVs in Publication_Results_Final;
  * the path geometry CSV made once from the Sim4Life model (see below).
Only `export_path_geometry()` needs the Sim4Life kernel (read-only, run once).
Nothing here changes the Sim4Life project.

-------------------------------------------------------------------------------
PHYSICS: THE DRIVE (ACTIVATING FUNCTION)
-------------------------------------------------------------------------------
A myelinated fibre is depolarized at node n by the second difference of the
extracellular potential V between neighbouring nodes (discrete cable model):

    f_n = ( V[n-1] - 2 V[n] + V[n+1] ) / dx^2        [V/m^2]

dx = internode length (depends on fibre diameter; 1.48 mm for 15 um fibres,
measured from the spike CSVs). f > 0 depolarizes. This is the discrete form of
the |dE_parallel/ds| quantity shown in the animations (f = -dE_par/ds = d2V/ds2);
here it is taken directly from the potential at node spacing, without the 5 mm
smoothing used for the renders, because that is what NEURON's fibres "see".
Verified 2026-12-01: 1/max(f) per config reproduces NEURON's lowest soleus
threshold ratios across the 8 configs within ~10%.

Units / normalization: V is the EMLF potential (100 V source) multiplied by the
config's normalization factor (`Current Normalization Data.csv`), i.e. the field
for 100 mA. f scales linearly with current. Reversed polarity = factor x (-1),
so every f flips sign (the project implements Reversed exactly that way).
dB values are 20*log10(f / 1e4 V/m^2), the same reference as the renders.

-------------------------------------------------------------------------------
THE CUT FIBRE END AT THE ROOT ENTRY ZONE (node[0])
-------------------------------------------------------------------------------
Every NEURON fibre starts at node[0] = the root entry zone (REZ), where the root
meets the cord (Cole; confirmed: node[0] lies 2-4 mm from the cord centreline).
The model fibres stop there; real afferents continue into the cord. A cut
(sealed) end is driven by the field itself, not its gradient:

    f_0(cut)  = ( V[1] - V[0] ) / dx^2

Findings that shape this module (Issue 6, 2026-12-01):
  * Soleus and femoral fibres start their spike exactly at node[0] whenever
    the back-midline electrode is a cathode; otherwise ~45-55 mm into the root.
  * "f_0(cut) > best interior f" predicts NEURON's start site in 89-97% of
    cases; soleus f_0(cut) is ~5-6x the best interior drive.
  * If the fibre continued into the cord with a ~90 deg bend (inward), the
    drive at the REZ is practically the same as the cut end; if it continued
    straight on, the REZ drive disappears. So the cut-end result is equivalent to
    afferents BENDING into the cord - a real, PRM-relevant mechanism - but it
    depends on that bend.
Hence (option A) spikes starting at node[0] are reported as their own
category, "REZ-initiated, presumed to enter the cord", and (option B) every
path carries the end-drive ratio R = f_0(cut) / max interior f.
R > 1: the REZ end is the strongest drive (start there depends on the bend/cut);
R < 1: the interior is stronger anyway.

-------------------------------------------------------------------------------
ORTHODROMIC / ANTIDROMIC (agreed with Cole 2026-12-01)
-------------------------------------------------------------------------------
  Sensory fibre: toward node[0] (into the cord)          = orthodromic
                 toward the periphery                      = antidromic
  Motor fibre:   toward the periphery (to the muscle)      = orthodromic
                 toward node[0] (into the cord)            = antidromic
A spike that starts in the middle normally travels both ways ("bidirectional").
The informative cases are spikes that start at an end, and one-sided block.
The Action Potential Sensor most likely holds the threshold run only, so block
that appears above threshold is not visible here (check_spike_timing() tests
the threshold-run assumption).

-------------------------------------------------------------------------------
REGIONS (figure labels A-G; anterior/posterior merged; approved by Cole
2026-12-01). Boundaries along a path are set per node from position.
-------------------------------------------------------------------------------
  A  Central descending bundle      : every node inside the spinal canal
                                      (intraspinal roots; mostly the L3-S2
                                      root paths of femoral/sciatic/tibial)
  B  Branches flanking the bundle   : T7-T12 roots / thoracic spinal nerves,
                                      outside the canal
  C  Paired trunks below the split  : sciatic/tibial paths from the canal exit
                                      down to the knee (the "split" is where the
                                      central bundle separates into L/R trunks)
  E  Longitudinal branches          : femoral / obturator paths, canal exit to
                                      mid-thigh
  F  Oblique branches near the
     lateral pads                   : L1-L2 iliohypogastric, ilioinguinal,
                                      genitofemoral, superior cluneal, L1/L2
                                      spinal nerves, outside the canal
  D/G Thin distal continuations     : sciatic/tibial below the knee; femoral /
                                      obturator below mid-thigh
Boundaries (accepted by Cole for now, 2026-12-01, from the picture
Publication_Results_Final/_Region_Analysis/region_boundaries.png):
"inside the canal" = within the dura (per-slice dura radius around the canal
centreline); knee = mean height of the patellae (z = 0.50 m in Jeduk);
mid-thigh = halfway between the top of the femur and the knee (z = 0.68 m). All three are computed from the
voxel tissue labels and can be overridden (REGION_BOUNDS_OVERRIDE).

-------------------------------------------------------------------------------
TYPICAL USE (offline, Sim4Life's Python:
  "C:\\Program Files\\Sim4Life_9.6\\Python\\python.exe" -I)
-------------------------------------------------------------------------------
    import nerve_region_analysis as nra
    prof = nra.node_profiles("DV-I", diameter_um=15)        # drive at every node
    reg  = nra.region_metrics(prof)                          # region table
    cls  = nra.classify_propagation("DV-I")                  # per-fibre classes
    nra.run_region_analysis(["DV-I", "DM-R"])                # all of it -> CSVs
Outputs go to Publication_Results_Final/_Region_Analysis/.
Reversed NEURON outputs were archived to D: on 2026-12-01; reading them needs
Cole's OK each time (pass the path explicitly with neuron_h5=...).
"""

import glob
import json
import os
import re
import struct
import subprocess
import sys

import numpy as np
import pandas as pd

# =============================================================================
# LOCATIONS
# =============================================================================
PROJECT_DIR = r"C:\Users\kramerlab\Documents\ZMT\Sim4Life\9.2"
RESULTS_ROOT = os.path.join(PROJECT_DIR, "Simulation_Results", "Publication_Results_Final")
ANALYSIS_DIR = os.path.join(RESULTS_ROOT, "_Region_Analysis")
SMASH_RESULTS = (r"C:\Users\kramerlab\Documents\sim4life9.0_projects"
                 r"\Electrode_Montage_Variations_Thatcher_v10_reloaded_Jeduk.smash_Results")
SIM4LIFE_SOLVERS = r"C:\Program Files\Sim4Life_9.6\Solvers"   # Xhdf5.dll + h5zfp.dll
# Cole's archive of extracted results (D:). Read-only, and only with his OK.
ARCHIVE_RESULTS = (r"D:\Simulation Project Files"
                   r"\Electrode_Montage_Variations_Thatcher_v10_reloaded_Jeduk.smash_Results")
PATH_GEOMETRY_CSV = os.path.join(ANALYSIS_DIR, "path_geometry.csv")
NORMALIZATION_CSV = os.path.join(RESULTS_ROOT, "Current Normalization Data.csv")

# Normalization factors missing from the CSV (e.g. DH-C) can be given here
# (= Factor of "Voltage Multiplier - <cfg> - Anisotropic Conductivity" / sqrt(2), Issue 5).
FACTOR_OVERRIDES = {
    # read (read-only) from the project 2026-12-01; not in the CSV.
    # Issue 5 (2026-12-08): divided by sqrt(2) = peak-normalized (100 mA peak), like the CSV.
    "DH-C": 0.10271199961481924 / 2 ** 0.5,
}

# Result files in the D: archive that have no Input.log, identified 2026-12-01
# by comparing their Titration Sensor with the titration CSVs (1248/1248
# identical titration factors):
OUTPUTS_WITHOUT_LOG = {
    "NEURON - DV-U": "b1087826",                      # 2026-09-16, 37.2 GB
    "NEURON - DV-U - Isotropic Test": "26f3a611",     # 2026-09-16, 37.2 GB
}

# Region boundary overrides, metres (z = body axis, up). None = compute.
REGION_BOUNDS_OVERRIDE = {"knee_z": None, "midthigh_z": None}

# Fallback internode lengths (m) if the spike CSV cannot provide them.
INTERNODE_FALLBACK_M = {10: 0.00115, 15: 0.00148, 20: 0.00175}

DB_REFERENCE = 1e4          # V/m^2, same as the renders
REZ_CATEGORY = "REZ-initiated (presumed to enter the cord)"

os.environ.setdefault("HDF5_USE_FILE_LOCKING", "FALSE")   # read files Sim4Life may hold open


# =============================================================================
# SMALL HELPERS
# =============================================================================
def base_config(config):
    """'DM-C - Reversed' -> ('DM-C', True). Reversed configs reuse the base
    config's EM simulation with a negated multiplier (CLAUDE.md 5.2)."""
    if config.endswith(" - Reversed"):
        return config[: -len(" - Reversed")], True
    return config, False


def to_db(f, current_mA=100.0):
    """Drive (V/m^2 at 100 mA) -> dB re 1e4 V/m^2 at `current_mA`. f <= 0 -> -inf."""
    f = np.asarray(f, dtype=float) * (current_mA / 100.0)
    with np.errstate(divide="ignore", invalid="ignore"):
        return np.where(f > 0, 20 * np.log10(f / DB_REFERENCE), -np.inf)


def path_family(name):
    """Anatomical family of a path from its model name.
    Soleus = sciatic/tibial paths; Femoral = femoral root paths ("Nerve_root_L2..
    _nerve_femoral"); DorsalRoot / VentralRoot = the T7-L2 root paths (including
    their femoral/obturator/L1 branch continuations)."""
    if "sciatic" in name or "tibial" in name:
        return "Soleus"
    if name.startswith("Nerve_root_") and "femoral" in name:
        return "Femoral"
    if "orsal" in name:
        return "DorsalRoot"
    if "entral" in name:
        return "VentralRoot"
    return "other"


def _find_output_h5(sim_name, min_bytes=100_000_000, allow_archive=False):
    """Newest `<uuid>_Output.h5` whose Input.log names exactly `sim_name` (not a
    longer name such as '... - Reversed'). Searches the .smash_Results folder on
    C:; with allow_archive=True also Cole's archive on D: (READ-ONLY: only the
    logs are read and the path returned; nothing there is written or moved.
    Cole's rule: D: is used only with his OK - given 2026-12-01 for this analysis)."""
    # exact name: the log says "'<sim name>' started on ..." (a looser match once
    # picked "NEURON - DO-C Quasi Static" for "NEURON - DO-C")
    pat = re.compile(r"'" + re.escape(sim_name) + r"' started")
    hits = []
    folders = [SMASH_RESULTS] + ([ARCHIVE_RESULTS] if allow_archive else [])
    # archived outputs whose Input.log is missing (identified by content)
    if sim_name in OUTPUTS_WITHOUT_LOG:
        for d in folders:
            hits += [h for h in glob.glob(os.path.join(d, OUTPUTS_WITHOUT_LOG[sim_name] + "*_Output.h5"))
                     if os.path.getsize(h) >= min_bytes]
    for log in [l for d in folders for l in glob.glob(os.path.join(d, "*_Input.log"))]:
        with open(log, "r", errors="ignore") as fh:
            if not pat.search(fh.read()):
                continue
        out = log.replace("_Input.log", "_Output.h5")
        if os.path.exists(out) and os.path.getsize(out) >= min_bytes:
            hits.append(out)
    if not hits:
        raise FileNotFoundError(
            f"No result file for '{sim_name}' on C:. If it was archived to "
            f"D:\\Simulation Project Files\\..., ask Cole and pass the path explicitly.")
    return max(hits, key=os.path.getmtime)


def normalization_factor(config):
    """Factor that turns the 100 V EMLF solution into the 100 mA field.
    Reversed configs: the base factor with the sign flipped."""
    base, rev = base_config(config)
    if base in FACTOR_OVERRIDES:
        fac = FACTOR_OVERRIDES[base]
    else:
        tab = pd.read_csv(NORMALIZATION_CSV).set_index("Config")["Normalization Factor"]
        if base not in tab:
            raise KeyError(f"No normalization factor for {base}; add it to FACTOR_OVERRIDES.")
        fac = float(tab[base])
    return -fac if rev else fac


# =============================================================================
# READING THE EMLF RESULT (potential + voxel tissue labels)
# =============================================================================
# The potential in the EMLF result is ZFP-compressed. h5py cannot decode it and
# Sim4Life's h5zfp.dll is not a loadable HDF5 plugin (Sim4Life registers the
# filter in code). So a separate process loads Sim4Life's own Xhdf5.dll +
# h5zfp.dll with ctypes, registers the filter (H5Z_zfp_initialize), reads the
# dataset read-only and saves it as .npy. That process is this same file run
# with --zfp-read (see _zfp_read_main at the bottom).

_GRID_CACHE = {}


def em_output_file(config):
    """EMLF result file of the config's anisotropic simulation."""
    base, _ = base_config(config)
    return _find_output_h5(f"{base} - Anisotropic Conductivity")


def load_grid(config="DV-I"):
    """Grid axes (m), voxel tissue labels and the names of the labels.
    Anatomy is the same for every config, so this is cached once."""
    if "grid" in _GRID_CACHE:
        return _GRID_CACHE["grid"]
    import h5py
    with h5py.File(em_output_file(config), "r") as f:
        mesh = [g for g in f["Meshes"].values() if "axis_x" in g][0]
        axes = [mesh[a][()] for a in ("axis_x", "axis_y", "axis_z")]
        voxels = mesh["voxels"][()]                       # one label per cell
        # label value -> material uuid -> material name
        uuid_of = {int(v): bytes(mesh["id_map"][i]).hex() for i, v in enumerate(mesh["index_map"][()])}
        names = {}
        for g in f["AllMaterialMaps"].values():
            for k, v in g.items():
                names[k.replace("-", "")] = v.attrs["material_name"].decode().split("  (")[0]
    label_name = {v: names.get(u, "?") for v, u in uuid_of.items()}
    grid = {"axes": axes, "voxels": voxels, "label_name": label_name}
    _GRID_CACHE["grid"] = grid
    return grid


def labels_matching(grid, *prefixes):
    """Voxel label values whose material name starts with any of `prefixes`."""
    return [v for v, n in grid["label_name"].items() if n.startswith(prefixes)]


def material_at(grid, points):
    """Material name of the voxel containing each point (N x 3, metres)."""
    ax = grid["axes"]
    idx = [np.clip(np.searchsorted(ax[d], points[:, d]) - 1, 0, len(ax[d]) - 2) for d in range(3)]
    vals = grid["voxels"][idx[0], idx[1], idx[2]]
    return np.array([grid["label_name"].get(int(v), "?") for v in vals])


def load_potential(config):
    """Normalized potential (V at 100 mA) on the grid nodes, via the ctypes reader."""
    import h5py
    src = em_output_file(config)
    with h5py.File(src, "r") as f:
        gid = [k for k, g in f["FieldGroups"].items()
               if "AllFields" in g and "EM Potential(x,y,z,f0)" in g["AllFields"]][0]
        snap = f[f"/FieldGroups/{gid}/AllFields/EM Potential(x,y,z,f0)/_Object/Snapshots/0"]
        if "comp0__real_split__" not in snap:
            # e.g. DH-C (external iSolve rerun): stored uncompressed as comp0 with
            # a last axis (real, imag) - h5py reads it directly
            return snap["comp0"][..., 0] * normalization_factor(config)
        dset = f"/FieldGroups/{gid}/AllFields/EM Potential(x,y,z,f0)/_Object/Snapshots/0/comp0__real_split__"
        shape = f[dset].shape
    os.makedirs(ANALYSIS_DIR, exist_ok=True)
    tmp = os.path.join(ANALYSIS_DIR, f"_tmp_potential_{os.getpid()}.npy")
    try:
        subprocess.run([sys.executable, "-I", os.path.abspath(__file__), "--zfp-read",
                        src, dset, tmp, *map(str, shape)], check=True, timeout=1800)
        V = np.load(tmp)
    finally:
        if os.path.exists(tmp):
            os.remove(tmp)                       # ~2.6 GB, never keep it
    return V * normalization_factor(config)


# =============================================================================
# ANATOMY: canal and cord centrelines, region boundaries
# =============================================================================
def centreline(grid, prefixes, min_voxels=5):
    """Per z-slice centroid (x, y, z) of the voxels of the given materials, plus
    the 95th-percentile horizontal radius of those voxels around the centroid."""
    ax = grid["axes"]
    cx, cy, cz = [(a[:-1] + a[1:]) / 2 for a in ax]
    mask = np.isin(grid["voxels"], labels_matching(grid, *prefixes))
    out = []
    for k in np.where(mask.sum(axis=(0, 1)) >= min_voxels)[0]:
        i, j = np.nonzero(mask[:, :, k])
        x0, y0 = cx[i].mean(), cy[j].mean()
        r95 = np.percentile(np.hypot(cx[i] - x0, cy[j] - y0), 95)
        out.append((x0, y0, cz[k], r95))
    return np.array(out)


def anatomy(grid=None):
    """Cord centreline (for node[0]), canal centreline + radius (dura) and the
    provisional region boundaries (knee, mid-thigh)."""
    if "anat" in _GRID_CACHE:
        return _GRID_CACHE["anat"]
    grid = grid or load_grid()
    cord = centreline(grid, ("Spinal_cord_white_matter", "Spinal_cord_grey_matter"))
    canal = centreline(grid, ("Dura_mater", "Cerebrospinal_fluid"))
    cz = (grid["axes"][2][:-1] + grid["axes"][2][1:]) / 2

    def z_of(prefixes, how):
        m = np.isin(grid["voxels"], labels_matching(grid, *prefixes)).any(axis=(0, 1))
        zz = cz[m]
        return {"mean": zz.mean(), "max": zz.max(), "min": zz.min()}[how] if zz.size else None

    knee = REGION_BOUNDS_OVERRIDE["knee_z"] or z_of(("Patella",), "mean")
    femur_top = z_of(("Femur",), "max")
    midthigh = REGION_BOUNDS_OVERRIDE["midthigh_z"] or (
        (femur_top + knee) / 2 if (femur_top and knee) else None)
    anat = {"cord": cord, "canal": canal, "knee_z": knee, "midthigh_z": midthigh,
            "femur_top_z": femur_top}
    _GRID_CACHE["anat"] = anat
    return anat


def _nearest_row(line, z):
    return line[np.argmin(np.abs(line[:, 2] - z))]


def distance_to_cord(anat, p):
    """Horizontal distance (m) from point p to the cord centreline at its height."""
    c = _nearest_row(anat["cord"], p[2])
    return float(np.hypot(p[0] - c[0], p[1] - c[1]))


def in_canal(anat, pts, margin=0.0005):
    """True where a point lies inside the dura (spinal canal)."""
    can = anat["canal"]
    out = np.zeros(len(pts), bool)
    zmin, zmax = can[:, 2].min(), can[:, 2].max()
    for i, p in enumerate(pts):
        if zmin <= p[2] <= zmax:
            c = _nearest_row(can, p[2])
            out[i] = np.hypot(p[0] - c[0], p[1] - c[1]) <= c[3] + margin
    return out


# =============================================================================
# PATH GEOMETRY (from the Sim4Life model, exported once)
# =============================================================================
def export_path_geometry(out_csv=PATH_GEOMETRY_CSV, edge_m=0.001):
    """RUN IN THE SIM4LIFE KERNEL (read-only). Samples the 263 projection paths
    (collect_projection_trajectories) every `edge_m` and writes x, y, z per
    sample. The Sim4Life filters are created in memory only, never added to
    the project."""
    import s4l_v1.analysis as analysis
    from s4l_v1 import units
    import surface_projection as sp
    from run_visualization import collect_projection_trajectories
    rows = []
    for tr in collect_projection_trajectories(verbose=False):
        lf = analysis.core.ModelToGridFilter()
        lf.Entity = tr
        lf.MaximumEdgeLength = (edge_m, units.Meters)
        lf.UpdateAttributes()
        P = np.asarray(sp.get_positions_from_field(lf.Outputs["Line"]))
        rows += [(tr.Name, i, *p) for i, p in enumerate(P)]
    df = pd.DataFrame(rows, columns=["path", "i", "x", "y", "z"])
    os.makedirs(os.path.dirname(out_csv), exist_ok=True)
    df.to_csv(out_csv, index=False)
    return df


def import_path_geometry_from_json(json_path, out_csv=PATH_GEOMETRY_CSV):
    """Same as export_path_geometry, from a profile JSON written by the
    read-only kernel sampling of 2026-12-01 ({path: {"P": [[x,y,z],...]}})."""
    prof = json.load(open(json_path))
    rows = [(n, i, *p) for n, v in prof.items() for i, p in enumerate(v["P"])]
    df = pd.DataFrame(rows, columns=["path", "i", "x", "y", "z"])
    os.makedirs(os.path.dirname(out_csv), exist_ok=True)
    df.to_csv(out_csv, index=False)
    return df


def load_paths(anat):
    """{path name: N x 3 array}, oriented so that index 0 is node[0], i.e. the
    end nearest the cord (validated: matches the NEURON fibre lengths and
    start sites)."""
    g = pd.read_csv(PATH_GEOMETRY_CSV).sort_values(["path", "i"])
    paths = {}
    for name, d in g.groupby("path", sort=False):
        P = d[["x", "y", "z"]].to_numpy()
        if distance_to_cord(anat, P[-1]) < distance_to_cord(anat, P[0]):
            P = P[::-1]
        paths[name] = P
    return paths


def resample(P, dx):
    """Points every dx (m) along polyline P, starting at P[0] (= node[0])."""
    s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]
    sn = np.arange(0.0, s[-1] + 1e-12, dx)
    return np.c_[[np.interp(sn, s, P[:, k]) for k in range(3)]].T, sn


# =============================================================================
# NEURON-SIDE TABLES (CSV)
# =============================================================================
def titration_table(config):
    """Titration CSV joined with the spike-location CSV (one row per fibre)."""
    folder = os.path.join(RESULTS_ROOT, config)
    t = pd.read_csv(sorted(glob.glob(os.path.join(folder, f"Titration - {config} 2*.csv")))[-1])
    s = pd.read_csv(os.path.join(folder, f"{config}_spike_locations.csv"))
    m = t.merge(s, left_on="NeuronName", right_on="Fiber Name", how="left")
    m["path"] = m["NeuronName"].str.split(" \\[").str[0]
    m["diameter_um"] = m["Fibre_Diameter"].str.extract(r"([\d.]+)")[0].astype(float).round().astype(int)
    m["sensory"] = m["NeuronType"].str.startswith("Sensory")
    m["family"] = m["path"].map(path_family)
    return m


def internode_length_m(config, diameter_um):
    """Median distance per node index among fibres that fired away from node[0]
    (Spike_Distance_mm / Spike Node), for that diameter."""
    try:
        t = titration_table(config)
        k = t[(t["Spike Node"] > 0) & (t["diameter_um"] == int(diameter_um))]
        if len(k) >= 5:
            return float(np.median(k["Spike_Distance_mm"] / k["Spike Node"])) / 1000
    except Exception:
        pass
    return INTERNODE_FALLBACK_M[int(diameter_um)]


# =============================================================================
# 1. DRIVE AT EVERY NODE, WITH REGIONS
# =============================================================================
def node_profiles(config, diameter_um=15, V=None, spacing_m=None, smoothing_m=None,
                  polyorder=3, variant=None):
    """Drive f at every node of every path for one config (both polarities).

    Returns one row per path x node x polarity with: position, distance from
    node[0], region, f (V/m^2 at 100 mA), f_dB; plus per path (repeated) the
    cut-end drive f0_cut, the drive if the fibre bent one internode inward into
    the cord f0_bend, the best interior drive and the end-drive ratio R.
    Pass V (from load_potential) to avoid reading it twice.

    Sampling variants (added 2026-12-03 so the region heatmap can be compared
    with the animations):
      spacing_m=None   sample at the fibre's node spacing (default; what NEURON's
                       nodes see) - or give a distance, e.g. 0.001 (1 mm, the
                       spacing the render projections use).
      smoothing_m=None no smoothing: f = second difference of V (cable form).
      smoothing_m=0.005 the renders' method (surface_projection.calculate_trajectory_deds):
                       E_par = -dV/ds at the samples, Savitzky-Golay smoothing of
                       E_par (window = round(smoothing/spacing) samples, odd,
                       cubic), then f = -dE_par/ds. Validated against the
                       Sim4Life-sampled profiles of 2026-12-01.
    `variant` is a free label stored in the output (default built from the above)."""
    base, _ = base_config(config)
    grid = load_grid()
    anat = anatomy(grid)
    paths = load_paths(anat)
    dx = spacing_m or internode_length_m(base, diameter_um)
    if variant is None:
        variant = (f"{dx * 1000:.2f} mm" + (f", SG {smoothing_m * 1000:g} mm" if smoothing_m else ", unsmoothed"))
    if smoothing_m:
        from scipy.signal import savgol_filter
        win = int(round(smoothing_m / dx))
        win += (win % 2 == 0)
        win = max(win, polyorder + 2 + ((polyorder + 2) % 2 == 0))
    if V is None:
        V = load_potential(base)                     # Normal polarity of the base config
    from scipy.interpolate import RegularGridInterpolator
    Vi = RegularGridInterpolator(grid["axes"], V, bounds_error=False, fill_value=np.nan)

    rows = []
    for name, P in paths.items():
        Q, s = resample(P, dx)
        if len(Q) < 4:
            continue
        Vq = Vi(Q)
        f = np.full(len(Q), np.nan)
        f[1:-1] = (Vq[:-2] - 2 * Vq[1:-1] + Vq[2:]) / dx**2       # interior nodes
        f[0] = (Vq[1] - Vq[0]) / dx**2                             # cut end at node[0]
        f[-1] = (Vq[-2] - Vq[-1]) / dx**2                          # cut distal end
        if smoothing_m:
            # render-style: smooth E_par, then differentiate (as the projections do);
            # the cut-end values f0_cut / f0_bend below stay in cable form
            # E_par at each sample from a short local difference (+/-0.25 mm along
            # the path), standing in for the solver's E that the renders read; a
            # difference across neighbouring samples (2 mm) smoothed peaks by ~17%
            tng = np.gradient(Q, s, axis=0)
            tng /= np.linalg.norm(tng, axis=1)[:, None]
            h = 0.00025
            e_par = -(Vi(Q + h * tng) - Vi(Q - h * tng)) / (2 * h)
            w_eff = min(win, len(Q) - (len(Q) % 2 == 0))
            if w_eff > polyorder:
                e_par = savgol_filter(e_par, w_eff, polyorder)
            f_end0 = f[0]
            f = -np.gradient(e_par, s, edge_order=2)
            f_cut0 = f_end0
        else:
            f_cut0 = f[0]
        # one internode inward, toward the cord centre (option D "bend")
        c = _nearest_row(anat["cord"], Q[0, 2])
        w = np.array([c[0] - Q[0, 0], c[1] - Q[0, 1], 0.0])
        w = w / np.linalg.norm(w) if np.linalg.norm(w) > 0 else w
        f0_bend = (Vi(Q[0] + dx * w)[0] - 2 * Vq[0] + Vq[1]) / dx**2
        region = label_regions(name, Q, anat)
        for pol, sg in (("Normal", 1.0), ("Reversed", -1.0)):
            fp = sg * f
            best_int = np.nanmax(fp[1:-1])
            R = sg * f_cut0 / best_int if best_int > 0 else np.inf
            rows.append(pd.DataFrame({
                "config": base if pol == "Normal" else f"{base} - Reversed",
                "polarity": pol, "path": name, "family": path_family(name),
                "node": np.arange(len(Q)), "s_mm": s * 1000,
                "x": Q[:, 0], "y": Q[:, 1], "z": Q[:, 2], "region": region,
                "f": fp, "f_dB": to_db(fp),
                "f0_cut": sg * f_cut0, "f0_bend": sg * f0_bend, "f_interior_max": best_int,
                "R_end": R, "dx_mm": dx * 1000, "diameter_um": int(diameter_um),
                "variant": variant}))
    return pd.concat(rows, ignore_index=True)


def label_regions(name, Q, anat):
    """Region label (A-G) for every node of one path; see the module header."""
    fam = path_family(name)
    inside = in_canal(anat, Q)
    lab = np.empty(len(Q), dtype=object)
    lab[inside] = "A Central descending bundle"
    out = ~inside
    z = Q[:, 2]
    knee, mid = anat["knee_z"], anat["midthigh_z"]
    if "thoracic" in name or re.search(r"_T(7|8|9|10|11|12)_", name):
        lab[out] = "B Branches flanking the bundle"
    elif any(k in name for k in ("iliohypogastric", "ilioinguinal", "genitofemoral",
                                 "superior_cluneal", "nerve_spinal")):
        lab[out] = "F Oblique branches near the lateral pads"
    elif fam == "Soleus":
        lab[out & (z >= knee)] = "C Paired trunks below the split"
        lab[out & (z < knee)] = "D/G Thin distal continuations"
    elif "femoral" in name or "obturator" in name:
        lab[out & (z >= mid)] = "E Longitudinal branches"
        lab[out & (z < mid)] = "D/G Thin distal continuations"
    else:
        lab[out] = "other"
    return lab


def region_metrics(prof, current_mA=100.0, active_dB=-20.0):
    """Per config x polarity x region (nodes pooled over paths):
      peak_dB         : strongest drive in the region
      median_peak_dB  : median over paths of each path's strongest drive there
      mean_drive      : mean of max(f, 0) over the region's nodes (V/m^2) =
                        integral of depolarizing drive per unit length
      frac_active     : fraction of nodes above `active_dB`
      n_paths, length_mm
    The cut-end node[0] values are excluded (they are reported separately via
    R_end / the REZ category) so regions compare like with like."""
    p = prof[prof["node"] > 0].copy()
    p["fpos"] = p["f"].clip(lower=0) * (current_mA / 100.0)
    p["dB"] = to_db(p["f"], current_mA)
    rows = []
    if "variant" not in p:
        p["variant"] = ""
    for (var, cfg, pol, dia, reg), d in p.groupby(["variant", "config", "polarity", "diameter_um", "region"]):
        per_path = d.groupby("path")["dB"].max()
        per_path_f = d.groupby("path")["fpos"].max()
        rows.append({"variant": var, "config": cfg, "polarity": pol, "diameter_um": dia, "region": reg,
                     "n_paths": d["path"].nunique(),
                     "dx_mm": d["dx_mm"].iloc[0],
                     "length_mm": len(d) * d["dx_mm"].iloc[0],
                     "peak_dB": d["dB"].max(), "median_peak_dB": per_path.median(),
                     "peak_Vm2": d["fpos"].max(), "median_peak_Vm2": per_path_f.median(),
                     "mean_drive": d["fpos"].mean(),
                     "frac_active": (d["dB"] > active_dB).mean()})
    return pd.DataFrame(rows)


# =============================================================================
# 2. READING THE NEURON RESULT (UBJSON inside HDF5)
# =============================================================================
# The NEURON _Output.h5 stores each sensor as UBJSON bytes ("ubjson_data").
# UBJSON is a binary JSON: one marker byte per value, big-endian numbers,
# optional typed/counted containers ('$' type, '#' count). Minimal decoder:

def _ubj(buf, i=0, marker=None):
    """Decode one UBJSON value starting at buf[i]; returns (value, next_i)."""
    if marker is None:
        marker = buf[i:i + 1]; i += 1
    while marker == b"N":                                   # no-op
        marker = buf[i:i + 1]; i += 1
    fixed = {b"i": (">b", 1), b"U": (">B", 1), b"I": (">h", 2), b"l": (">i", 4),
             b"L": (">q", 8), b"d": (">f", 4), b"D": (">d", 8)}
    if marker in fixed:
        fmt, n = fixed[marker]
        return struct.unpack(fmt, buf[i:i + n])[0], i + n
    if marker == b"Z":
        return None, i
    if marker == b"T":
        return True, i
    if marker == b"F":
        return False, i
    if marker == b"C":
        return chr(buf[i]), i + 1
    if marker in (b"S", b"H"):
        n, i = _ubj(buf, i)
        return buf[i:i + n].decode("utf-8", "replace"), i + n
    if marker in (b"[", b"{"):
        is_obj = marker == b"{"
        typ, count = None, None
        if buf[i:i + 1] == b"$":
            typ = buf[i + 1:i + 2]; i += 2
        if buf[i:i + 1] == b"#":
            count, i = _ubj(buf, i + 1)
        out = {} if is_obj else []
        k = 0
        while True:
            if count is None and buf[i:i + 1] == (b"}" if is_obj else b"]"):
                return out, i + 1
            if count is not None and k >= count:
                return out, i
            if is_obj:
                key, i = _ubj(buf, i, marker=b"S")           # keys have no marker
            if typ is not None:
                val, i = _ubj(buf, i, marker=typ)
            else:
                val, i = _ubj(buf, i)
            if is_obj:
                out[key] = val
            else:
                out.append(val)
            k += 1
    raise ValueError(f"Unknown UBJSON marker {marker!r} at {i - 1}")


def neuron_output_file(config):
    """NEURON result file of 'NEURON - <config>' on C: (Reversed ones may be on D:)."""
    return _find_output_h5(f"NEURON - {config}", min_bytes=1_000_000_000)


def neuron_end_time(config=None, neuron_h5=None):
    """Simulated duration (s) of a NEURON run = last point of the stored
    stimulus time axis (6.01 ms for these runs: 1 ms pulse at 1.01-2.00 ms)."""
    import h5py
    with h5py.File(neuron_h5 or neuron_output_file(config), "r") as f:
        for g in f["FieldGroups"].values():
            if g["_Object"].attrs.get("name") == b"Stimulus":
                return float(g["AllFields/Amplitude/axis"][()][-1])
    raise KeyError("Stimulus")


def read_neuron_sensors(config=None, neuron_h5=None):
    """Titration Sensor and Action Potential Sensor of one NEURON result.
    Returns (titration DataFrame, {fibre name: {section: [spike times, s]}}).

    Coverage (checked 2026-12-01): the Titration Sensor covers the whole fibre
    (start nodes up to ~435). The Action Potential Sensor lists only the
    sections that spiked before the run ended (6.01 ms). At ~85-90 m/s a spike
    gets ~26 cm from its start site in that window, so the far end of long
    fibres is never reached in the recording - a time-window limit, not a
    shorter fibre."""
    import h5py
    path = neuron_h5 or neuron_output_file(config)

    def sensor(f, name):
        for g in f["FieldGroups"].values():
            if g["_Object"].attrs.get("name") == name.encode():
                fld = list(g["AllFields"].values())[0]
                inner = [v for k, v in fld.items() if not k.startswith("_")][0]
                return _ubj(bytes(inner["ubjson_data"][()]))[0]
        raise KeyError(name)

    with h5py.File(path, "r") as f:
        tit = sensor(f, "Titration Sensor")["neuron_titrations"]
        ap = sensor(f, "Action Potential Sensor")["neuron_action_potentials"]
    t = pd.DataFrame([{
        "NeuronName": r["neuron_name"],
        "first_node": int(re.search(r"\d+", r["location_of_first_spike"]).group()),
        "first_x": r["position_of_first_spike"][0], "first_y": r["position_of_first_spike"][1],
        "first_z": r["position_of_first_spike"][2],
        "time_of_first_spike": r["time_of_first_spike"],
        "titration_factor": r["titration_factor"]} for r in tit])
    spikes = {r["neuron_name"]: r["spiking_times_per_section"] for r in ap}
    return t, spikes


def node_first_spikes(sections):
    """{node index: first spike time} from one fibre's per-section spike times,
    plus 1 + the highest node index that spiked (NOT the fibre's node count:
    only sections that spiked within the run are listed)."""
    first, n_nodes = {}, 0
    for sec, times in sections.items():
        m = re.fullmatch(r"node\[(\d+)\]", sec)
        if not m:
            continue
        k = int(m.group(1))
        n_nodes = max(n_nodes, k + 1)
        times = times if isinstance(times, list) else [times]
        if times:
            first[k] = min(times)
    return first, n_nodes


def check_spike_timing(config, neuron_h5=None, tol_s=5e-5):
    """Sanity check before trusting the classification: the earliest node spike
    in the Action Potential Sensor should be at the titration's first-spike node
    and time (i.e. the sensor holds the threshold run)."""
    t, spikes = read_neuron_sensors(config, neuron_h5)
    rows = []
    for _, r in t.iterrows():
        first, n = node_first_spikes(spikes.get(r["NeuronName"], {}))
        if not first:
            rows.append({"NeuronName": r["NeuronName"], "ok": False, "why": "no node spikes"})
            continue
        k = min(first, key=first.get)
        rows.append({"NeuronName": r["NeuronName"], "n_nodes_spiked": n,
                     "node_match": k == r["first_node"],
                     "time_match": abs(first[k] - r["time_of_first_spike"]) <= tol_s,
                     "ok": (k == r["first_node"]) and abs(first[k] - r["time_of_first_spike"]) <= tol_s})
    df = pd.DataFrame(rows)
    print(f"{config}: {df['ok'].mean() * 100:.1f}% of fibres consistent "
          f"(node {df.get('node_match', pd.Series(dtype=bool)).mean() * 100:.1f}%, "
          f"time {df.get('time_match', pd.Series(dtype=bool)).mean() * 100:.1f}%)")
    return df


# =============================================================================
# 3. PROPAGATION CLASSIFICATION
# =============================================================================
def classify_propagation(config, neuron_h5=None, prof=None, block_margin_s=3e-4, min_front_nodes=3):
    """One row per NEURON fibre: where the spike started, which way(s) it
    travelled, and the class.

    How direction is read (revised 2026-12-01): the run lasts only 6.01 ms, so
    a spike travelling to the periphery is still on its way when the run ends
    (~26 cm from its start). "Reached the far end" is therefore not used.
    Instead, for each side of the start node we look at the spike FRONT:
      * the front moves toward the cord if nodes below the start spiked
        (at least `min_front_nodes` of them, or node[0] itself);
      * it moves toward the periphery if nodes beyond the start spiked;
      * a front that stops early - its farthest node spiked more than
        `block_margin_s` before the end of the run and it is not at the
        fibre's end - is counted as BLOCKED on that side (one-sided block,
        e.g. by hyperpolarization next to the start site). A front still
        moving when the run ends is not blocked, just not finished.

    Classes:
      REZ-initiated (presumed to enter the cord)    start at node[0] (option A)
      distal-end initiated                           start at the fibre's last node
      bidirectional                                  interior start, both fronts move
      toward cord only (blocked distally)            interior start
      toward periphery only (blocked toward cord)    interior start
      local / blocked both ways                      neither front moves on
    `direction` translates this for the fibre type (sensory: toward the cord =
    orthodromic; motor: toward the periphery = orthodromic).
    Also: the start region, `reached_node0`, `blocked_cord_side`,
    `blocked_distal_side`, and from `prof` (node_profiles, any diameters) the
    path's end-drive ratio R_end for THIS fibre's diameter."""
    t, spikes = read_neuron_sensors(config, neuron_h5)
    t_end = neuron_end_time(config, neuron_h5)
    meta = titration_table(config)[["NeuronName", "path", "family", "sensory", "diameter_um",
                                    "Activation_Threshold (mA)", "Spike_Distance_mm"]]
    # node count of each discretized fibre (fiber_max_nodes.csv, Max_Node =
    # highest node index, so the last node is Max_Node)
    mx_path = os.path.join(PROJECT_DIR, "fiber_max_nodes.csv")
    last_node = {}
    if os.path.exists(mx_path):
        mx = pd.read_csv(mx_path)
        last_node = dict(zip(mx["Fiber_Name"].str.strip(), mx["Max_Node"]))
    rows = []
    for _, r in t.iterrows():
        first, _n = node_first_spikes(spikes.get(r["NeuronName"], {}))
        start = int(r["first_node"])
        last = last_node.get(r["NeuronName"].split("  (")[0].strip())
        below = sorted(k for k in first if k < start)
        above = sorted(k for k in first if k > start)
        # does each front move on?
        to_cord = start == 0 or 0 in first or len(below) >= min_front_nodes
        to_periph = (last is not None and start >= last) or len(above) >= min_front_nodes
        # does a moving front stop early (block)?
        def stopped(nodes, at_end):
            if not nodes or at_end:
                return False
            tip = nodes[0] if nodes is below else nodes[-1]
            return first[tip] < t_end - block_margin_s
        blocked_cord = start > 0 and stopped(below, 0 in first)
        blocked_dist = stopped(above, last is not None and above and above[-1] >= last)
        if start == 0:
            cls = REZ_CATEGORY
        elif last is not None and start >= last:
            cls = "distal-end initiated"
        elif to_cord and to_periph and not (blocked_cord or blocked_dist):
            cls = "bidirectional"
        elif to_cord and not blocked_cord and (blocked_dist or not to_periph):
            cls = "toward cord only (blocked distally)"
        elif to_periph and not blocked_dist and (blocked_cord or not to_cord):
            cls = "toward periphery only (blocked toward cord)"
        else:
            cls = "local / blocked both ways"
        rows.append({"NeuronName": r["NeuronName"], "start_node": start, "last_node": last,
                     "reached_node0": 0 in first, "blocked_cord_side": blocked_cord,
                     "blocked_distal_side": blocked_dist, "farthest_node_spiked": max(first) if first else None,
                     "class": cls, "start_x": r["first_x"], "start_y": r["first_y"], "start_z": r["first_z"]})
    c = pd.DataFrame(rows).merge(meta, on="NeuronName", how="left")

    def direction(row):
        sens = bool(row["sensory"])
        cls = row["class"]
        if cls == REZ_CATEGORY:
            return "orthodromic into cord (presumed)" if sens else "antidromic into cord (presumed)"
        if cls == "bidirectional":
            return "both"
        if cls.startswith("toward cord") or cls == "distal-end initiated":
            return "orthodromic" if sens else "antidromic"
        if cls.startswith("toward periphery"):
            return "antidromic" if sens else "orthodromic"
        return "none"
    c["direction"] = c.apply(direction, axis=1)

    # start region: nearest point of the path to the recorded first-spike position
    anat = anatomy()
    paths = load_paths(anat)
    reg = []
    for _, row in c.iterrows():
        P = paths.get(row["path"])
        if P is None:
            reg.append(None); continue
        Q, _ = resample(P, INTERNODE_FALLBACK_M[15] / 2)
        k = np.argmin(np.linalg.norm(Q - [row["start_x"], row["start_y"], row["start_z"]], axis=1))
        reg.append(label_regions(row["path"], Q[k:k + 1], anat)[0])
    c["start_region"] = reg
    # end-drive ratio of this fibre's own diameter (node spacing differs per diameter)
    if prof is not None:
        r_end = (prof[prof["node"] == 0].drop_duplicates(["config", "path", "diameter_um"])
                 .set_index(["config", "path", "diameter_um"])["R_end"])
        c["R_end"] = [r_end.get((config, p, int(d)), np.nan) for p, d in zip(c["path"], c["diameter_um"])]
    c.insert(0, "config", config)
    return c


# =============================================================================
# FIGURES
# =============================================================================
# One colour per region, the same in every figure (incl. region_boundaries.png).
REGION_ORDER = ["A Central descending bundle", "B Branches flanking the bundle",
                "C Paired trunks below the split", "E Longitudinal branches",
                "F Oblique branches near the lateral pads", "D/G Thin distal continuations"]
REGION_COLORS = {"A Central descending bundle": "#2a78d6", "B Branches flanking the bundle": "#eb6834",
                 "C Paired trunks below the split": "#1baf7a", "E Longitudinal branches": "#eda100",
                 "F Oblique branches near the lateral pads": "#e87ba4",
                 "D/G Thin distal continuations": "#008300"}
CONFIG_ORDER = ["DV-U", "DV-PU", "DV-I", "DV-PI", "DM-C", "DM-R", "DO-I", "DO-C", "DH-C"]
# Direction classes in a fixed order and colour (sensory and motor share them).
DIRECTION_ORDER = ["orthodromic into cord (presumed)", "antidromic into cord (presumed)", "both",
                   "orthodromic", "antidromic", "none"]
DIRECTION_COLORS = {"orthodromic into cord (presumed)": "#2a78d6", "antidromic into cord (presumed)": "#6250d6",
                    "both": "#b9b8b3", "orthodromic": "#1baf7a", "antidromic": "#eb6834", "none": "#52514e"}


def _config_rows(configs):
    """Base configs in the usual order, each followed by its Reversed variant."""
    out = []
    for b in CONFIG_ORDER:
        out += [c for c in (b, f"{b} - Reversed") if c in set(configs)]
    return out + [c for c in configs if c not in out]


def _wrap(label, width=16):
    import textwrap
    return "\n".join(textwrap.wrap(label, width))


def plot_region_heatmap(metrics, value="median_peak_Vm2", out_png=None, vmin=100.0, vmax=1e4, title=None):
    """Configs (rows; Normal then Reversed) x regions. Default: the median over
    the region's paths of each path's strongest depolarizing drive, in V/m^2 at
    100 mA, on a log colour scale spanning the renders' range (100 V/m^2 =
    -40 dB ... 10,000 V/m^2 = 0 dB). Cells below 100 V/m^2 are grey ('<100').
    value='median_peak_dB' gives the same in dB."""
    import matplotlib.pyplot as plt
    from matplotlib import cm, colors
    is_db = value.endswith("_dB")
    if is_db and vmax == 1e4:
        vmin, vmax = -40.0, 0.0
    m = metrics.pivot_table(index="config", columns="region", values=value)
    m = m.loc[_config_rows(m.index), [r for r in REGION_ORDER if r in m.columns]]
    cmap = cm.get_cmap("Blues").copy(); cmap.set_under("#ebebe8")
    norm = colors.Normalize(vmin, vmax) if is_db else colors.LogNorm(vmin, vmax)
    fig, ax = plt.subplots(figsize=(1.7 * m.shape[1] + 3.5, 0.42 * m.shape[0] + 2.2))
    fig.patch.set_facecolor("#fcfcfb")
    vals = m.values if is_db else np.where(m.values > 0, m.values, vmin / 10)
    im = ax.imshow(vals, aspect="auto", cmap=cmap, norm=norm)
    ax.set_xticks(range(m.shape[1]), [_wrap(c) for c in m.columns], fontsize=8)
    ax.set_yticks(range(m.shape[0]), m.index, fontsize=9)
    for (i, j), v in np.ndenumerate(m.values):
        if v < vmin:
            txt = f"<{vmin:g}"
        else:
            txt = f"{v:.1f}" if is_db else f"{v:,.0f}"
        dark = norm(v) > 0.55
        ax.text(j, i, txt, ha="center", va="center", fontsize=7, color="#fcfcfb" if dark else "#0b0b0b")
    for k in range(1, m.shape[0]):
        if not m.index[k].endswith("Reversed"):
            ax.axhline(k - 0.5, color="#fcfcfb", lw=2)        # gap between config pairs
    label = "dB re 1e4 V/m² (100 mA)" if is_db else "V/m² at 100 mA (log scale)"
    fig.colorbar(im, ax=ax, extend="min", label=label)
    # The field does not depend on fibre diameter; only the sampling distance
    # does (values change ~+/-20% between 1.09 and 1.76 mm, config ranking kept).
    # So the title names the sampling distance, not a fibre size.
    dx = metrics["dx_mm"].iloc[0] if "dx_mm" in metrics else None
    samp = f"sampled every {dx:.2f} mm along the nerve" if dx else "node-spacing sampling"
    ax.set_title(title or f"Depolarizing drive by region (median of each path's peak), {samp}, 100 mA",
                 fontsize=11)
    fig.tight_layout()
    if out_png:
        fig.savefig(out_png, dpi=200, facecolor=fig.get_facecolor())
    return fig


def plot_start_regions(classes, out_png=None, diameter_um=15):
    """Share of spike start sites per region, per config (one diameter), in the
    region colours of region_boundaries.png."""
    import matplotlib.pyplot as plt
    c = classes[classes["diameter_um"] == diameter_um]
    tab = pd.crosstab(c["config"], c["start_region"], normalize="index")
    tab = tab.loc[_config_rows(tab.index)[::-1], [r for r in REGION_ORDER if r in tab.columns]]
    fig, ax = plt.subplots(figsize=(10, 0.4 * len(tab) + 2))
    fig.patch.set_facecolor("#fcfcfb"); ax.set_facecolor("#fcfcfb")
    left = np.zeros(len(tab))
    for r in tab.columns:
        ax.barh(tab.index, tab[r], left=left, color=REGION_COLORS[r], edgecolor="#fcfcfb", lw=1.5, label=r)
        left += tab[r].values
    ax.set_xlim(0, 1); ax.set_xlabel("share of fibres")
    ax.set_title(f"Where spikes start ({diameter_um} µm fibres, all families)", fontsize=11)
    ax.legend(fontsize=8, bbox_to_anchor=(1.01, 1), loc="upper left", frameon=False)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    fig.tight_layout()
    if out_png:
        fig.savefig(out_png, dpi=200, facecolor=fig.get_facecolor())
    return fig


def plot_propagation_classes(classes, out_png=None):
    """Spike direction per config, sensory and motor fibres side by side (all
    diameters). REZ starts are shown as their own colours."""
    import matplotlib.pyplot as plt
    fig, axs = plt.subplots(1, 2, figsize=(14, 0.42 * classes["config"].nunique() + 2.5), sharey=True)
    fig.patch.set_facecolor("#fcfcfb")
    rows = _config_rows(classes["config"].unique())[::-1]
    for ax, (kind, sens) in zip(axs, (("Sensory fibres", True), ("Motor fibres", False))):
        c = classes[classes["sensory"] == sens]
        tab = pd.crosstab(c["config"], c["direction"], normalize="index").reindex(rows).fillna(0)
        left = np.zeros(len(tab))
        for d in DIRECTION_ORDER:
            if d in tab.columns:
                ax.barh(tab.index, tab[d], left=left, color=DIRECTION_COLORS[d], edgecolor="#fcfcfb",
                        lw=1.5, label=d)
                left += tab[d].values
        ax.set_xlim(0, 1); ax.set_xlabel("share of fibres"); ax.set_title(kind, fontsize=11)
        ax.set_facecolor("#fcfcfb")
        for s in ("top", "right"):
            ax.spines[s].set_visible(False)
    h, l = [], []
    for ax in axs:
        for hh, ll in zip(*ax.get_legend_handles_labels()):
            if ll not in l:
                h.append(hh); l.append(ll)
    order = [l.index(d) for d in DIRECTION_ORDER if d in l]
    fig.legend([h[i] for i in order], [l[i] for i in order], loc="lower center", ncol=len(order),
               fontsize=8, frameon=False)
    fig.suptitle("Spike direction (sensory: toward the cord = orthodromic; motor: toward the periphery = orthodromic)",
                 fontsize=11)
    fig.tight_layout(rect=(0, 0.05, 1, 0.97))
    if out_png:
        fig.savefig(out_png, dpi=200, facecolor=fig.get_facecolor())
    return fig


# =============================================================================
# RUN EVERYTHING
# =============================================================================
def run_region_analysis(configs, diameters_um=(10, 15, 20), figure_diameter_um=15,
                        classify=True, figures=True, allow_archive=False):
    """Everything for a list of configs (Reversed configs are handled with their
    base config, since they share its field):
      * node drive for every fibre diameter (each with its own node spacing) and
        both polarities -> region metrics and end-drive ratios per diameter;
      * propagation classes for each config whose NEURON result can be found
        (C: first; the D: archive too if allow_archive=True - read-only, and only
        with Cole's OK), with each fibre's R_end taken from its own diameter;
      * figures for `figure_diameter_um`.
    The potential is read once per base config. Writes CSVs/PNGs to ANALYSIS_DIR."""
    os.makedirs(ANALYSIS_DIR, exist_ok=True)
    wanted = set(configs)
    metrics, ends, classes = [], [], []
    for base in dict.fromkeys(base_config(c)[0] for c in configs):
        profs = []
        try:
            normalization_factor(base)
        except KeyError as e:          # e.g. DH-C: factor not in the CSV yet
            print(f"[{base}] field part skipped: {e}", flush=True)
        else:
            print(f"[{base}] reading potential ...", flush=True)
            V = load_potential(base)
            for d in diameters_um:
                prof = node_profiles(base, d, V=V)
                profs.append(prof)
                metrics.append(region_metrics(prof))
                ends.append(prof[prof["node"] == 0][["config", "polarity", "path", "family", "diameter_um",
                                                     "dx_mm", "f0_cut", "f0_bend", "f_interior_max", "R_end"]])
                print(f"[{base}] {d} um: dx = {prof['dx_mm'].iloc[0]:.3f} mm", flush=True)
            del V
        prof_all = pd.concat(profs, ignore_index=True) if profs else None
        if classify:
            for cfg in (base, f"{base} - Reversed"):
                if cfg not in wanted:
                    continue
                try:
                    h5 = _find_output_h5(f"NEURON - {cfg}", min_bytes=1_000_000_000,
                                         allow_archive=allow_archive)
                    print(f"[{cfg}] NEURON result: {h5}", flush=True)
                    classes.append(classify_propagation(cfg, neuron_h5=h5, prof=prof_all))
                except FileNotFoundError as e:
                    print(f"[{cfg}] classification skipped: {e}")
    met = pd.concat(metrics, ignore_index=True)
    met.to_csv(os.path.join(ANALYSIS_DIR, "region_metrics.csv"), index=False)
    end_tab = pd.concat(ends, ignore_index=True)
    end_tab.to_csv(os.path.join(ANALYSIS_DIR, "end_drive.csv"), index=False)
    cls = pd.concat(classes, ignore_index=True) if classes else None
    if cls is not None:
        cls.to_csv(os.path.join(ANALYSIS_DIR, "propagation_classes.csv"), index=False)
    if figures:
        m = met[met["diameter_um"] == figure_diameter_um]
        plot_region_heatmap(m, out_png=os.path.join(ANALYSIS_DIR, "region_heatmap.png"))
        if cls is not None:
            plot_start_regions(cls, os.path.join(ANALYSIS_DIR, f"start_regions_D{figure_diameter_um}.png"),
                               figure_diameter_um)
            plot_propagation_classes(cls, os.path.join(ANALYSIS_DIR, "propagation_classes.png"))
    return met, end_tab, cls


# =============================================================================
# SEPARATE PROCESS: read a ZFP-compressed dataset with Sim4Life's HDF5
# =============================================================================
def _zfp_read_main(src, dset, out, nx, ny, nz):
    """Loads Sim4Life's Xhdf5.dll and h5zfp.dll, registers the ZFP filter, opens
    `src` READ-ONLY and saves dataset `dset` (float64, shape nx,ny,nz) to `out`.
    Runs in its own process so a DLL problem cannot affect anything else."""
    import ctypes
    os.add_dll_directory(SIM4LIFE_SOLVERS)
    x = ctypes.CDLL(os.path.join(SIM4LIFE_SOLVERS, "Xhdf5.dll"))
    z = ctypes.CDLL(os.path.join(SIM4LIFE_SOLVERS, "h5zfp.dll"))
    hid = ctypes.c_int64
    x.H5Fopen.restype = hid; x.H5Fopen.argtypes = [ctypes.c_char_p, ctypes.c_uint, hid]
    x.H5Dopen2.restype = hid; x.H5Dopen2.argtypes = [hid, ctypes.c_char_p, hid]
    x.H5Dread.restype = ctypes.c_int; x.H5Dread.argtypes = [hid, hid, hid, hid, hid, ctypes.c_void_p]
    x.H5Dclose.argtypes = [hid]; x.H5Fclose.argtypes = [hid]
    assert x.H5open() >= 0
    z.H5Z_zfp_initialize()
    f = x.H5Fopen(src.encode(), 0, 0)                       # 0 = H5F_ACC_RDONLY
    assert f >= 0, "cannot open " + src
    d = x.H5Dopen2(f, dset.encode(), 0)
    assert d >= 0, "cannot open dataset"
    buf = np.empty((nx, ny, nz), dtype=np.float64)
    rc = x.H5Dread(d, hid.in_dll(x, "H5T_NATIVE_DOUBLE_g").value, 0, 0, 0, buf.ctypes.data)
    x.H5Dclose(d); x.H5Fclose(f)
    assert rc >= 0, "read failed"
    np.save(out, buf)


if __name__ == "__main__" and len(sys.argv) > 1 and sys.argv[1] == "--zfp-read":
    _zfp_read_main(sys.argv[2], sys.argv[3], sys.argv[4], *map(int, sys.argv[5:8]))
