"""
spike_site_classifier.py - anatomical class of each spike-initiation site
==========================================================================

Purpose
-------
Label every row of <cfg>_spike_locations.csv with WHERE along the fibre the
spike started:

    REZ                root entry zone: within REZ_MM of node[0] (the cord end)
    Root               between the REZ and the DRG (sensory) / the spinal nerve
                       junction (motor, T7-L2)
    DRG                inside the dorsal root ganglion swelling (sensory fibres),
                       widened by DRG_MARGIN_NODES node spacings on each side
    DRG level (motor)  a MOTOR fibre spiking inside the DRG swelling. Below L2
                       the model has one combined root mesh, so motor fibres pass
                       the swelling too, although anatomically they run BESIDE
                       the ganglion (Cole 2026-12-01: keep as a separate class)
    Periphery          beyond the DRG (sensory) / beyond the junction (motor T7-L2)

plus a separate flag
    At_Fibre_End       True if the spike is at the last or second-to-last node
                       (the cut-end effect discussed in Issue 6)

Inputs (all CSV, so this module runs outside Sim4Life too)
-----------------------------------------------------------
  <cfg>/<cfg>_spike_locations.csv     Spike Node, Spike_Distance_mm, Fiber_Length_mm
                                      (columns added 2026-12-01)
  DRG_Localization/drg_per_fibre.csv  per fibre spline: junction_s_mm and the DRG
                                      centre/extent along the fibre (drg_locator.py)
  fiber_max_nodes.csv                 last node index of every fibre

How a fibre's landmarks are chosen
-----------------------------------
  kind "dorsal"  (Nerve_dorsal_root_* / Dorsal_root_*, T7-L2, sensory):
                 REZ | Root | DRG [extent_lo, extent_hi] | Periphery
  kind "ventral" (Nerve_ventral_root_* / Ventral_root_*, T7-L2, motor):
                 REZ | Root (< junction) | Periphery (>= junction)
  kind "root"    (Nerve_root_<L3..S2>_*, combined root, sensory AND motor):
                 REZ | Root | DRG or DRG level (motor) | Periphery
  The REZ test comes first, so a spike within REZ_MM is "REZ" even if a DRG
  were that close (it never is: DRGs sit >= 10 mm out).

Usage
-----
    from spike_site_classifier import classify_config, classify_all
    df = classify_config("DV-I")          # returns the table, writes the CSV
    classify_all()                        # every config + Spike_Site_Summary.csv

Written 2026-12-01 (Claude, for Cole).
"""

import csv
import io
import os
import re

RESULTS_ROOT = (r"C:\Users\kramerlab\Documents\ZMT\Sim4Life\9.2"
                r"\Simulation_Results\Publication_Results_Final")
DRG_TABLE_CSV = os.path.join(RESULTS_ROOT, "DRG_Localization", "drg_per_fibre.csv")
FIBRE_LIST_CSV = os.path.join(RESULTS_ROOT, "fiber_max_nodes.csv")
SUMMARY_CSV = os.path.join(RESULTS_ROOT, "Spike_Site_Summary.csv")

GEOMETRY_CSV = os.path.join(RESULTS_ROOT, "MRG_Fiber_Geometry.csv")

REZ_MM = 3.0            # root entry zone: within this distance of node[0] (Cole: 3 mm)
DRG_MARGIN_NODES = 1    # widen the measured DRG extent by this many node spacings on
                        # each side (Cole 2026-12-01): the half-max extent is tight
                        # (e.g. 19.0-21.5 mm at T11 right), so a spike one node outside
                        # it (22.2 mm) would otherwise count as Periphery
FIBRE_END_NODES = 2     # last N nodes count as "fibre end" (last and second-to-last)

CLASSES = ["REZ", "Root", "DRG", "DRG level (motor)", "Periphery"]
NEW_COLUMNS = ["Spike_Site", "At_Fibre_End"]


# ---------------------------------------------------------------------------
# Reading fibre names
# ---------------------------------------------------------------------------

def fibre_kind(spline_name):
    """'dorsal' / 'ventral' / 'root' from the spline name (same rule as drg_locator)."""
    low = spline_name.lower()
    if "dorsal_root" in low:
        return "dorsal"
    if "ventral_root" in low:
        return "ventral"
    return "root"


def split_fibre_name(fiber_name):
    """
    "Nerve_root_L3_nerve_femoral_left_01 [Motor MRG Neuron 10.00um]  (Discretized_...)"
    -> spline "Nerve_root_L3_nerve_femoral_left_01",
       neuron "Nerve_root_L3_nerve_femoral_left_01 [Motor MRG Neuron 10.00um]",
       modality "Motor"
    """
    neuron = fiber_name.split("  (")[0].strip()
    spline = neuron.split(" [")[0]
    m = re.search(r"\[(\w+) MRG", neuron)
    return spline, neuron, (m.group(1) if m else None)


# ---------------------------------------------------------------------------
# Landmarks
# ---------------------------------------------------------------------------

def load_landmarks(path=DRG_TABLE_CSV):
    """{spline: {"junction": mm, "drg_lo": mm or None, "drg_hi": mm or None}}"""
    out = {}
    with open(path, newline="") as f:
        for r in csv.DictReader(f):
            def num(k):
                v = r.get(k, "")
                return float(v) if v not in ("", None) else None
            out[r["spline"]] = {"junction": num("junction_s_mm"),
                                "drg_lo": num("extent_lo_mm"),
                                "drg_hi": num("extent_hi_mm")}
    return out


def load_node_spacing(path=GEOMETRY_CSV):
    """{axon diameter in um: node-node separation in mm} from MRG_Fiber_Geometry.csv."""
    with open(path, newline="") as f:
        return {int(float(r["Axon_Diameter_um"])): float(r["Node_Node_Separation_um"]) / 1000.0
                for r in csv.DictReader(f)}


def fibre_diameter_um(neuron_name):
    """10 / 15 / 20 from "... [Sensory MRG Neuron 15.00um]"."""
    m = re.search(r"MRG Neuron ([\d.]+)um", neuron_name)
    return int(round(float(m.group(1)))) if m else None


def load_last_nodes(path=FIBRE_LIST_CSV):
    """{neuron name "<spline> [<model> <d>um]": Max_Node (0-based index of the last node)}"""
    with open(path, newline="") as f:
        return {r["Fiber_Name"]: int(r["Max_Node"]) for r in csv.DictReader(f)}


# ---------------------------------------------------------------------------
# Classification of one spike
# ---------------------------------------------------------------------------

def classify_spike(distance_mm, kind, modality, landmarks, margin_mm=0.0):
    """
    The anatomical class of one spike (see the module docstring).
    landmarks: this fibre's {"junction", "drg_lo", "drg_hi"} or None if unknown.
    margin_mm: added to the DRG extent on both sides (one node spacing).
    Returns "Unknown" when the needed landmark is missing.
    """
    if distance_mm <= REZ_MM:
        return "REZ"
    if not landmarks:
        return "Unknown"

    if kind == "ventral":
        j = landmarks["junction"]
        if j is None:
            return "Unknown"
        return "Root" if distance_mm < j else "Periphery"

    lo, hi = landmarks["drg_lo"], landmarks["drg_hi"]
    if lo is None or hi is None:
        return "Unknown"
    lo, hi = lo - margin_mm, hi + margin_mm
    if distance_mm < lo:
        return "Root"
    if distance_mm <= hi:
        return "DRG" if modality == "Sensory" else "DRG level (motor)"
    return "Periphery"


# ---------------------------------------------------------------------------
# One config / all configs
# ---------------------------------------------------------------------------

def classify_rows(rows, landmarks=None, last_nodes=None):
    """Add Spike_Site and At_Fibre_End to a list of spike-table row dicts (in place)."""
    landmarks = landmarks if landmarks is not None else load_landmarks()
    last_nodes = last_nodes if last_nodes is not None else load_last_nodes()
    spacing = load_node_spacing()
    for r in rows:
        spline, neuron, modality = split_fibre_name(r["Fiber Name"])
        kind = fibre_kind(spline)
        margin = DRG_MARGIN_NODES * spacing.get(fibre_diameter_um(neuron), 0.0)
        r["Spike_Site"] = classify_spike(float(r["Spike_Distance_mm"]), kind, modality,
                                         landmarks.get(spline), margin)
        last = last_nodes.get(neuron)
        r["At_Fibre_End"] = (str(int(r["Spike Node"]) >= last - (FIBRE_END_NODES - 1))
                             if last is not None else "")
    return rows


def classify_config(cfg, write=True, landmarks=None, last_nodes=None):
    """
    Classify every spike of one config. With write=True the two columns are
    added to (or replaced in) <cfg>_spike_locations.csv, keeping its line
    endings. Returns the rows.
    """
    path = os.path.join(RESULTS_ROOT, cfg, f"{cfg}_spike_locations.csv")
    raw = open(path, "rb").read()
    nl = "\r\n" if b"\r\n" in raw else "\n"
    rows = list(csv.DictReader(io.StringIO(raw.decode("utf-8"))))
    if "Spike_Distance_mm" not in rows[0]:
        raise ValueError(f"{path} has no Spike_Distance_mm column - add the distance columns first")
    classify_rows(rows, landmarks, last_nodes)
    if write:
        cols = [c for c in rows[0] if c not in NEW_COLUMNS] + NEW_COLUMNS
        out = io.StringIO()
        w = csv.DictWriter(out, fieldnames=cols, lineterminator=nl)
        w.writeheader()
        w.writerows(rows)
        open(path, "wb").write(out.getvalue().encode("utf-8"))
    return rows


def all_configs():
    """Every config folder that has a <cfg>_spike_locations.csv."""
    out = []
    for d in sorted(os.listdir(RESULTS_ROOT)):
        if os.path.isfile(os.path.join(RESULTS_ROOT, d, f"{d}_spike_locations.csv")):
            out.append(d)
    return out


def classify_all(configs=None, write=True):
    """
    Classify every config and write Spike_Site_Summary.csv: one row per
    config x fibre kind x modality, with the count in each class and how many
    of those spikes are at the fibre end.
    """
    landmarks, last_nodes = load_landmarks(), load_last_nodes()
    summary = []
    for cfg in configs or all_configs():
        rows = classify_config(cfg, write, landmarks, last_nodes)
        groups = {}
        for r in rows:
            spline, _, modality = split_fibre_name(r["Fiber Name"])
            key = (fibre_kind(spline), modality)
            g = groups.setdefault(key, {c: 0 for c in CLASSES + ["Unknown"]} | {"At_Fibre_End": 0, "Total": 0})
            g[r["Spike_Site"]] += 1
            g["At_Fibre_End"] += r["At_Fibre_End"] == "True"
            g["Total"] += 1
        for (kind, modality), g in sorted(groups.items()):
            summary.append({"Config": cfg, "Fibre_Kind": kind, "Modality": modality, **g})
        n_unknown = sum(r["Spike_Site"] == "Unknown" for r in rows)
        print(f"{cfg:18} " + "  ".join(f"{c}: {sum(r['Spike_Site'] == c for r in rows)}" for c in CLASSES)
              + (f"  Unknown: {n_unknown}" if n_unknown else ""))
    if write:
        with open(SUMMARY_CSV, "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(summary[0]))
            w.writeheader()
            w.writerows(summary)
    return summary
