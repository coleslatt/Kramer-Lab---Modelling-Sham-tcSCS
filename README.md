# Modelling transcutaneous spinal cord stimulation (tSCS) electrode montages

Computational models of transcutaneous spinal cord stimulation in Sim4Life 9.6
(ZMT Zurich MedTech) on the IT'IS Virtual Population model **Jeduk** (posable).
Each electrode configuration has an electro-quasistatic (EMLF) field simulation
with anisotropic white-matter/nerve conductivity, current-normalized to 100 mA,
and a NEURON titration of MRG fibres (soleus and femoral pathways, T7–L2 dorsal
and ventral roots; 10/15/20 µm). Results are compared with soleus posterior
root-muscle reflex thresholds from Thatcher et al. 2025.

## Electrode configurations

| Code | Cathode | Anode(s) |
|---|---|---|
| DV-U | midline (T11/T12) | umbilicus L + R |
| DV-PU | paraspinal L + R | umbilicus L + R |
| DV-I | midline | iliac crests L + R |
| DV-PI | paraspinal L + R | iliac crests L + R |
| DM-C | midline | 5 cm caudal, midline |
| DM-R | midline | 5 cm rostral, midline |
| DO-I | 10 cm lateral L + R | iliac crests L + R |
| DO-C | 10 cm lateral L + R | caudal midline |
| DH-C | 10 cm lateral L + R | midline (T11/T12) |

"`<config> - Reversed`" = the same electrodes with the polarity reversed.

## What is in this repository

```
.
├── README.md                      this file
├── LICENSE                        MIT
├── Code/
│   ├── SIM4LIFE_Guide_Notebook.ipynb   main notebook: model setup, EMLF + NEURON
│   │                                    simulations, extraction, analysis, figures,
│   │                                    visualization (run inside Sim4Life's JupyterLab)
│   ├── Functions/                 analysis + visualization modules used by the notebook
│   │   ├── titration_extractor.py      titration sensor/evaluator extraction, spike sites
│   │   ├── hotspot_marking.py          threshold-coded hotspot spheres at spike sites
│   │   ├── surface_projection.py       dE∥/ds projection onto nerves and surfaces
│   │   ├── current_slider.py           stimulation-current control of the projections
│   │   ├── animation_capture.py        render engine (cameras, scenes, frames)
│   │   ├── animation_stitch.py         MP4 / GIF / interactive HTML from frames
│   │   ├── view_tester.py              view and stage checks before rendering
│   │   ├── run_visualization.py        per-configuration visualization pipeline
│   │   ├── batch_render.py             unattended multi-configuration renders
│   │   ├── spike_site_classifier.py    anatomical classification of spike sites
│   │   ├── drg_locator.py              dorsal root ganglion localization along fibres
│   │   ├── nerve_region_analysis.py    activating function by nerve region, spike
│   │   │                               direction (offline, from result files)
│   │   └── tools/                      offline builders (interactive pages, figures)
│   └── modules/                   model / simulation setup modules (entities,
│                                    materials, boundaries and voxels, point sensors)
├── Data/
│   ├── <config>/                  per configuration (and "<config> - Reversed"):
│   │   ├── Titration - <config> <date>.csv        NEURON activation thresholds per fibre
│   │   ├── <config>_spike_locations.csv           spike-initiation node / distance per fibre
│   │   └── <config>_activating_function_15um.csv  activating function along every fibre
│   ├── Activating_Function_README.md       columns and method of the activating-function CSVs
│   ├── Current Normalization Data.csv      100 mA normalization factor per configuration
│   ├── MRG_Fiber_Geometry.csv              MRG fibre geometry used (Sim4Life)
│   ├── fiber_max_nodes.csv                 node count per NEURON fibre
│   ├── Spike_Site_Summary.csv              spike-site classification summary
│   └── fiber_selection_mask_functions.py   fibre selection helpers
├── Figures/
│   ├── Region_Analysis/           activating function by nerve region, spike start
│   │                               regions and direction (see its README)
│   ├── Spike_Site/                spike-initiation site charts (+ script)
│   ├── Threshold_Boxplots/        activation thresholds per fibre group (anisotropic)
│   ├── fibre_recruitment_location_and_mean_activation_threshold_figures/
│   └── fibre_recruitment_interactive.html
└── Animations/
    ├── <config>/
    │   ├── <config>_depol_polarity_interactive.html          current slider, Normal/Reversed
    │   │                                                      polarity (Git LFS)
    │   ├── <config>_depol_polarity_interactive_compact.html  smaller copy of the same
    │   └── <CONFIG> - master_..._vs_....mp4                  |dE∥/ds| animation 0→500 mA,
    │                                                          back and front views
    └── ...
```

Large interactive pages are stored with **Git LFS**; install Git LFS before cloning
to get them (otherwise the files are small pointer stubs).

## Running the code

The notebook runs inside Sim4Life 9.6's JupyterLab with the Sim4Life project
open. `Code/` is the working folder: the notebook imports `modules.*` and
`Functions.*` from it, and its "VISUALIZATION STARTUP" cell adds `Functions/` to
the import path. Some cells still contain absolute paths from the original
machine; these are being changed to paths relative to the repository.

The Sim4Life project file itself, the anatomy model and its meshes are not
included (licence; see below).

## Anatomical model and citation

The Jeduk model is part of the IT'IS Foundation Virtual Population and is used
under its licence: no model files, meshes or anatomy geometry are distributed
here. Please cite the Virtual Population:

- Gosselin M-C et al. (2014). Development of a new generation of high-resolution
  anatomical models for medical device evaluation: the Virtual Population 3.0.
  *Physics in Medicine & Biology* 59(18):5287.
- IT'IS Foundation, Jeduk model (ViP). *TODO: add the model DOI.*

Experimental comparison data: Thatcher KL et al. (2025). Optimizing
transcutaneous spinal stimulation: excitability of evoked spinal reflexes is
dependent on electrode montage. *Journal of NeuroEngineering and
Rehabilitation* 22:2. https://doi.org/10.1186/s12984-024-01524-5
