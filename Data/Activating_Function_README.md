# Activating function along every fibre (`<config>_activating_function_15um.csv`)

One CSV per electrode configuration (DV-I, DV-U, DV-PU, DV-PI, DM-R, DM-C,
DO-I, DO-C, DH-C), in `Data/<config>/`. Generated 2026-12-02 (DO-I, DO-C, DH-C
added 2026-12-03) offline from the anisotropic EMLF results
(`<config> - Anisotropic Conductivity`) with `Functions/nerve_region_analysis.py`
(`node_profiles`, diameter 15 um). Same 263 nerve paths as the dE/ds projections
in the animations.

## Columns

| Column | Meaning |
|---|---|
| `fibre` | Path name; matches the `NeuronName` prefix (before ` [`) in the titration and spike-location CSVs |
| `node` | Node index; node 0 = the end nearest the spinal cord (root entry zone, same as NEURON's node[0]) |
| `node_type` | `end_node0_REZ`, `interior` or `end_distal` |
| `distance_mm` | Distance along the fibre from node 0 (mm) |
| `x_mm, y_mm, z_mm` | Node position in the Sim4Life model frame (mm) |
| `activating_function_V_per_m2_per_mA` | f = d2V/ds2 = -dE_parallel/ds, per mA of stimulation current, **signed** |
| `dEpar_ds_V_per_m2_per_mA` | dE_parallel/ds per mA (= -f), signed |
| `depolarizing_V_per_m2_per_mA` | max(f, 0): the depolarizing component only; 0 where the node is hyperpolarized |

## Sign convention: which sign depolarizes

- **f > 0 (equivalently dE_parallel/ds < 0) depolarizes**; f < 0 hyperpolarizes.
- The sign does not depend on which way the fibre is traversed: reversing s flips
  both E_parallel (= -dV/ds) and ds, so dE_parallel/ds = -d2V/ds2 is unchanged.
- Values are for **Normal polarity**. For the Reversed configuration, negate
  `activating_function` / `dEpar_ds` (the project implements Reversed as an exact
  sign flip of the source); the depolarizing component then becomes max(-f, 0).

## How the values are computed (no smoothing)

- V = EMLF electric potential (real part), trilinearly interpolated from the
  voxel grid at each node, scaled by the configuration's current-normalization
  factor (`Data/Current Normalization Data.csv`, gives 100 mA), then divided by
  100 to give per mA. Everything is linear in current: multiply by the current in mA.
- **Updated 2026-12-08 (Issues Log, Issue 5):** values are per mA of **peak** current (1 ms
  rectangular pulse). The files first written used the old normalization (100 mA "RMS" =
  141.4 mA peak), which overstated every value by sqrt(2); all three columns were divided by
  sqrt(2). The normalization factors in `Current Normalization Data.csv` were divided by sqrt(2) too.
- Nodes are spaced at the 15 um MRG internode length, dx = 1.480 mm (measured
  from the NEURON spike locations; matches Sim4Life's 1480.31 um).
- Interior nodes: discrete cable form f_n = (V[n-1] - 2 V[n] + V[n+1]) / dx^2.
- End nodes (cut/sealed fibre ends, as in the NEURON model):
  f_0 = (V[1] - V[0]) / dx^2 at node 0 and f_N = (V[N-1] - V[N]) / dx^2 at the
  distal end. These are typically several times larger than interior values,
  which is why many spikes start at node 0.
- No Savitzky-Golay or Gaussian smoothing (unlike the animation projections,
  which use 5 mm SG smoothing of E_parallel).
- Check (2026-12-01): 1/max(f) per configuration reproduces NEURON's lowest
  soleus threshold ratios across configurations within about 10%.

## Caveats

- 15 um node spacing only; 10 and 20 um fibres would sample at 1.087 and 1.759 mm.
- Interpolation on the ~mm voxel grid gives some node-to-node noise near tissue
  boundaries; values are what the discrete fibre "sees", not a smoothed field.
