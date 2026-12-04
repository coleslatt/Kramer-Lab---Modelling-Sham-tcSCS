"""Draws Publication_Results_Final/_Region_Analysis/region_boundaries.png: every node of the
263 nerve paths coloured by region (nerve_region_analysis.label_regions), with the dura
boundary, knee / mid-thigh lines, node[0] and the cathode. Offline; run with
Sim4Life's Python -I. Redraw whenever the region boundaries change."""
import sys, numpy as np, pandas as pd
sys.path.insert(0, r"C:\Users\kramerlab\Documents\ZMT\Sim4Life\9.2\Functions")
import nerve_region_analysis as nra
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D

grid = nra.load_grid(); anat = nra.anatomy(grid); paths = nra.load_paths(anat)
COL = {"A Central descending bundle": "#2a78d6", "B Branches flanking the bundle": "#eb6834",
       "C Paired trunks below the split": "#1baf7a", "E Longitudinal branches": "#eda100",
       "F Oblique branches near the lateral pads": "#e87ba4", "D/G Thin distal continuations": "#008300",
       "other": "#9a9a96"}
segs = []
for n, P in paths.items():
    Q, _ = nra.resample(P, 0.00148)
    lab = nra.label_regions(n, Q, anat)
    segs.append((Q, lab))

# body silhouette (back view: project along x) from non-background voxels
vox = grid["voxels"]; bg = np.bincount(vox[::20, ::20, ::20].ravel()).argmax()
ax_ = grid["axes"]; cy = (ax_[1][:-1] + ax_[1][1:]) / 2; cz = (ax_[2][:-1] + ax_[2][1:]) / 2
cx = (ax_[0][:-1] + ax_[0][1:]) / 2
sil_back = (vox != bg).any(axis=0)       # y x z
sil_side = (vox != bg).any(axis=1)       # x x z
# cathode / DM pad gels for orientation
gel_names = {"Cathode_midline_gel": "cathode", "Anode_caudal_midline_gel": "DM-C anode", "Anode_rostral_midline_gel": "DM-R anode"}
gels = {}
for v, nme in grid["label_name"].items():
    if nme in gel_names:
        i, j, k = np.nonzero(vox == v)
        gels[gel_names[nme]] = (cx[i].mean(), cy[j].mean(), cz[k].mean())

fig, axs = plt.subplots(1, 3, figsize=(17, 11), gridspec_kw={"width_ratios": [1.1, 0.8, 1.3]})
fig.patch.set_facecolor("#fcfcfb")
views = [(axs[0], 1, "Back view (whole body)", sil_back, cy, None),
         (axs[1], 0, "Side view (whole body; front = right)", sil_side, cx, None),
         (axs[2], 1, "Back view, spine close-up", sil_back, cy, (0.85, 1.25))]
can = anat["canal"]
for ax, h, title, sil, ch, zoom in views:
    ax.set_facecolor("#fcfcfb")
    ax.contourf(ch, cz, sil.T.astype(float), levels=[0.5, 1.5], colors=["#ebebe8"])
    for Q, lab in segs:
        for r in COL:
            m = lab == r
            if m.any():
                ax.plot(np.where(m, Q[:, h], np.nan), Q[:, 2], color=COL[r], lw=1.2 if zoom else 0.8)
        ax.plot(Q[0, h], Q[0, 2], "o", ms=3 if zoom else 2, color="#0b0b0b", zorder=5)
    # canal boundary (dura radius around its centreline)
    ax.plot(can[:, h] - can[:, 3], can[:, 2], color="#52514e", lw=0.8, ls="--")
    ax.plot(can[:, h] + can[:, 3], can[:, 2], color="#52514e", lw=0.8, ls="--")
    for z, lbl in ((anat["knee_z"], "knee (mean patella height)"), (anat["midthigh_z"], "mid-thigh (femur top / knee midpoint)")):
        if zoom is None or zoom[0] <= z <= zoom[1]:
            ax.axhline(z, color="#52514e", lw=0.8, ls=":")
            ax.text(ax.get_xlim()[0] if False else ch.min(), z + 0.005, f" {lbl}  z={z:.2f} m", fontsize=8, color="#52514e")
    for nm, c in gels.items():
        ax.plot(c[h], c[2], "s", ms=9 if zoom else 5, mfc="none", mec="#0b0b0b")
        if zoom:
            ax.text(c[h] + 0.012, c[2], nm, fontsize=8, va="center", color="#0b0b0b")
    ax.set_aspect("equal"); ax.set_title(title, fontsize=11)
    ax.set_xlabel("y (m)" if h == 1 else "x (m)"); ax.set_ylabel("z (m)")
    if zoom:
        ax.set_ylim(*zoom)
        cxm = np.median(can[(can[:, 2] > zoom[0]) & (can[:, 2] < zoom[1]), h])
        ax.set_xlim(cxm - 0.2, cxm + 0.2)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
handles = [Line2D([], [], color=c, lw=3, label=r) for r, c in COL.items() if r != "other"]
handles += [Line2D([], [], color="#52514e", ls="--", label="spinal canal boundary (dura)"),
            Line2D([], [], marker="o", ls="", color="#0b0b0b", ms=4, label="node[0] (root entry zone)"),
            Line2D([], [], marker="s", ls="", mfc="none", mec="#0b0b0b", ms=7, label="cathode / DM anode pads")]
fig.legend(handles=handles, loc="lower center", ncol=4, fontsize=9, frameon=False)
fig.suptitle("Provisional region boundaries along the 263 nerve paths (Jeduk); colour = region of each node",
             fontsize=13)
fig.tight_layout(rect=(0, 0.06, 1, 0.97))
out = nra.ANALYSIS_DIR + r"\region_boundaries.png"
fig.savefig(out, dpi=130, facecolor=fig.get_facecolor())
print(out)
# small table: share of nodes per region and family
rows = [(nra.path_family(n), l) for (n, _), (Q, lab) in zip(paths.items(), segs) for l in lab]
print(pd.crosstab(pd.Series([r[0] for r in rows], name="family"), pd.Series([r[1] for r in rows], name="region")).to_string())
