"""
Grouped bar chart of spike-initiation-site classes (spike_site_classifier.py),
one group per electrode config, Normal and Reversed polarity in two panels.

Usage (Sim4Life's Python, no kernel needed):
    python.exe -I make_spike_site_chart.py Sensory 15
    python.exe -I make_spike_site_chart.py Motor 15
Writes Spike_Site_<Modality>_<d>um.png (+ _counts.json) next to this script.
Motor fibres never get "DRG"; their third bar is "DRG level (motor)" (a motor
fibre spiking where the combined L3-S2 root mesh passes the DRG swelling).
"""
import csv, json, os, sys
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Patch

MODALITY = sys.argv[1] if len(sys.argv) > 1 else "Sensory"
DIAM = sys.argv[2] if len(sys.argv) > 2 else "15"
BASE = r"C:\Users\kramerlab\Documents\ZMT\Sim4Life\9.2\Simulation_Results\Publication_Results_Final"
OUT = os.path.dirname(os.path.abspath(__file__))
CONFIGS = ["DV-U", "DV-PU", "DV-I", "DV-PI", "DM-C", "DM-R", "DO-I", "DO-C", "DH-C"]
CLASSES = ["REZ", "Root", "DRG" if MODALITY == "Sensory" else "DRG level (motor)", "Periphery"]
COLORS = ["#2a78d6", "#eb6834", "#1baf7a", "#eda100"]          # palette slots 1-4, fixed order
INK, MUTED, GRID, AXIS, SURF = "#0b0b0b", "#898781", "#e1e0d9", "#c3c2b7", "#fcfcfb"
TAG = f"{MODALITY} MRG Neuron {DIAM}.00um"


def counts(cfg):
    p = os.path.join(BASE, cfg, f"{cfg}_spike_locations.csv")
    if not os.path.exists(p):
        return None
    rows = [r for r in csv.DictReader(open(p)) if TAG in r["Fiber Name"]]
    c = {k: sum(r["Spike_Site"] == k for r in rows) for k in CLASSES}
    c["end"] = sum(r["Spike_Site"] == "Periphery" and r["At_Fibre_End"] == "True" for r in rows)
    c["n"] = len(rows)
    return c


data = {"Normal": {c: counts(c) for c in CONFIGS},
        "Reversed": {c: counts(f"{c} - Reversed") for c in CONFIGS}}
n = next(v["n"] for v in data["Normal"].values() if v)
stem = f"Spike_Site_{MODALITY}_{DIAM}um"
json.dump(data, open(os.path.join(OUT, stem + "_counts.json"), "w"), indent=1)

plt.rcParams.update({"font.family": "Segoe UI", "font.size": 10})
fig, axes = plt.subplots(2, 1, figsize=(13, 8.5), sharex=True, facecolor=SURF)
w, gap = 0.19, 0.012
ymax = max(max(v[k] for k in CLASSES) for p in data.values() for v in p.values() if v)
for ax, pol in zip(axes, ["Normal", "Reversed"]):
    ax.set_facecolor(SURF)
    for i, cfg in enumerate(CONFIGS):
        c = data[pol][cfg]
        if c is None:
            ax.text(i, ymax * 0.04, "no Reversed\nNEURON results", ha="center", va="bottom", color=MUTED, fontsize=8.5)
            continue
        for j, (k, col) in enumerate(zip(CLASSES, COLORS)):
            x = i + (j - 1.5) * w
            ax.bar(x, c[k], width=w - gap, color=col, edgecolor="none", zorder=3)
            if k == "Periphery" and c["end"]:
                ax.bar(x, c["end"], width=w - gap, color="none", edgecolor="#8a5e00",
                       hatch="////", linewidth=0, zorder=4)
            if c[k]:
                ax.text(x, c[k] + ymax * 0.01, str(c[k]), ha="center", va="bottom", fontsize=7.5, color="#52514e")
    ax.set_ylim(0, ymax * 1.08)
    ax.set_ylabel(f"Fibres (of {n})", color="#52514e")
    ax.set_title(f"{pol} polarity", loc="left", fontsize=12, color=INK, fontweight="semibold")
    ax.grid(axis="y", color=GRID, linewidth=0.8, zorder=0)
    for s in ("top", "right", "left"):
        ax.spines[s].set_visible(False)
    ax.spines["bottom"].set_color(AXIS)
    ax.tick_params(colors=MUTED, length=0)
axes[1].set_xticks(range(len(CONFIGS)), CONFIGS, color=INK, fontsize=10.5)
handles = [Patch(color=c, label=k) for k, c in zip(CLASSES, COLORS)]
handles.append(Patch(facecolor="white", edgecolor="#8a5e00", hatch="////", label="of which at fibre end"))
fig.legend(handles=handles, loc="upper right", ncol=5, frameon=False, bbox_to_anchor=(0.99, 0.985))
fig.suptitle(f"Spike initiation site by anatomy: {MODALITY.lower()} fibres, {DIAM} \u00b5m (n = {n} per config)",
             x=0.01, y=0.985, ha="left", fontsize=13, color=INK, fontweight="semibold")
fig.tight_layout(rect=(0, 0, 1, 0.95))
out = os.path.join(OUT, stem + ".png")
fig.savefig(out, dpi=160, facecolor=SURF)
print(out)
print(json.dumps({p: {c: (None if v is None else [v[k] for k in CLASSES] + [v["end"]]) for c, v in d.items()} for p, d in data.items()}))
