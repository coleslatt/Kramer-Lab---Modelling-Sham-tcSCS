# ============================================================
# THRESHOLD-CODED NEURAL HOTSPOT SPHERES
#
# Encodings:
#
#   COLOUR:
#       logarithmic activation-threshold scale
#
#       low threshold  -> bright neon lime
#       high threshold -> saturated emerald
#
#   SIZE:
#       more activation points -> larger sphere
#
# Sphere names encode:
#       configuration
#       fibre diameter
#       mean activation threshold
#       number of activation points
#
# Newly created spheres are automatically selected.
# ============================================================

import os
import re
import glob
import math
import numpy as np
import pandas as pd

import s4l_v1.model as model
from s4l_v1.model import Vec3
import XCore


# ============================================================
# SETTINGS
# ============================================================

TITRATION_RESULTS_ROOT = (
    r"C:\Users\kramerlab\Documents\ZMT\Sim4Life\9.2"
    r"\Simulation_Results\Publication_Results_Final"
)

# Spatial clustering radius
HOTSPOT_CLUSTER_RADIUS = 15.0

# Sphere size encoding
HOTSPOT_MIN_RADIUS = 5.0
HOTSPOT_MAX_RADIUS = 15.0
HOTSPOT_SIZE_PER_SQRT_POINT = 2.0


# ============================================================
# LOGARITHMIC COLOUR SCALE
#
# Keep these fixed across all configurations/diameters if you
# want colours to have identical quantitative meaning.
#
# 5 mA   -> neon lime
# 50 mA  -> approximately middle of scale
# 500 mA -> saturated emerald
# ============================================================

HOTSPOT_COLOR_MIN_MA = 5.0
HOTSPOT_COLOR_MAX_MA = 500.0

HOTSPOT_COLOR_STOPS = [
    (0.00, (0.65, 1.00, 0.00)),   # neon lime
    (0.50, (0.00, 0.92, 0.18)),   # vivid green
    (1.00, (0.00, 0.55, 0.38)),   # saturated emerald
]


# ============================================================
# BASIC MODEL HELPERS
# ============================================================

def distance_between_entities(ent1, ent2):
    p1 = ent1.Position
    p2 = ent2.Position

    return math.sqrt(
        (p2[0] - p1[0]) ** 2
        + (p2[1] - p1[1]) ** 2
        + (p2[2] - p1[2]) ** 2
    )


def average_location(points):
    return Vec3(
        sum(p.Position[0] for p in points) / len(points),
        sum(p.Position[1] for p in points) / len(points),
        sum(p.Position[2] for p in points) / len(points),
    )


def parent_group_name(ent):
    try:
        return ent.ParentGroup().Name
    except Exception:
        return None


def find_model_entity_exact(name):
    matches = [
        ent for ent in model.AllEntities()
        if getattr(ent, "Name", "") == name
    ]

    if len(matches) > 1:
        raise RuntimeError(
            f"More than one model entity is named:\n{name}"
        )

    return matches[0] if matches else None


# ============================================================
# FIND TITRATION CSV
# ============================================================

def find_titration_csv(sim_name):
    folder = os.path.join(
        TITRATION_RESULTS_ROOT,
        sim_name
    )

    pattern = os.path.join(
        folder,
        f"Titration - {sim_name}*.csv"
    )

    matches = sorted(
        glob.glob(pattern)
    )

    if not matches:
        raise FileNotFoundError(
            f"No titration CSV found for {sim_name}:\n"
            f"{pattern}"
        )

    if len(matches) > 1:
        print(
            f"Multiple titration CSVs found for {sim_name}."
        )
        print(
            f"Using: {matches[-1]}"
        )

    return matches[-1]


# ============================================================
# BUILD EXACT SPIKE-POINT -> THRESHOLD LOOKUP
# ============================================================

def build_threshold_lookup(
    sim_name,
    diameter_um,
    csv_path=None,
    frequency_hz=30
):
    diameter_um = int(diameter_um)

    if diameter_um not in (10, 15, 20):
        raise ValueError(
            "diameter_um must be 10, 15, or 20."
        )

    if csv_path is None:
        csv_path = find_titration_csv(
            sim_name
        )

    df = pd.read_csv(
        csv_path
    )

    required_columns = [
        "NeuronName",
        "Fibre_Diameter",
        "Electrode_Config",
        "Frequency",
        "Activation_Threshold (mA)",
        "First_Spike_Loc",
    ]

    missing = [
        column
        for column in required_columns
        if column not in df.columns
    ]

    if missing:
        raise ValueError(
            f"CSV is missing required columns: {missing}"
        )

    # Convert e.g. "10.00um" -> 10.0
    diameter_values = pd.to_numeric(
        df["Fibre_Diameter"]
        .astype(str)
        .str.extract(r"([0-9.]+)")[0],
        errors="coerce"
    )

    selected = df[
        (df["Electrode_Config"] == sim_name)
        & np.isclose(
            diameter_values,
            float(diameter_um)
        )
    ].copy()

    if frequency_hz is not None:
        selected = selected[
            selected["Frequency"] == frequency_hz
        ].copy()

    if selected.empty:
        raise RuntimeError(
            f"No rows found for:\n"
            f"  configuration = {sim_name}\n"
            f"  diameter = {diameter_um} um\n"
            f"  frequency = {frequency_hz} Hz"
        )

    # Reconstruct exact Sim4Life spike-point names
    selected["SpikePointName"] = (
        sim_name
        + "_"
        + selected["NeuronName"].astype(str)
        + "_"
        + selected["First_Spike_Loc"].astype(str)
    )

    duplicates = selected[
        "SpikePointName"
    ].duplicated(
        keep=False
    )

    if duplicates.any():
        duplicate_names = (
            selected.loc[
                duplicates,
                "SpikePointName"
            ]
            .drop_duplicates()
            .tolist()
        )

        raise RuntimeError(
            "Duplicate spike-point keys found in CSV:\n"
            + "\n".join(
                duplicate_names[:20]
            )
        )

    threshold_lookup = dict(
        zip(
            selected["SpikePointName"],
            selected[
                "Activation_Threshold (mA)"
            ].astype(float)
        )
    )

    print(
        f"Loaded {len(threshold_lookup)} threshold records "
        f"for {sim_name}, {diameter_um}um."
    )

    print(
        f"CSV: {csv_path}"
    )

    return threshold_lookup


# ============================================================
# HOTSPOT NAME / METADATA
#
# Example:
#
# DV-U Hotspot D15 001 MeanThreshold=20.91mA N=91
# ============================================================

HOTSPOT_NAME_PATTERN = re.compile(
    r"^(?P<config>.+?) "
    r"Hotspot D(?P<diameter>\d+) "
    r"(?P<index>\d+) "
    r"MeanThreshold=(?P<threshold>[0-9.]+)mA "
    r"N=(?P<count>\d+)$"
)


def parse_hotspot_name(name):
    match = HOTSPOT_NAME_PATTERN.match(
        name
    )

    if match is None:
        return None

    data = match.groupdict()

    return {
        "config":
            data["config"],

        "diameter_um":
            int(
                data["diameter"]
            ),

        "index":
            int(
                data["index"]
            ),

        "mean_threshold_mA":
            float(
                data["threshold"]
            ),

        "count":
            int(
                data["count"]
            ),
    }


def get_hotspot_spheres(
    sim_name,
    diameter_um=None
):
    hotspots = []

    for ent in model.AllEntities():
        metadata = parse_hotspot_name(
            getattr(
                ent,
                "Name",
                ""
            )
        )

        if metadata is None:
            continue

        if metadata["config"] != sim_name:
            continue

        if (
            diameter_um is not None
            and metadata["diameter_um"]
            != int(diameter_um)
        ):
            continue

        hotspots.append(
            (
                ent,
                metadata
            )
        )

    return hotspots


# ============================================================
# SPHERE SIZE FROM ACTIVATION COUNT
#
# Radius:
#
#   R = R_min + k * sqrt(N - 1)
#
# capped at R_max.
# ============================================================

def hotspot_radius_from_count(
    count,
    min_radius=HOTSPOT_MIN_RADIUS,
    max_radius=HOTSPOT_MAX_RADIUS,
    size_per_sqrt_point=HOTSPOT_SIZE_PER_SQRT_POINT
):
    count = max(
        1,
        int(count)
    )

    radius = (
        float(min_radius)
        + float(size_per_sqrt_point)
        * math.sqrt(
            count - 1
        )
    )

    return min(
        radius,
        float(max_radius)
    )


# ============================================================
# RGB INTERPOLATION
# ============================================================

def interpolate_rgb(
    rgb_1,
    rgb_2,
    fraction
):
    return tuple(
        c1 + (c2 - c1) * fraction
        for c1, c2
        in zip(rgb_1, rgb_2)
    )


# ============================================================
# LOGARITHMIC THRESHOLD -> COLOUR
#
# Normalization:
#
#   log10(threshold) - log10(min)
#   ------------------------------
#   log10(max)       - log10(min)
#
# Therefore equal multiplicative changes in current occupy
# equal fractions of the colour range.
# ============================================================

def threshold_to_color(
    threshold_mA,
    color_min_mA=HOTSPOT_COLOR_MIN_MA,
    color_max_mA=HOTSPOT_COLOR_MAX_MA,
    color_stops=HOTSPOT_COLOR_STOPS
):
    threshold_mA = float(
        threshold_mA
    )

    color_min_mA = float(
        color_min_mA
    )

    color_max_mA = float(
        color_max_mA
    )

    if threshold_mA <= 0:
        raise ValueError(
            "Activation threshold must be > 0 "
            "for logarithmic colour scaling."
        )

    if color_min_mA <= 0:
        raise ValueError(
            "color_min_mA must be > 0."
        )

    if color_max_mA <= color_min_mA:
        raise ValueError(
            "color_max_mA must exceed "
            "color_min_mA."
        )

    threshold_clamped = np.clip(
        threshold_mA,
        color_min_mA,
        color_max_mA
    )

    log_min = np.log10(
        color_min_mA
    )

    log_max = np.log10(
        color_max_mA
    )

    log_threshold = np.log10(
        threshold_clamped
    )

    fraction = (
        (log_threshold - log_min)
        / (log_max - log_min)
    )

    fraction = float(
        np.clip(
            fraction,
            0.0,
            1.0
        )
    )

    # Continuous interpolation between gradient stops
    for idx in range(
        len(color_stops) - 1
    ):
        stop_1, rgb_1 = (
            color_stops[idx]
        )

        stop_2, rgb_2 = (
            color_stops[idx + 1]
        )

        if fraction <= stop_2:
            local_fraction = (
                (fraction - stop_1)
                / (stop_2 - stop_1)
            )

            local_fraction = float(
                np.clip(
                    local_fraction,
                    0.0,
                    1.0
                )
            )

            rgb = interpolate_rgb(
                rgb_1,
                rgb_2,
                local_fraction
            )

            return XCore.Color(
                float(rgb[0]),
                float(rgb[1]),
                float(rgb[2]),
                1.0
            )

    rgb = (
        color_stops[-1][1]
    )

    return XCore.Color(
        float(rgb[0]),
        float(rgb[1]),
        float(rgb[2]),
        1.0
    )


# ============================================================
# CLUSTER SPIKE-INITIATION POINTS
# ============================================================

def cluster_spike_points(
    source_points,
    cluster_radius=HOTSPOT_CLUSTER_RADIUS
):
    """
    Preserves the spatial grouping behaviour of the original
    script.

    Each unused point becomes a seed. Any remaining point
    within cluster_radius of that seed is assigned to the
    same hotspot.
    """

    remaining = list(
        source_points
    )

    clusters = []

    while remaining:
        seed = remaining.pop(
            0
        )

        cluster = [
            seed
        ]

        still_remaining = []

        for point in remaining:
            distance = (
                distance_between_entities(
                    seed,
                    point
                )
            )

            if distance < cluster_radius:
                cluster.append(
                    point
                )

            else:
                still_remaining.append(
                    point
                )

        remaining = (
            still_remaining
        )

        clusters.append(
            cluster
        )

    return clusters


# ============================================================
# CREATE THRESHOLD-CODED HOTSPOTS
# ============================================================

def create_threshold_hotspots(
    sim_name,
    diameter_um,
    csv_path=None,
    frequency_hz=30,

    cluster_radius=HOTSPOT_CLUSTER_RADIUS,

    min_sphere_radius=HOTSPOT_MIN_RADIUS,
    max_sphere_radius=HOTSPOT_MAX_RADIUS,
    size_per_sqrt_point=HOTSPOT_SIZE_PER_SQRT_POINT,

    color_min_mA=HOTSPOT_COLOR_MIN_MA,
    color_max_mA=HOTSPOT_COLOR_MAX_MA,
    color_stops=HOTSPOT_COLOR_STOPS,

    reuse_existing=True
):
    """
    Create threshold-coded hotspot spheres for one fibre
    diameter.

    COLOUR:
        logarithmic mean activation threshold.

    SIZE:
        number of spike-initiation points represented.

    SELECTION:
        newly created spheres are automatically selected.
    """

    diameter_um = int(
        diameter_um
    )

    if diameter_um not in (
        10,
        15,
        20
    ):
        raise ValueError(
            "diameter_um must be "
            "10, 15, or 20."
        )

    # --------------------------------------------------------
    # Existing spheres
    # --------------------------------------------------------

    existing = get_hotspot_spheres(
        sim_name,
        diameter_um
    )

    if existing and reuse_existing:
        print(
            f"{len(existing)} existing hotspot spheres "
            f"found for {sim_name}, {diameter_um}um."
        )

        recolor_hotspot_spheres(
            sim_name=sim_name,
            diameter_um=diameter_um,
            color_min_mA=color_min_mA,
            color_max_mA=color_max_mA,
            color_stops=color_stops
        )

        resize_hotspot_spheres(
            sim_name=sim_name,
            diameter_um=diameter_um,
            min_sphere_radius=(
                min_sphere_radius
            ),
            max_sphere_radius=(
                max_sphere_radius
            ),
            size_per_sqrt_point=(
                size_per_sqrt_point
            )
        )

        for sphere, _ in existing:
            try:
                sphere.Selected = True
            except Exception:
                pass

        return [
            sphere
            for sphere, _ in existing
        ]

    if existing:
        raise RuntimeError(
            f"{len(existing)} hotspot spheres "
            f"already exist for "
            f"{sim_name}, {diameter_um}um."
        )

    # --------------------------------------------------------
    # Threshold database
    # --------------------------------------------------------

    threshold_lookup = (
        build_threshold_lookup(
            sim_name=sim_name,
            diameter_um=diameter_um,
            csv_path=csv_path,
            frequency_hz=frequency_hz
        )
    )

    # --------------------------------------------------------
    # Find source spike-initiation points
    # --------------------------------------------------------

    titration_site_group_name = (
        f"Titration_SitesOfSpikeInitiation_NEURON "
        f"- {sim_name}"
    )

    source_points = []
    unmatched_points = []

    for ent in model.AllEntities():
        if (
            parent_group_name(ent)
            != titration_site_group_name
        ):
            continue

        name = getattr(
            ent,
            "Name",
            ""
        )

        if name in threshold_lookup:
            source_points.append(
                ent
            )

        elif (
            f"{diameter_um:.2f}um"
            in name
        ):
            unmatched_points.append(
                name
            )

    if not source_points:
        raise RuntimeError(
            f"No matching spike-initiation points "
            f"found for "
            f"{sim_name}, {diameter_um}um."
        )

    print(
        f"Matched spike points: "
        f"{len(source_points)}"
    )

    if unmatched_points:
        print(
            f"WARNING: "
            f"{len(unmatched_points)} "
            f"{diameter_um}um source points "
            f"did not have an exact CSV match."
        )

    # --------------------------------------------------------
    # Cluster points
    # --------------------------------------------------------

    clusters = cluster_spike_points(
        source_points,
        cluster_radius=cluster_radius
    )

    print(
        f"Spatial hotspot clusters: "
        f"{len(clusters)}"
    )

    # --------------------------------------------------------
    # Create/retrieve hotspot group
    # --------------------------------------------------------

    group_name = (
        f"{sim_name} Hotspot Spheres - "
        f"{diameter_um}um"
    )

    hotspot_group = (
        find_model_entity_exact(
            group_name
        )
    )

    if hotspot_group is None:
        hotspot_group = (
            model.CreateGroup(
                group_name
            )
        )

    # --------------------------------------------------------
    # Create spheres
    # --------------------------------------------------------

    spheres = []

    for count, cluster in enumerate(
        clusters,
        start=1
    ):
        center_point = (
            average_location(
                cluster
            )
        )

        thresholds_mA = [
            threshold_lookup[
                point.Name
            ]
            for point in cluster
        ]

        mean_threshold_mA = float(
            np.mean(
                thresholds_mA
            )
        )

        activation_count = (
            len(cluster)
        )

        sphere_radius = (
            hotspot_radius_from_count(
                count=activation_count,
                min_radius=(
                    min_sphere_radius
                ),
                max_radius=(
                    max_sphere_radius
                ),
                size_per_sqrt_point=(
                    size_per_sqrt_point
                )
            )
        )

        sphere = (
            model.CreateSolidSphere(
                center_point,
                sphere_radius
            )
        )

        sphere.Name = (
            f"{sim_name} "
            f"Hotspot D{diameter_um} "
            f"{count:03d} "
            f"MeanThreshold="
            f"{mean_threshold_mA:.2f}mA "
            f"N={activation_count}"
        )

        sphere.Color = (
            threshold_to_color(
                threshold_mA=(
                    mean_threshold_mA
                ),
                color_min_mA=(
                    color_min_mA
                ),
                color_max_mA=(
                    color_max_mA
                ),
                color_stops=(
                    color_stops
                )
            )
        )

        hotspot_group.Add(
            sphere
        )

        # Automatically select newly created spheres
        try:
            sphere.Selected = True
        except Exception:
            pass

        spheres.append(
            sphere
        )

    print("")
    print("========================================")
    print("HOTSPOT CREATION COMPLETE")
    print("========================================")

    print(
        "Configuration:",
        sim_name
    )

    print(
        "Diameter:",
        f"{diameter_um} um"
    )

    print(
        "Source activation points:",
        len(source_points)
    )

    print(
        "Hotspot spheres:",
        len(spheres)
    )

    print(
        "Colour scaling:",
        "logarithmic"
    )

    print(
        "Colour threshold range:",
        f"{color_min_mA:g} - "
        f"{color_max_mA:g} mA"
    )

    print(
        "Sphere radius range:",
        f"{min_sphere_radius:g} - "
        f"{max_sphere_radius:g}"
    )

    return spheres


# ============================================================
# RECOLOUR EXISTING HOTSPOTS
#
# No sphere regeneration required.
# ============================================================

def recolor_hotspot_spheres(
    sim_name,
    diameter_um=None,
    color_min_mA=HOTSPOT_COLOR_MIN_MA,
    color_max_mA=HOTSPOT_COLOR_MAX_MA,
    color_stops=HOTSPOT_COLOR_STOPS
):
    hotspots = get_hotspot_spheres(
        sim_name,
        diameter_um
    )

    for sphere, metadata in hotspots:
        sphere.Color = (
            threshold_to_color(
                threshold_mA=(
                    metadata[
                        "mean_threshold_mA"
                    ]
                ),
                color_min_mA=(
                    color_min_mA
                ),
                color_max_mA=(
                    color_max_mA
                ),
                color_stops=(
                    color_stops
                )
            )
        )

    print(
        f"Recolored {len(hotspots)} hotspot spheres "
        f"for {sim_name} using logarithmic "
        f"{color_min_mA:g}-{color_max_mA:g} mA scaling."
    )


# ============================================================
# RESIZE EXISTING HOTSPOTS
# ============================================================

def resize_hotspot_spheres(
    sim_name,
    diameter_um=None,
    min_sphere_radius=HOTSPOT_MIN_RADIUS,
    max_sphere_radius=HOTSPOT_MAX_RADIUS,
    size_per_sqrt_point=(
        HOTSPOT_SIZE_PER_SQRT_POINT
    )
):
    hotspots = get_hotspot_spheres(
        sim_name,
        diameter_um
    )

    updated = 0

    for sphere, metadata in hotspots:
        radius = (
            hotspot_radius_from_count(
                count=(
                    metadata["count"]
                ),
                min_radius=(
                    min_sphere_radius
                ),
                max_radius=(
                    max_sphere_radius
                ),
                size_per_sqrt_point=(
                    size_per_sqrt_point
                )
            )
        )

        if hasattr(
            sphere,
            "Radius"
        ):
            sphere.Radius = radius
            updated += 1

        else:
            print(
                f"WARNING: {sphere.Name} "
                f"does not expose Radius."
            )

    print(
        f"Resized {updated} hotspot spheres "
        f"for {sim_name}."
    )


# ============================================================
# SHOW / HIDE HOTSPOTS BASED ON INPUT CURRENT
#
# A hotspot is visible when:
#
#       mean threshold <= current_mA
#
# diameter_um:
#       10 / 15 / 20
#       None -> all diameters
# ============================================================

def set_hotspot_visibility(
    sim_name,
    current_mA,
    diameter_um=None,
    verbose=True
):
    current_mA = float(
        current_mA
    )

    hotspots = get_hotspot_spheres(
        sim_name,
        diameter_um
    )

    shown = 0
    hidden = 0

    for sphere, metadata in hotspots:
        active = (
            metadata[
                "mean_threshold_mA"
            ]
            <= current_mA
        )

        sphere.Visible = (
            active
        )

        if active:
            shown += 1
        else:
            hidden += 1

    if verbose:
        print(
            f"{sim_name}: "
            f"current = "
            f"{current_mA:.2f} mA"
        )

        if diameter_um is not None:
            print(
                f"Diameter = "
                f"{int(diameter_um)} um"
            )

        print(
            f"Visible hotspots: "
            f"{shown}"
        )

        print(
            f"Hidden hotspots: "
            f"{hidden}"
        )

    return {
        "shown": shown,
        "hidden": hidden,
        "total": shown + hidden,
    }


# ============================================================
# SELECT / DESELECT HOTSPOTS
# ============================================================

def set_hotspot_selection(
    sim_name,
    selected=True,
    diameter_um=None
):
    hotspots = get_hotspot_spheres(
        sim_name,
        diameter_um
    )

    updated = 0

    for sphere, _ in hotspots:
        try:
            sphere.Selected = bool(
                selected
            )
            updated += 1
        except Exception:
            pass

    print(
        f"{'Selected' if selected else 'Deselected'} "
        f"{updated} hotspot spheres "
        f"for {sim_name}."
    )
    

# ============================================================
# HOTSPOT COLOUR PALETTES
#
# All palettes use the existing logarithmic threshold mapping.
#
# Use:
#
# set_hotspot_palette(
#     sim_name="DV-U",
#     diameter_um=15,
#     palette="lime_purple"
# )
# ============================================================


HOTSPOT_PALETTES = {

    # --------------------------------------------------------
    # OPTION 1 - RECOMMENDED
    #
    # Easy:
    #   neon lime
    #
    # Intermediate:
    #   cyan / blue
    #
    # Difficult:
    #   vivid purple
    #
    # Strong hue separation makes threshold differences very
    # obvious even with Sim4Life surface shading.
    # --------------------------------------------------------

    "lime_purple": [
        (0.00, (0.70, 1.00, 0.00)),   # neon lime
        (0.35, (0.00, 1.00, 0.55)),   # green-cyan
        (0.65, (0.10, 0.45, 1.00)),   # vivid blue
        (1.00, (0.72, 0.15, 1.00)),   # bright purple
    ],


    # --------------------------------------------------------
    # OPTION 2 - GREEN -> WHITE -> PURPLE
    #
    # Very easy to interpret visually:
    #
    # easy      = lime
    # moderate  = white
    # difficult = purple
    #
    # White produces excellent contrast against both the
    # dark background and the coloured surface projection.
    # --------------------------------------------------------

    "lime_white_purple": [
        (0.00, (0.65, 1.00, 0.00)),   # neon lime
        (0.45, (0.30, 1.00, 0.65)),   # mint
        (0.65, (1.00, 1.00, 1.00)),   # white
        (1.00, (0.70, 0.15, 1.00)),   # vivid purple
    ],


    # --------------------------------------------------------
    # OPTION 3 - GREEN -> CYAN -> DEEP VIOLET
    #
    # More restrained / publication-like.
    #
    # Still strong threshold discrimination, but avoids the
    # very bright white midpoint.
    # --------------------------------------------------------

    "green_violet": [
        (0.00, (0.55, 1.00, 0.00)),   # lime green
        (0.30, (0.00, 0.95, 0.40)),   # bright green
        (0.60, (0.00, 0.75, 0.95)),   # cyan
        (1.00, (0.55, 0.10, 0.90)),   # violet
    ],


    # --------------------------------------------------------
    # OPTION 4 - YELLOW-GREEN -> CYAN -> PURPLE
    #
    # Maximum perceptual separation.
    #
    # Probably the clearest for presentations/animations,
    # although yellow-green can overlap somewhat with the
    # hottest regions of the SEMCAD surface map.
    # --------------------------------------------------------

    "high_contrast": [
        (0.00, (0.85, 1.00, 0.00)),   # yellow-lime
        (0.30, (0.00, 1.00, 0.25)),   # neon green
        (0.55, (0.00, 0.85, 1.00)),   # cyan
        (0.75, (0.25, 0.30, 1.00)),   # blue
        (1.00, (0.80, 0.10, 1.00)),   # purple
    ],


    # --------------------------------------------------------
    # OPTION 5 - TWO-ENDPOINT SEMANTIC SCALE
    #
    # Very simple:
    #
    # easy = bright green
    # hard = purple
    #
    # Fewer hues, but meaning is extremely obvious.
    # --------------------------------------------------------

    "easy_hard": [
        (0.00, (0.55, 1.00, 0.00)),   # easy
        (0.50, (0.00, 0.85, 0.80)),   # intermediate
        (1.00, (0.75, 0.10, 1.00)),   # hard
    ],
}


# ============================================================
# SET PALETTE FOR EXISTING HOTSPOTS
# ============================================================

def set_hotspot_palette(
    sim_name,
    palette="lime_purple",
    diameter_um=None,
    color_min_mA=5.0,
    color_max_mA=500.0
):

    if palette not in HOTSPOT_PALETTES:

        raise ValueError(
            f"Unknown palette '{palette}'.\n"
            f"Available palettes:\n"
            + "\n".join(
                f"  {name}"
                for name in HOTSPOT_PALETTES
            )
        )


    color_stops = (
        HOTSPOT_PALETTES[
            palette
        ]
    )


    recolor_hotspot_spheres(
        sim_name=sim_name,
        diameter_um=diameter_um,

        color_min_mA=(
            color_min_mA
        ),

        color_max_mA=(
            color_max_mA
        ),

        color_stops=(
            color_stops
        )
    )


    print(
        f"Palette applied: {palette}"
    )

    print(
        f"Log threshold range: "
        f"{color_min_mA:g} - "
        f"{color_max_mA:g} mA"
    )
    
    
# ============================================================
# JUPYTER CURRENT SLIDER
#
# Dynamically controls hotspot visibility according to:
#
#     mean activation threshold <= current_mA
#
# Example:
#
# current_slider = create_hotspot_current_slider(
#     sim_name="DV-U",
#     diameter_um=15,
#     min_current_mA=0,
#     max_current_mA=500,
#     initial_current_mA=0
# )
# ============================================================

def create_hotspot_current_slider(
    sim_name,
    diameter_um=None,
    min_current_mA=0.0,
    max_current_mA=500.0,
    initial_current_mA=0.0,
    step_mA=1.0,
    continuous_update=True
):
    try:
        import ipywidgets as widgets
        from IPython.display import display

    except ImportError:
        raise ImportError(
            "ipywidgets is required for the current slider. "
            "Install it in the active Sim4Life Python/Jupyter "
            "environment with: %pip install ipywidgets"
        )

    slider = widgets.FloatSlider(
        value=float(initial_current_mA),
        min=float(min_current_mA),
        max=float(max_current_mA),
        step=float(step_mA),

        description="Current (mA):",
        readout=True,
        readout_format=".1f",

        continuous_update=(
            bool(continuous_update)
        ),

        orientation="horizontal",

        layout=widgets.Layout(
            width="700px"
        ),

        style={
            "description_width": "100px"
        }
    )

    output = widgets.Output()

    def update_hotspots(change):
        if change["name"] != "value":
            return

        current_mA = float(
            change["new"]
        )

        result = set_hotspot_visibility(
            sim_name=sim_name,
            current_mA=current_mA,
            diameter_um=diameter_um,
            verbose=False
        )

        with output:
            output.clear_output(
                wait=True
            )

            diameter_text = (
                f"{diameter_um} um"
                if diameter_um is not None
                else "all diameters"
            )

            print(
                f"{sim_name} | "
                f"{diameter_text} | "
                f"{current_mA:.1f} mA | "
                f"{result['shown']} / "
                f"{result['total']} hotspots active"
            )

    slider.observe(
        update_hotspots,
        names="value"
    )

    # Apply starting current immediately
    initial_result = set_hotspot_visibility(
        sim_name=sim_name,
        current_mA=float(
            initial_current_mA
        ),
        diameter_um=diameter_um,
        verbose=False
    )

    with output:
        diameter_text = (
            f"{diameter_um} um"
            if diameter_um is not None
            else "all diameters"
        )

        print(
            f"{sim_name} | "
            f"{diameter_text} | "
            f"{initial_current_mA:.1f} mA | "
            f"{initial_result['shown']} / "
            f"{initial_result['total']} hotspots active"
        )

    display(
        widgets.VBox([
            slider,
            output
        ])
    )

    return slider