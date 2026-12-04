# ============================================================
# UNIFIED dE_parallel/ds PROJECTION PIPELINE
#
# Creates/reuses:
#   1. E-field configuration multiplier
#   2. One projection onto Grid_filter_nerves
#   3. One projection onto selected nerve trajectories
#   4. One animation multiplier per displayed layer
#   5. Two SurfaceViewers total
#
# Configuration normalization:
#
# Voltage Multiplier - <simulation>
#          |
#          | copy Factor
#          v
# E-field Multiplier - <simulation>
#          |
#          v
# E_parallel -> smoothing -> |dE_parallel/ds|
#          |
#          +----> Surface projection
#          |
#          +----> Trajectory projection
#
# Each displayed layer then has:
#
# Base field
#   -> animation multiplier (0...1)
#   -> viewer
#
# Temporary per-trajectory algorithms are NOT added to
# document.AllAlgorithms.
# ============================================================

import gc
import numpy as np
from scipy.signal import savgol_filter
from scipy.spatial import cKDTree

import s4l_v1.analysis as analysis
import s4l_v1.document as document
import s4l_v1.model as model
import s4l_v1.units as units
from s4l_v1 import Unit


# ============================================================
# DEFAULT DISPLAY SETTINGS
# ============================================================

import sys

DEFAULT_SCALAR_RANGE_DB = (-40.0, 0.0)
DEFAULT_DECIBEL_REFERENCE = 10000.0
DEFAULT_DECIBEL_SCALE = 20.0
DEFAULT_TRAJECTORY_LINE_RADIUS = 0.5

def refresh_gui():
    if sys.platform == "win32":
        import win32gui
        win32gui.PumpWaitingMessages()


# ============================================================
# ALGORITHM LOOKUP
# ============================================================

def find_algorithm_exact(name, required=False):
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
# CONFIGURATION E-FIELD MULTIPLIER
#
# Reads:
#   Voltage Multiplier - <simulation>
#
# Creates/reuses:
#   E-field Multiplier - <simulation>
# ============================================================

def get_or_create_e_field_multiplier(simulation_name, raw_E_output):

    voltage_name = (
        f"Voltage Multiplier - {simulation_name}"
    )

    voltage_multiplier = find_algorithm_exact(
        voltage_name,
        required=True
    )

    if not hasattr(voltage_multiplier, "Factor"):
        raise RuntimeError(
            f"{voltage_name} does not expose a Factor property."
        )

    factor = float(voltage_multiplier.Factor)

    e_name = (
        f"E-field Multiplier - {simulation_name}"
    )

    e_multiplier = find_algorithm_exact(
        e_name,
        required=False
    )

    if e_multiplier is None:
        e_multiplier = analysis.core.Multiplier(
            inputs=[raw_E_output]
        )

        e_multiplier.Name = e_name
        e_multiplier.Factor = factor
        e_multiplier.UpdateAttributes()

        document.AllAlgorithms.Add(
            e_multiplier
        )

        print(
            f"Created: {e_name}"
        )

    else:
        if not hasattr(e_multiplier, "Factor"):
            raise RuntimeError(
                f"{e_name} exists but does not appear "
                f"to be a Multiplier."
            )

        e_multiplier.Factor = factor
        e_multiplier.UpdateAttributes()

        print(
            f"Reusing: {e_name}"
        )

    try:
        e_multiplier.UpdateAll()
    except Exception:
        pass

    try:
        output = e_multiplier.Outputs[
            "EM E(x,y,z,f0)"
        ]
    except Exception:
        output = e_multiplier.Outputs[0]

    print(
        f"Configuration factor: {factor}"
    )

    return {
        "voltage_multiplier": voltage_multiplier,
        "e_multiplier": e_multiplier,
        "factor": factor,
        "output": output,
    }


# ============================================================
# SMOOTHING
# ============================================================

def smooth_E_parallel(
    E_parallel,
    s,
    smoothing_length_m=0.005,
    polyorder=3
):
    E_parallel = np.asarray(E_parallel)

    if len(E_parallel) < 3:
        return E_parallel.copy()

    median_ds = np.median(
        np.diff(s)
    )

    if not np.isfinite(median_ds) or median_ds <= 0:
        raise ValueError(
            "Invalid trajectory sample spacing."
        )

    window_length = int(
        round(
            smoothing_length_m / median_ds
        )
    )

    if window_length % 2 == 0:
        window_length += 1

    minimum_window = polyorder + 2

    if minimum_window % 2 == 0:
        minimum_window += 1

    window_length = max(
        window_length,
        minimum_window
    )

    maximum_window = (
        len(E_parallel)
        if len(E_parallel) % 2 == 1
        else len(E_parallel) - 1
    )

    window_length = min(
        window_length,
        maximum_window
    )

    if window_length <= polyorder:
        return E_parallel.copy()

    if np.iscomplexobj(E_parallel):
        return (
            savgol_filter(
                np.real(E_parallel),
                window_length=window_length,
                polyorder=polyorder
            )
            +
            1j * savgol_filter(
                np.imag(E_parallel),
                window_length=window_length,
                polyorder=polyorder
            )
        )

    return savgol_filter(
        E_parallel,
        window_length=window_length,
        polyorder=polyorder
    )


# ============================================================
# FIELD SAMPLE COORDINATES
# ============================================================

def get_positions_from_field(field_output):

    calculator = analysis.field.FieldCalculator(
        inputs=[field_output]
    )

    calculator.Expression = (
        u"coordsX*iHat + coordsY*jHat + coordsZ*kHat"
    )

    calculator.UpdateAttributes()
    calculator.UpdateAll()

    return np.asarray(
        calculator.Outputs[0].Data.Field(0)
    ).reshape(-1, 3)


# ============================================================
# CREATE SCALAR FIELD
# ============================================================

def make_scalar_field(
    template_data,
    values,
    quantity_name="|dE_parallel/ds|"
):
    values = np.asarray(
        values,
        dtype=np.float64
    ).reshape(-1)

    field = analysis.core.DoubleFieldData()

    field.Grid = (
        template_data.Grid.Clone()
    )

    field.ValueLocation = (
        template_data.ValueLocation
    )

    field.NumberOfComponents = 1
    field.NumberOfSnapshots = 1

    field.Quantity.Name = (
        quantity_name
    )

    field.Quantity.Unit = Unit(
        "V/m^2"
    )

    field.SetField(
        0,
        values
    )

    if not field.Check():
        raise RuntimeError(
            f"Generated field failed validation: "
            f"{quantity_name}"
        )

    return field


# ============================================================
# CALCULATE ONE TRAJECTORY
# ============================================================

def calculate_trajectory_deds(
    trajectory_entity,
    E_source_output,
    centerline_max_edge_m,
    smoothing_length_m,
    smoothing_polyorder
):

    # Discretize trajectory
    line_filter = (
        analysis.core.ModelToGridFilter()
    )

    line_filter.Entity = (
        trajectory_entity
    )

    line_filter.MaximumEdgeLength = (
        centerline_max_edge_m,
        units.Meters
    )

    line_filter.UpdateAttributes()


    # Interpolate already-scaled E
    interpolator = (
        analysis.core.FieldInterpolationFilter(
            inputs=[
                E_source_output,
                line_filter.Outputs["Line"]
            ]
        )
    )

    interpolator.UpdateAttributes()
    interpolator.UpdateAll()

    E_output = (
        interpolator.Outputs[0]
    )

    E_data = (
        E_output.Data
    )

    E_vector = np.asarray(
        E_data.Field(0)
    )

    if E_vector.ndim == 1:

        if E_vector.size % 3 != 0:
            raise ValueError(
                f"{trajectory_entity.Name}: "
                f"E cannot be reshaped to Nx3."
            )

        E_vector = E_vector.reshape(
            -1,
            3
        )

    elif not (
        E_vector.ndim == 2
        and E_vector.shape[1] == 3
    ):
        raise ValueError(
            f"{trajectory_entity.Name}: "
            f"unexpected E shape "
            f"{E_vector.shape}"
        )
        
    E_magnitude = np.linalg.norm(E_vector,
                                axis=1)

    zero_like = (
        E_magnitude < 1e-12
    )

    zero_fraction = np.mean(
        zero_like
    )

    if zero_fraction > 0.001:
        print(
            f"WARNING: {trajectory_entity.Name}: "
            f"{100 * zero_fraction:.2f}% of E samples "
            f"are effectively zero."
        )


    # Coordinates
    positions = get_positions_from_field(
        E_output
    )

    if len(positions) != len(E_vector):
        raise ValueError(
            f"{trajectory_entity.Name}: "
            f"{len(positions)} positions vs "
            f"{len(E_vector)} E vectors."
        )


    # Arc length
    segment_lengths = np.linalg.norm(
        np.diff(
            positions,
            axis=0
        ),
        axis=1
    )

    if np.any(segment_lengths <= 0):
        raise ValueError(
            "Repeated points in "
            + trajectory_entity.Name
        )

    s = np.concatenate([
        [0.0],
        np.cumsum(segment_lengths)
    ])


    # Local tangent
    tangent = np.gradient(
        positions,
        s,
        axis=0
    )

    tangent_norm = np.linalg.norm(
        tangent,
        axis=1
    )

    if np.any(tangent_norm <= 0):
        raise ValueError(
            "Zero tangent in "
            + trajectory_entity.Name
        )

    tangent_unit = (
        tangent
        / tangent_norm[:, None]
    )


    # Longitudinal E
    E_parallel = np.sum(
        E_vector * tangent_unit,
        axis=1
    )


    # Smooth
    E_parallel_smoothed = (
        smooth_E_parallel(
            E_parallel,
            s,
            smoothing_length_m=(
                smoothing_length_m
            ),
            polyorder=(
                smoothing_polyorder
            )
        )
    )


    # Longitudinal derivative
    edge_order = (
        2
        if len(E_parallel_smoothed) >= 3
        else 1
    )

    dE_ds = np.gradient(
        E_parallel_smoothed,
        s,
        edge_order=edge_order
    )

    magnitude = np.abs(
        dE_ds
    )


    # Field directly on trajectory grid
    trajectory_field = (
        make_scalar_field(
            E_data,
            magnitude
        )
    )

    return {
        "positions": positions,
        "magnitude": magnitude,
        "field": trajectory_field,
    }


# ============================================================
# APPEND FIELDS
# ============================================================

def create_append_fields_filter(outputs):

    candidates = []

    for module in [
        analysis.core,
        analysis.field
    ]:

        for name in dir(module):

            if (
                "append" in name.lower()
                and "field" in name.lower()
            ):

                obj = getattr(
                    module,
                    name
                )

                if callable(obj):
                    candidates.append(obj)

    if not candidates:
        raise RuntimeError(
            "Could not locate Append Fields."
        )

    errors = []

    for append_class in candidates:

        try:

            try:
                append_filter = (
                    append_class(
                        inputs=outputs
                    )
                )

            except Exception:
                append_filter = (
                    append_class()
                )

                append_filter.Inputs.Resize(
                    len(outputs)
                )

                for idx, output in enumerate(
                    outputs
                ):
                    append_filter.Inputs[
                        idx
                    ].Connect(
                        output
                    )

            append_filter.UpdateAttributes()
            append_filter.UpdateAll()

            if len(
                append_filter.Outputs
            ) == 0:
                raise RuntimeError(
                    "Append Fields produced no output."
                )

            output = (
                append_filter.Outputs[0]
            )

            _ = output.Data

            return (
                append_filter,
                output
            )

        except Exception as exc:
            errors.append(
                str(exc)
            )

    raise RuntimeError(
        "Append Fields failed:\n"
        + "\n".join(errors)
    )


# ============================================================
# DETACH COMBINED TRAJECTORY FIELD
# ============================================================

def create_detached_trajectory_field(
    trajectory_fields
):

    temp_producers = []
    temp_outputs = []

    for idx, field_data in enumerate(
        trajectory_fields
    ):

        producer = (
            analysis.core.TrivialProducer()
        )

        producer.Description = (
            f"__TEMP_dEds_{idx:04d}"
        )

        producer.SetDataObject(
            field_data
        )

        temp_producers.append(
            producer
        )

        temp_outputs.append(
            producer.Outputs[0]
        )

    append_filter, append_output = (
        create_append_fields_filter(
            temp_outputs
        )
    )

    appended_data = (
        append_output.Data.Clone()
    )

    _ = appended_data

    del append_filter
    del temp_outputs
    del temp_producers

    gc.collect()

    return appended_data


# ============================================================
# SURFACE PROJECTION
# ============================================================

def create_surface_projection_field(
    surface_entity,
    E_source_output,
    all_trajectory_positions,
    all_trajectory_values,
    max_projection_distance_m
):

    surface_filter = (
        analysis.core.ModelToGridFilter()
    )

    surface_filter.Entity = (
        surface_entity
    )

    surface_filter.UpdateAttributes()


    # Establish exact target surface grid
    interpolator = (
        analysis.core.FieldInterpolationFilter(
            inputs=[
                E_source_output,
                surface_filter.Outputs["Surface"]
            ]
        )
    )

    interpolator.UpdateAttributes()
    interpolator.UpdateAll()

    reference_output = (
        interpolator.Outputs[0]
    )

    reference_data = (
        reference_output.Data
    )

    surface_positions = (
        get_positions_from_field(
            reference_output
        )
    )


    # Project nearest trajectory samples
    tree = cKDTree(
        all_trajectory_positions
    )

    distances, indices = tree.query(
        surface_positions,
        k=1
    )

    surface_values = (
        all_trajectory_values[
            indices
        ].astype(
            np.float64,
            copy=True
        )
    )

    surface_values[
        distances
        > max_projection_distance_m
    ] = np.nan


    surface_field = make_scalar_field(
        reference_data,
        surface_values
    )

    valid_mask = (
    distances
    <= max_projection_distance_m
    )

    valid_distances = (
        distances[valid_mask]
    )

    qc = {
        "mean_distance_mm":
            np.mean(valid_distances) * 1000,

        "p95_distance_mm":
            np.percentile(
                valid_distances,
                95
            ) * 1000,

        "max_distance_mm":
            np.max(valid_distances) * 1000,

        "masked_fraction":
            1.0 - np.mean(valid_mask),

        "total_surface_samples":
            len(distances),

        "displayed_surface_samples":
            np.sum(valid_mask),
    }

    return (
        surface_field,
        qc
    )


# ============================================================
# LINE-RADIUS HELPERS
#
# "Line Radius" (trajectory viewer, Visualization group in the GUI)
# is NOT a Python attribute of the viewer. It lives in the viewer's
# raw property tree (found 2026-11-24 by diffing the tree before and
# after a GUI change: v.raw[2][5], label "Line Radius"). The index can
# shift (the tree changes shape), so it is looked up by its GUI label.
# Everything here edits existing viewers in place - nothing is recreated.
# ============================================================

LINE_RADIUS_LABEL = "Line Radius"


def _raw_child(prop, i):
    for get in (lambda: prop[i], lambda: prop.GetChild(i), lambda: prop.Child(i)):
        try:
            return get()
        except Exception:
            pass
    return None


def _raw_label(prop):
    for attr in ("Description", "Name", "Label", "DisplayName"):
        try:
            s = getattr(prop, attr)
        except Exception:
            continue
        if isinstance(s, str) and s:
            return s
    return ""


def find_raw_property(group, label, max_depth=8):
    """First property under a raw property group whose GUI label is `label` (or None)."""
    if max_depth < 0:
        return None
    try:
        n = int(group.Size)
    except Exception:
        return None
    for i in range(n):
        child = _raw_child(group, i)
        if child is None:
            continue
        if _raw_label(child) == label:
            return child
        hit = find_raw_property(child, label, max_depth - 1)
        if hit is not None:
            return hit
    return None


def _line_radius_prop(viewer):
    prop = find_raw_property(viewer.raw, LINE_RADIUS_LABEL)
    if prop is None:
        raise RuntimeError(
            f"'{LINE_RADIUS_LABEL}' property not found on viewer '{viewer.Name}'. "
            "Is this a trajectories (line) viewer?"
        )
    return prop


def get_viewer_line_radius(viewer):
    """Current "Line Radius" of a trajectories viewer (float, GUI units)."""
    return float(_line_radius_prop(viewer).Value)


def set_viewer_line_radius(viewer, radius=DEFAULT_TRAJECTORY_LINE_RADIUS, verbose=True):
    """
    Set a trajectories viewer's "Line Radius" (GUI units), in place.
    Raises if the property can't be found or the value doesn't stick.
    Returns (old_radius, new_radius).
    """
    prop = _line_radius_prop(viewer)
    old = float(prop.Value)
    prop.Value = float(radius)
    try:
        viewer.UpdateAttributes()
        viewer.UpdateAll()
    except Exception:
        pass
    new = get_viewer_line_radius(viewer)
    if abs(new - float(radius)) > 1e-6:
        raise RuntimeError(f"Line Radius on '{viewer.Name}' is {new} after setting {radius}.")
    if verbose:
        print(f"Line radius: {viewer.Name}: {old:g} -> {new:g}")
    return old, new


def trajectory_viewer_name(simulation_name):
    """"DO-I - Anisotropic Conductivity" -> "DEDSPROJ::DO-I - Anisotropic Conductivity::TRAJECTORIES::VIEWER"."""
    return f"DEDSPROJ::{simulation_name}::TRAJECTORIES::VIEWER"


def ensure_trajectory_line_radius(simulation_name, radius=DEFAULT_TRAJECTORY_LINE_RADIUS, verbose=True):
    """
    Check the trajectories viewer of one projection (by its EM simulation
    name, e.g. "DO-I - Anisotropic Conductivity") and fix its Line Radius
    if it differs from `radius`. Edits the viewer in place.
    Returns (old, new); old == new means it was already right.
    """
    viewer = find_algorithm_exact(trajectory_viewer_name(simulation_name), required=True)
    old = get_viewer_line_radius(viewer)
    if abs(old - float(radius)) <= 1e-6:
        if verbose:
            print(f"Line radius OK: {viewer.Name} = {old:g}")
        return old, old
    return set_viewer_line_radius(viewer, radius, verbose=verbose)


def set_all_trajectory_line_radius(radius=DEFAULT_TRAJECTORY_LINE_RADIUS, verbose=True):
    """
    Set Line Radius on EVERY existing dE/ds trajectories viewer in the
    document ("DEDSPROJ::...::TRAJECTORIES::VIEWER"), in place.
    Returns {viewer name: (old, new) or "ERROR: ..."}.
    """
    results = {}
    for alg in document.AllAlgorithms:
        name = str(alg.Name)
        if not (name.startswith("DEDSPROJ::") and name.endswith("::TRAJECTORIES::VIEWER")):
            continue
        try:
            old = get_viewer_line_radius(alg)
            if abs(old - float(radius)) <= 1e-6:
                results[name] = (old, old)
            else:
                results[name] = set_viewer_line_radius(alg, radius, verbose=False)
        except Exception as e:
            results[name] = f"ERROR: {e}"
    if verbose:
        print(f"Trajectories viewers found: {len(results)}  (target Line Radius = {float(radius):g})")
        for name, r in sorted(results.items()):
            if isinstance(r, str):
                msg = r
            elif r[0] == r[1]:
                msg = f"{r[0]:g} (already set)"
            else:
                msg = f"{r[0]:g} -> {r[1]:g}"
            print(f"  {name}: {msg}")
    return results


# ============================================================
# VIEWER DISPLAY SETTINGS
#
# Can be called independently at any time.
# ============================================================

def set_projection_display_settings(
    simulation_name,
    scalar_range=(-40.0, 0.0),
    decibel_reference=10000.0,
    decibel_scale=20.0,
    trajectory_line_radius=DEFAULT_TRAJECTORY_LINE_RADIUS,
    show_surface_scalar_bar=True,
    show_trajectory_scalar_bar=False,
    verbose=True
):
    """
    Apply identical quantitative color scaling to both dE/ds
    viewers for one configuration.

    Defaults correspond to:
        Scalar range:       -40 ... 0 dB
        dB reference:       10000 V/m²
        dB scale factor:    20
        trajectory radius:  DEFAULT_TRAJECTORY_LINE_RADIUS (0.5)
    """

    viewer_names = {
        "surface": (
            f"DEDSPROJ::{simulation_name}"
            f"::SURFACE::VIEWER"
        ),

        "trajectories": (
            f"DEDSPROJ::{simulation_name}"
            f"::TRAJECTORIES::VIEWER"
        ),
    }

    viewers = {}

    for layer, name in viewer_names.items():

        viewer = find_algorithm_exact(
            name,
            required=True
        )

        viewers[layer] = viewer


        # --------------------------------------------
        # dB display
        # --------------------------------------------

        viewer.DecibelReference = float(
            decibel_reference
        )

        viewer.DecibelScale = float(
            decibel_scale
        )

        viewer.ScalarRange = (
            float(scalar_range[0]),
            float(scalar_range[1])
        )


        # --------------------------------------------
        # Scalar bar
        # --------------------------------------------

        if layer == "surface":

            try:
                viewer.Visualization.ScalarBarVisible = (
                    bool(
                        show_surface_scalar_bar
                    )
                )
            except Exception:
                pass

        else:

            try:
                viewer.Visualization.ScalarBarVisible = (
                    bool(
                        show_trajectory_scalar_bar
                    )
                )
            except Exception:
                pass


        # --------------------------------------------
        # Trajectory line radius
        # --------------------------------------------

        if (
            layer == "trajectories"
            and trajectory_line_radius
            is not None
        ):

            set_viewer_line_radius(
                viewer,
                radius=(
                    trajectory_line_radius
                ),
                verbose=verbose
            )


        viewer.UpdateAttributes()
        viewer.UpdateAll()


    if verbose:

        print("")
        print(
            f"Display settings applied to:"
        )
        print(
            f"  {simulation_name}"
        )
        print(
            f"  Scalar range: "
            f"{scalar_range[0]} to "
            f"{scalar_range[1]} dB"
        )
        print(
            f"  dB reference: "
            f"{decibel_reference} V/m²"
        )
        print(
            f"  dB scale factor: "
            f"{decibel_scale}"
        )

    return viewers


# ============================================================
# GET OR CREATE ONE PERSISTENT DISPLAY LAYER
#
# Reuses BASE, SCALE and VIEWER if they already exist.
# This prevents duplicates when rerunning the projection.
# ============================================================

def get_or_create_persistent_layer(
    field_data,
    simulation_name,
    layer_name,
    initial_scale=1.0
):

    base_name = (
        f"DEDSPROJ::{simulation_name}"
        f"::{layer_name}::BASE"
    )

    scale_name = (
        f"DEDSPROJ::{simulation_name}"
        f"::{layer_name}::SCALE"
    )

    viewer_name = (
        f"DEDSPROJ::{simulation_name}"
        f"::{layer_name}::VIEWER"
    )


    producer = find_algorithm_exact(
        base_name,
        required=False
    )

    multiplier = find_algorithm_exact(
        scale_name,
        required=False
    )

    viewer = find_algorithm_exact(
        viewer_name,
        required=False
    )


    # --------------------------------------------------------
    # If a partially-created layer exists, remove it and
    # rebuild cleanly.
    # --------------------------------------------------------

    existing = [
        producer is not None,
        multiplier is not None,
        viewer is not None,
    ]

    if any(existing) and not all(existing):

        for algorithm in [
            viewer,
            multiplier,
            producer
        ]:

            if algorithm is None:
                continue

            try:
                document.AllAlgorithms.Remove(
                    algorithm
                )
            except Exception:
                pass

        producer = None
        multiplier = None
        viewer = None


    # --------------------------------------------------------
    # Reuse complete existing layer
    # --------------------------------------------------------

    if producer is not None:

        if not hasattr(
            producer,
            "SetDataObject"
        ):
            raise RuntimeError(
                f"{base_name} exists but is not "
                f"a compatible TrivialProducer."
            )

        producer.SetDataObject(
            field_data
        )

        multiplier.Factor = float(
            initial_scale
        )

        multiplier.UpdateAttributes()
        multiplier.UpdateAll()

        viewer.UpdateAttributes()
        viewer.UpdateAll()

        print(
            f"Reused display layer: "
            f"{layer_name}"
        )

        return {
            "producer": producer,
            "multiplier": multiplier,
            "viewer": viewer,
        }


    # --------------------------------------------------------
    # Create new layer
    # --------------------------------------------------------

    producer = (
        analysis.core.TrivialProducer()
    )

    producer.Name = base_name
    producer.Description = base_name

    producer.SetDataObject(
        field_data
    )

    document.AllAlgorithms.Add(
        producer
    )


    multiplier = (
        analysis.core.Multiplier(
            inputs=[
                producer.Outputs[0]
            ]
        )
    )

    multiplier.Name = scale_name
    multiplier.Description = scale_name

    multiplier.Factor = float(
        initial_scale
    )

    multiplier.UpdateAttributes()

    document.AllAlgorithms.Add(
        multiplier
    )


    viewer = (
        analysis.viewers.SurfaceViewer(
            inputs=[
                multiplier.Outputs[0]
            ]
        )
    )

    viewer.Name = viewer_name
    viewer.Description = viewer_name

    viewer.UpdateAttributes()

    document.AllAlgorithms.Add(
        viewer
    )

    viewer.UpdateAll()

    print(
        f"Created display layer: "
        f"{layer_name}"
    )

    return {
        "producer": producer,
        "multiplier": multiplier,
        "viewer": viewer,
    }


# ============================================================
# MASTER PROJECTION FUNCTION
# ============================================================

def create_deds_projection(
    simulation_name,
    trajectory_entities,
    surface_entity,
    centerline_max_edge_m=0.001,
    smoothing_length_m=0.005,
    smoothing_polyorder=3,
    max_projection_distance_m=0.005,
    initial_scale=1.0,

    # Display defaults
    scalar_range=(-40.0, 0.0),
    decibel_reference=10000.0,
    decibel_scale=20.0,
    trajectory_line_radius=DEFAULT_TRAJECTORY_LINE_RADIUS,

    verbose=True
):

    if not (
        0.0
        <= float(initial_scale)
        <= 1.0
    ):

        raise ValueError(
            "initial_scale must be between 0 and 1."
        )


    # ========================================================
    # RAW SIMULATION E
    # ========================================================

    simulation = (
        document.AllSimulations[
            simulation_name
        ]
    )

    simulation_extractor = (
        simulation.Results()
    )

    em_sensor_extractor = (
        simulation_extractor[
            "Overall Field"
        ]
    )

    em_sensor_extractor.FrequencySettings.ExtractedFrequency = (
        u"All"
    )

    raw_E_output = (
        em_sensor_extractor.Outputs[
            "EM E(x,y,z,f0)"
        ]
    )


    # ========================================================
    # CONFIGURATION-SPECIFIC E MULTIPLIER
    # ========================================================

    scaling = (
        get_or_create_e_field_multiplier(
            simulation_name,
            raw_E_output
        )
    )

    E_source_output = (
        scaling["output"]
    )


    # ========================================================
    # PROCESS TRAJECTORIES
    # ========================================================

    trajectory_fields = []
    all_positions = []
    all_values = []
    failures = []

    total = len(
        trajectory_entities
    )


    for idx, trajectory in enumerate(
        trajectory_entities,
        start=1
    ):

        try:

            result = (
                calculate_trajectory_deds(
                    trajectory_entity=(
                        trajectory
                    ),
                    E_source_output=(
                        E_source_output
                    ),
                    centerline_max_edge_m=(
                        centerline_max_edge_m
                    ),
                    smoothing_length_m=(
                        smoothing_length_m
                    ),
                    smoothing_polyorder=(
                        smoothing_polyorder
                    )
                )
            )

            all_positions.append(
                result["positions"]
            )

            all_values.append(
                result["magnitude"]
            )

            trajectory_fields.append(
                result["field"]
            )

        except Exception as exc:

            failures.append(
                (
                    trajectory.Name,
                    str(exc)
                )
            )


        if (
            verbose
            and (
                idx % 25 == 0
                or idx == total
            )
        ):

            print(
                f"Trajectories: "
                f"{idx}/{total}"
            )


    if not trajectory_fields:

        raise RuntimeError(
            "No trajectory fields were generated."
        )


    if failures:

        print(
            f"\nWARNING: "
            f"{len(failures)} trajectories failed."
        )

        for name, error in failures:

            print(
                f"  {name}: {error}"
            )


    all_trajectory_positions = (
        np.vstack(
            all_positions
        )
    )

    all_trajectory_values = (
        np.concatenate(
            all_values
        )
    )


    # ========================================================
    # DETACHED TRAJECTORY FIELD
    # ========================================================

    if verbose:

        print(
            "\nAppending trajectory fields..."
        )


    trajectory_field = (
        create_detached_trajectory_field(
            trajectory_fields
        )
    )

    trajectory_fields.clear()

    gc.collect()


    # ========================================================
    # SURFACE PROJECTION
    # ========================================================

    if verbose:

        print(
            "Building 3-D nerve surface projection..."
        )


    (
        surface_field,
        surface_qc
    ) = create_surface_projection_field(
        surface_entity=(
            surface_entity
        ),
        E_source_output=(
            E_source_output
        ),
        all_trajectory_positions=(
            all_trajectory_positions
        ),
        all_trajectory_values=(
            all_trajectory_values
        ),
        max_projection_distance_m=(
            max_projection_distance_m
        )
    )


    del all_positions
    del all_values
    del all_trajectory_positions
    del all_trajectory_values

    gc.collect()


    # ========================================================
    # CREATE OR UPDATE PERSISTENT DISPLAY LAYERS
    # ========================================================

    surface_layer = (
        get_or_create_persistent_layer(
            field_data=surface_field,
            simulation_name=simulation_name,
            layer_name="SURFACE",
            initial_scale=initial_scale
        )
    )


    trajectory_layer = (
        get_or_create_persistent_layer(
            field_data=trajectory_field,
            simulation_name=simulation_name,
            layer_name="TRAJECTORIES",
            initial_scale=initial_scale
        )
    )


    # ========================================================
    # APPLY DISPLAY SETTINGS IMMEDIATELY
    # ========================================================

    set_projection_display_settings(
        simulation_name=simulation_name,
        scalar_range=scalar_range,
        decibel_reference=(
            decibel_reference
        ),
        decibel_scale=(
            decibel_scale
        ),
        trajectory_line_radius=(
            trajectory_line_radius
        ),
        show_surface_scalar_bar=True,
        show_trajectory_scalar_bar=False,
        verbose=verbose
    )


    # ========================================================
    # SUMMARY
    # ========================================================

    print("")
    print("========================================")
    print("dE/ds PROJECTION COMPLETE")
    print("========================================")

    print(
        "Simulation:",
        simulation_name
    )

    print(
        "Voltage multiplier factor:",
        scaling["factor"]
    )

    print(
        "E multiplier:",
        scaling[
            "e_multiplier"
        ].Name
    )

    print(
        "Successful trajectories:",
        total - len(failures)
    )

    print(
        "Failed trajectories:",
        len(failures)
    )

    print(
        "Smoothing:",
        f"{smoothing_length_m * 1000:.1f} mm"
    )

    print(
        "Trajectory max edge:",
        f"{centerline_max_edge_m * 1000:.3f} mm"
    )

    print(
        "Surface projection mean distance:",
        f"{surface_qc['mean_distance_mm']:.2f} mm"
    )

    print(
        "Surface projection P95 distance:",
        f"{surface_qc['p95_distance_mm']:.2f} mm"
    )

    print(
        "Surface samples masked:",
        f"{100 * surface_qc['masked_fraction']:.1f}%"
    )

    print(
        "Animation scale:",
        initial_scale
    )


    return {
        "simulation_name":
            simulation_name,

        "voltage_multiplier":
            scaling[
                "voltage_multiplier"
            ],

        "e_multiplier":
            scaling[
                "e_multiplier"
            ],

        "configuration_factor":
            scaling[
                "factor"
            ],

        "surface":
            surface_layer,

        "trajectories":
            trajectory_layer,

        "scale":
            float(initial_scale),

        "surface_qc":
            surface_qc,

        "failures":
            failures,
    }


# ============================================================
# ANIMATION SCALE HELPER
#
# Uses simulation name directly.
# ============================================================

def set_projection_scale(
    simulation_name,
    scale
):

    scale = float(scale)

    if not (
        0.0 <= scale <= 1.0
    ):

        raise ValueError(
            "scale must be between 0 and 1."
        )


    multiplier_names = [
        (
            f"DEDSPROJ::{simulation_name}"
            f"::SURFACE::SCALE"
        ),
        (
            f"DEDSPROJ::{simulation_name}"
            f"::TRAJECTORIES::SCALE"
        ),
    ]


    for name in multiplier_names:

        multiplier = (
            find_algorithm_exact(
                name,
                required=True
            )
        )

        multiplier.Factor = scale

        multiplier.UpdateAttributes()
        multiplier.UpdateAll()


    viewer_names = [
        (
            f"DEDSPROJ::{simulation_name}"
            f"::SURFACE::VIEWER"
        ),
        (
            f"DEDSPROJ::{simulation_name}"
            f"::TRAJECTORIES::VIEWER"
        ),
    ]


    for name in viewer_names:

        viewer = (
            find_algorithm_exact(
                name,
                required=True
            )
        )

        viewer.UpdateAll()
    
    refresh_gui()