# Region analysis: depolarizing drive by nerve region, and spike direction

Made with `Functions/nerve_region_analysis.py` (Sim4Life project folder), offline
from the anisotropic EMLF results and the NEURON titration results.
Method and decisions: `Functions/nerve_region_analysis_PLAN.md`; issues: Simulation
Issues Log, Issues 6, 15, 16.

| File | What it is |
|---|---|
| `region_boundaries.png` | The 263 nerve paths, each node coloured by region (A–G, anterior/posterior merged); dura boundary, knee (z = 0.50 m) and mid-thigh (z = 0.68 m) cut-offs, node[0] |
| `region_heatmap.png` | Depolarizing drive per region: median over the region's paths of each path's peak, V/m² at 100 mA, sampled every 1.48 mm along the nerve, log scale 100–10,000 V/m² (= −40…0 dB re 1e4 V/m²), Normal and Reversed polarity. The field does not depend on fibre diameter; only the sampling distance matters (1.09 mm gives ~18% higher, 1.76 mm ~8% lower values, same config ranking) |
| `region_heatmap_summed.png` / `region_summed.csv` | Depolarizing drive, max(f, 0), **summed** over every 1.48 mm sample of all paths in the region, at 100 mA (cut-end node[0] excluded). Regions with more or longer paths have larger sums, so compare configurations within a region. The CSV also holds the sums from the previous conductivity tensor (`old`) |
| `region_heatmap_summed_old_vs_new.png` | The same sums for the previous tensor, the tangent tensor, and the change |
| `region_metrics.csv` | Per config × polarity × diameter (10/15/20 µm) × region: peak and median-of-path-peaks (dB and V/m²), mean depolarizing drive, fraction of nodes above −20 dB, path count, length. Cut-end node[0] values excluded |
| `end_drive.csv` | Per path × config × polarity × diameter: drive at node[0] as a cut end and as a fibre bending into the cord, best interior drive, end-drive ratio R |
| `start_regions_D15.png` | Where NEURON spikes start (15 µm fibres), share per region |
| `propagation_classes.png` / `.csv` | Per NEURON fibre: start node and region, direction of the spike front (sensory: toward the cord = orthodromic; motor: toward the periphery = orthodromic), REZ-initiated category (start at node[0], presumed to enter the cord), one-sided block flags, threshold, R |

**Drive:** f = (V[n−1] − 2V[n] + V[n+1]) / Δx² from the EMLF potential at the
fibre's node positions (Δx = 1.087 / 1.480 / 1.759 mm for 10 / 15 / 20 µm), no
smoothing, normalized to 100 mA; f > 0 depolarizes. Reversed = sign flip.
Checked: 1/max(f) reproduces NEURON's lowest soleus threshold ratios between
configurations within ~10% (Normal polarity).

**Not smoothed like the animations (chosen deliberately):** the animations'
dE/ds projections smooth E∥ with a 5 mm Savitzky-Golay filter. A render-style
version of this heatmap changes region medians by at most ~12% (same config
ranking) but cuts short, sharp peaks, mainly along the thoracic branches (single
peaks down to ~0.4×), which fibres with ~1.5 mm node spacing do respond to. So
the heatmap keeps the unsmoothed node-spacing values; expect it to read slightly
higher than the animation colour bar in places.

**Caveats:** the NEURON runs end at 6.01 ms, so spike direction is read from the
spike front over the first ~26 cm; block detection (front stopping > 0.3 ms
before the end of the run) is a first version.

**Results used (2026-12-11):** tangent-tensor (point cloud) EMLF and NEURON results for all nine
configurations and both polarities. All values are for 100 mA **peak**.
