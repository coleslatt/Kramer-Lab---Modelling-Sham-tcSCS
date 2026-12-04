# ============================================================
# CURRENT-CONTROLLED PROJECTION + HOTSPOT SLIDER (self-contained)
#
# Running this cell defines every helper the slider needs and
# then displays the slider (see SLIDER SETTINGS at the bottom).
#
# One physical current (mA) drives both displays:
#
#     projection scale = current_mA / 100      (scale 1.0 = 100 mA)
#     hotspot visible  if MeanThreshold <= current_mA
#
# Scale above 1.0 is allowed (500 mA -> 5.0). Negative values are not.
#
# Requires, already present in the document:
#     DEDSPROJ::<projection sim>::SURFACE::SCALE / ::VIEWER
#     DEDSPROJ::<projection sim>::TRAJECTORIES::SCALE / ::VIEWER
#     hotspot spheres named like
#         "DV-U Hotspot D15 001 MeanThreshold=20.91mA N=91"
#
# Note: other cells (e.g. "Create Surface Projections (New)" and
# the "OPTIMIZED PROJECTION ANIMATION" cell) define functions with
# the same names. If you run one of those AFTER this cell, its
# versions replace these. Re-run this cell to restore them.
# ============================================================

import re
import sys

import XCore
import XCoreUI
import s4l_v1.document as document
import s4l_v1.model as model


# ------------------------------------------------------------
# REVERSED-POLARITY CONFIGS
# A reversed config ("DM-C - Reversed") uses the SAME EMLF field as
# its original config - only the sign flips. The projection shows
# |dE_parallel/ds|, which is unchanged by a sign flip, so it is taken
# from the original config's anisotropic simulation. The NEURON
# simulation, titration CSV and hotspot spheres stay those of the
# reversed config.
# ------------------------------------------------------------
_REVERSED_SUFFIX_RE = re.compile(r"[\s_\-]*reversed\s*$", re.IGNORECASE)


def em_base_config(config):
    """'DM-C - Reversed' -> 'DM-C'; any other config is returned unchanged."""
    base = _REVERSED_SUFFIX_RE.sub("", str(config)).strip()
    return base or str(config)


def default_projection_name(config):
    """Anisotropic EM simulation (and DEDSPROJ prefix) used for a config's projection."""
    return f"{em_base_config(config)} - Anisotropic Conductivity"


# Physical current represented by projection scale = 1.0.
# Only change this if the DEDSPROJ base field is regenerated at a
# different reference current.
PROJECTION_REFERENCE_CURRENT_MA = 100.0


# ============================================================
# GENERAL HELPERS
# ============================================================

def refresh_gui():
    """Pump pending Windows GUI messages."""
    if sys.platform == "win32":
        import win32gui
        win32gui.PumpWaitingMessages()


def find_algorithm_exact(name, required=False):
    """Find an Analysis algorithm by exact Name (or Description)."""
    algorithms = list(document.AllAlgorithms)

    matches = [
        alg for alg in algorithms
        if str(getattr(alg, "Name", "")) == name
    ]

    if not matches:
        matches = [
            alg for alg in algorithms
            if str(getattr(alg, "Description", "")) == name
        ]

    if len(matches) > 1:
        raise RuntimeError(
            f"More than one Analysis algorithm matches:\n{name}"
        )

    if matches:
        return matches[0]

    if required:
        raise RuntimeError(
            f"Required Analysis algorithm not found:\n{name}"
        )

    return None


# ============================================================
# HOTSPOT HELPERS
# ============================================================

HOTSPOT_NAME_PATTERN = re.compile(
    r"^(?P<config>.+?) "
    r"Hotspot D(?P<diameter>\d+) "
    r"(?P<index>\d+) "
    r"MeanThreshold=(?P<threshold>[0-9.]+)mA "
    r"N=(?P<count>\d+)$"
)


def parse_hotspot_name(name):
    """Parse 'DV-U Hotspot D15 001 MeanThreshold=20.91mA N=91'."""
    match = HOTSPOT_NAME_PATTERN.match(name)

    if match is None:
        return None

    data = match.groupdict()

    return {
        "config": data["config"],
        "diameter_um": int(data["diameter"]),
        "index": int(data["index"]),
        "mean_threshold_mA": float(data["threshold"]),
        "count": int(data["count"]),
    }


def get_hotspot_spheres(sim_name, diameter_um=None):
    """Return [(entity, metadata), ...] for matching hotspot spheres."""
    hotspots = []

    for ent in model.AllEntities():
        metadata = parse_hotspot_name(getattr(ent, "Name", ""))

        if metadata is None:
            continue

        if metadata["config"] != sim_name:
            continue

        if (
            diameter_um is not None
            and metadata["diameter_um"] != int(diameter_um)
        ):
            continue

        hotspots.append((ent, metadata))

    return hotspots


def set_hotspot_visibility(
    sim_name,
    current_mA,
    diameter_um=None,
    verbose=True,
):
    """Show hotspots whose mean threshold <= current_mA; hide the rest."""
    current_mA = float(current_mA)

    hotspots = get_hotspot_spheres(sim_name, diameter_um)

    shown = 0
    hidden = 0

    for sphere, metadata in hotspots:
        active = metadata["mean_threshold_mA"] <= current_mA
        sphere.Visible = active

        if active:
            shown += 1
        else:
            hidden += 1

    if verbose:
        print(f"{sim_name}: current = {current_mA:.2f} mA")
        if diameter_um is not None:
            print(f"Diameter = {int(diameter_um)} um")
        print(f"Visible hotspots: {shown}")
        print(f"Hidden hotspots: {hidden}")

    return {
        "shown": shown,
        "hidden": hidden,
        "total": shown + hidden,
    }


# ============================================================
# ANALYSIS TREE + PROJECTION CACHE
#
# The 3-D view only redraws a changed SurfaceViewer on a real
# Analysis-tree selection CHANGE. Re-assigning the item that is
# already selected does nothing, so we step through the parent
# first when needed.
#
# Algorithms and TreeItems are looked up once per projection
# simulation and cached. Re-running this cell clears the cache.
# ============================================================

_PROJECTION_ANIMATION_CACHE = {}


def get_analysis_tree():
    """Return Sim4Life's Analysis TreeView."""
    ui_app = XCoreUI.GetUIApp()

    if ui_app is None:
        raise RuntimeError("Could not access Sim4Life UI application.")

    return ui_app.MainFrame.Explorer.explorer.content.PostProTree.tree


def build_analysis_tree_index(tree):
    """
    Build {Analysis algorithm name: TreeItem}.

    kEditDataRole holds the exact Analysis algorithm name
    (TreeItem.Name does not).
    """
    index = {}

    root = tree.Root
    if callable(root):
        root = root()

    def visit(item):
        try:
            data_index = tree.FindDataIndex(item)
            variant = data_index.Data(int(XCore.kEditDataRole.value))
            name = variant.ToString()
            if name:
                index[name] = item
        except Exception:
            pass

        try:
            children = item.Children
        except Exception:
            children = []

        for child in children:
            visit(child)

    visit(root)

    return index


def prepare_projection_animation(simulation_name, rebuild_cache=False):
    """
    Resolve and cache multipliers, viewers and TreeItems for one
    projection simulation, e.g. "DV-U - Anisotropic Conductivity".

    Use rebuild_cache=True after rebuilding the Analysis pipeline.
    """
    if (
        not rebuild_cache
        and simulation_name in _PROJECTION_ANIMATION_CACHE
    ):
        return _PROJECTION_ANIMATION_CACHE[simulation_name]

    ui_app = XCoreUI.GetUIApp()

    if ui_app is None:
        raise RuntimeError("Could not access Sim4Life UI application.")

    main_frame = ui_app.MainFrame
    tree = get_analysis_tree()

    prefix = f"DEDSPROJ::{simulation_name}"

    surface_multiplier_name = f"{prefix}::SURFACE::SCALE"
    trajectory_multiplier_name = f"{prefix}::TRAJECTORIES::SCALE"
    surface_viewer_name = f"{prefix}::SURFACE::VIEWER"
    trajectory_viewer_name = f"{prefix}::TRAJECTORIES::VIEWER"

    surface_multiplier = find_algorithm_exact(
        surface_multiplier_name, required=True
    )
    trajectory_multiplier = find_algorithm_exact(
        trajectory_multiplier_name, required=True
    )
    surface_viewer = find_algorithm_exact(
        surface_viewer_name, required=True
    )
    trajectory_viewer = find_algorithm_exact(
        trajectory_viewer_name, required=True
    )

    tree_index = build_analysis_tree_index(tree)

    surface_item = tree_index.get(surface_viewer_name)
    trajectory_item = tree_index.get(trajectory_viewer_name)

    if surface_item is None:
        raise RuntimeError(
            f"Could not find Analysis TreeItem:\n{surface_viewer_name}"
        )

    if trajectory_item is None:
        raise RuntimeError(
            f"Could not find Analysis TreeItem:\n{trajectory_viewer_name}"
        )

    try:
        surface_parent = surface_item.Parent
    except Exception:
        surface_parent = None

    try:
        trajectory_parent = trajectory_item.Parent
    except Exception:
        trajectory_parent = None

    context = {
        "simulation_name": simulation_name,
        "main_frame": main_frame,
        "tree": tree,
        "surface_multiplier": surface_multiplier,
        "trajectory_multiplier": trajectory_multiplier,
        "surface_viewer": surface_viewer,
        "trajectory_viewer": trajectory_viewer,
        "surface_item": surface_item,
        "trajectory_item": trajectory_item,
        "surface_parent": surface_parent,
        "trajectory_parent": trajectory_parent,
        "last_scale": None,
    }

    _PROJECTION_ANIMATION_CACHE[simulation_name] = context

    print(f"Projection animation cache prepared for:\n  {simulation_name}")

    return context


def clear_projection_animation_cache(simulation_name=None):
    """Clear cached Analysis/UI objects (all, or one simulation)."""
    if simulation_name is None:
        _PROJECTION_ANIMATION_CACHE.clear()
        print("Projection animation cache cleared.")
        return

    _PROJECTION_ANIMATION_CACHE.pop(simulation_name, None)
    print(f"Projection animation cache cleared for:\n  {simulation_name}")


def _select_tree_item_fast(tree, item, parent=None):
    """
    Select a TreeItem, guaranteeing a real selection change.

    If it is already selected, select its parent (or nothing) first.
    """
    already_selected = False

    try:
        selection = tree.Selection
        if selection:
            # Compare stable internal TreeItem names.
            already_selected = selection[0].Name == item.Name
    except Exception:
        pass

    if already_selected:
        if parent is not None:
            tree.Selection = [parent]
        else:
            tree.Selection = []

    tree.Selection = [item]


# ============================================================
# PROJECTION SCALE
# ============================================================

def _set_projection_scale_fast(context, scale, force=False):
    """Update both projection multipliers and force a viewer redraw."""
    scale = float(scale)

    if scale < 0.0:
        raise ValueError("scale must be >= 0.")

    # Skip redundant update.
    if (
        not force
        and context["last_scale"] is not None
        and scale == context["last_scale"]
    ):
        return

    surface_multiplier = context["surface_multiplier"]
    trajectory_multiplier = context["trajectory_multiplier"]

    surface_multiplier.Factor = scale
    trajectory_multiplier.Factor = scale

    surface_multiplier.UpdateAttributes()
    trajectory_multiplier.UpdateAttributes()

    surface_multiplier.UpdateAll()
    trajectory_multiplier.UpdateAll()

    context["surface_viewer"].UpdateAll()
    context["trajectory_viewer"].UpdateAll()

    # Selection-change refresh. Surface first, trajectory last, so
    # the next update's surface selection is already a real change.
    tree = context["tree"]

    _select_tree_item_fast(
        tree=tree,
        item=context["surface_item"],
        parent=context["surface_parent"],
    )

    _select_tree_item_fast(
        tree=tree,
        item=context["trajectory_item"],
        parent=context["trajectory_parent"],
    )

    context["main_frame"].UpdateView()

    context["last_scale"] = scale


def set_projection_scale(simulation_name, scale, force=False):
    """
    Set projected dE/ds amplitude by dimensionless scale (>= 0).

    For physical current control, prefer set_stimulation_current().
    """
    scale = float(scale)

    if scale < 0.0:
        raise ValueError("scale must be >= 0.")

    context = prepare_projection_animation(simulation_name)

    _set_projection_scale_fast(context=context, scale=scale, force=force)


def current_to_projection_scale(
    current_mA,
    reference_current_mA=PROJECTION_REFERENCE_CURRENT_MA,
):
    """scale = current_mA / reference_current_mA (default 100 mA)."""
    current_mA = float(current_mA)
    reference_current_mA = float(reference_current_mA)

    if current_mA < 0:
        raise ValueError("current_mA must be >= 0.")

    if reference_current_mA <= 0:
        raise ValueError("reference_current_mA must be > 0.")

    return current_mA / reference_current_mA


# ============================================================
# UNIFIED PHYSICAL-CURRENT CONTROLLER
# ============================================================

def set_stimulation_current(
    sim_name,
    current_mA,
    diameter_um=None,
    control_projection=True,
    control_hotspots=True,
    projection_simulation_name=None,
    reference_current_mA=PROJECTION_REFERENCE_CURRENT_MA,
    verbose=True,
):
    """
    Set the displayed stimulation current (mA).

    sim_name:
        Hotspot/configuration name, e.g. "DV-U".
    diameter_um:
        10 / 15 / 20, or None for all hotspot diameters.
    control_projection / control_hotspots:
        Which displays to update. At least one must be True.
    projection_simulation_name:
        Exact projection name. Defaults to
        f"{sim_name} - Anisotropic Conductivity".

    Returns a dict with current_mA, projection_scale and the
    hotspot result.
    """
    current_mA = float(current_mA)

    if current_mA < 0:
        raise ValueError("current_mA must be >= 0.")

    if not (control_projection or control_hotspots):
        raise ValueError(
            "At least one of control_projection or "
            "control_hotspots must be True."
        )

    if projection_simulation_name is None:
        projection_simulation_name = (
            default_projection_name(sim_name)
        )

    projection_scale = current_to_projection_scale(
        current_mA=current_mA,
        reference_current_mA=reference_current_mA,
    )

    # Hotspots first, so the projection's tree-selection refresh
    # also redraws the new hotspot visibility.
    hotspot_result = None

    if control_hotspots:
        hotspot_result = set_hotspot_visibility(
            sim_name=sim_name,
            current_mA=current_mA,
            diameter_um=diameter_um,
            verbose=False,
        )

    if control_projection:
        set_projection_scale(
            simulation_name=projection_simulation_name,
            scale=projection_scale,
        )

    elif control_hotspots:
        # Hotspot-only: no projection refresh happened above.
        try:
            refresh_gui()
        except Exception:
            pass

    if verbose:
        print(f"{sim_name} | {current_mA:.1f} mA")

        if control_projection:
            print(f"Projection scale: {projection_scale:.3f}")

        if control_hotspots and hotspot_result is not None:
            diameter_text = (
                f"{diameter_um} um"
                if diameter_um is not None
                else "all diameters"
            )
            print(
                f"Hotspots ({diameter_text}): "
                f"{hotspot_result['shown']} / "
                f"{hotspot_result['total']} active"
            )

    return {
        "current_mA": current_mA,
        "projection_scale": projection_scale,
        "hotspots": hotspot_result,
        "control_projection": bool(control_projection),
        "control_hotspots": bool(control_hotspots),
    }


# ============================================================
# CURRENT SLIDER
# ============================================================

def create_hotspot_current_slider(
    sim_name,
    diameter_um=None,
    min_current_mA=0.0,
    max_current_mA=500.0,
    initial_current_mA=0.0,
    step_mA=1.0,
    continuous_update=True,
    control_projection=True,
    control_hotspots=True,
    projection_simulation_name=None,
    reference_current_mA=PROJECTION_REFERENCE_CURRENT_MA,
):
    """
    Display a Jupyter slider in physical current (mA).

    Each value change calls set_stimulation_current(), so the
    same current drives the projection scale and hotspot
    recruitment. If dragging feels slow, use
    continuous_update=False (updates on release).
    """
    try:
        import ipywidgets as widgets
        from IPython.display import display
    except ImportError:
        raise ImportError(
            "ipywidgets is required for the current slider. "
            "Install it in the active Sim4Life Python/Jupyter "
            "environment with:\n"
            "%pip install ipywidgets"
        )

    if not (control_projection or control_hotspots):
        raise ValueError(
            "At least one of control_projection or "
            "control_hotspots must be True."
        )

    if projection_simulation_name is None:
        projection_simulation_name = (
            default_projection_name(sim_name)
        )

    # Resolve algorithms/TreeItems once, not on every callback.
    if control_projection:
        prepare_projection_animation(projection_simulation_name)

    slider = widgets.FloatSlider(
        value=float(initial_current_mA),
        min=float(min_current_mA),
        max=float(max_current_mA),
        step=float(step_mA),
        description="Current (mA):",
        readout=True,
        readout_format=".1f",
        continuous_update=bool(continuous_update),
        orientation="horizontal",
        layout=widgets.Layout(width="700px"),
        style={"description_width": "100px"},
    )

    output = widgets.Output()

    def apply_current(current_mA):
        return set_stimulation_current(
            sim_name=sim_name,
            current_mA=current_mA,
            diameter_um=diameter_um,
            control_projection=control_projection,
            control_hotspots=control_hotspots,
            projection_simulation_name=projection_simulation_name,
            reference_current_mA=reference_current_mA,
            verbose=False,
        )

    def display_status(result):
        parts = [sim_name, f"{result['current_mA']:.1f} mA"]

        if control_projection:
            parts.append(f"field scale={result['projection_scale']:.3f}")

        hotspot_result = result["hotspots"]

        if control_hotspots and hotspot_result is not None:
            diameter_text = (
                f"{diameter_um} um"
                if diameter_um is not None
                else "all diameters"
            )
            parts.append(
                f"{diameter_text}: "
                f"{hotspot_result['shown']} / "
                f"{hotspot_result['total']} hotspots active"
            )

        with output:
            output.clear_output(wait=True)
            print(" | ".join(parts))

    def update_current(change):
        if change["name"] != "value":
            return
        display_status(apply_current(float(change["new"])))

    slider.observe(update_current, names="value")

    # Apply the initial current immediately.
    display_status(apply_current(float(initial_current_mA)))

    display(widgets.VBox([slider, output]))

    # Keep the settings on the widget for later reference.
    slider.sim_name = sim_name
    slider.diameter_um = diameter_um
    slider.projection_simulation_name = projection_simulation_name
    slider.reference_current_mA = reference_current_mA
    slider.control_projection = control_projection
    slider.control_hotspots = control_hotspots

    return slider


def set_current_slider_value(slider, current_mA):
    """Move an existing slider programmatically (fires its callback)."""
    current_mA = float(current_mA)

    if current_mA < slider.min:
        raise ValueError(
            f"current_mA ({current_mA}) is below "
            f"slider minimum ({slider.min})."
        )

    if current_mA > slider.max:
        raise ValueError(
            f"current_mA ({current_mA}) is above "
            f"slider maximum ({slider.max})."
        )

    slider.value = current_mA


# ============================================================
# SLIDER USAGE (not run on import - call it from a notebook cell):
#
# slider = create_hotspot_current_slider(
#     sim_name="DV-U",
#     diameter_um=15,
#     min_current_mA=0,
#     max_current_mA=500,
#     initial_current_mA=0,
#     step_mA=1,
#     continuous_update=True,
#     control_projection=True,
#     control_hotspots=True,
#     projection_simulation_name="DV-U - Anisotropic Conductivity",
# )
# ============================================================
