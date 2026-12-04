# ============================================================
# VISUALIZATION MASTER FUNCTION
#
# One call per configuration, e.g. run_visualization("DV-U", 15):
#
#   1. HOTSPOTS     NEURON spike-initiation sites + titration CSV
#                   -> threshold-coded hotspot spheres (one diameter)
#   2. PROJECTION   |dE_parallel/ds| surface projection from the
#                   anisotropic EM simulation
#   3. ANIMATION    pre-flight stage checks, back/front renders,
#                   side-by-side GIF/MP4
#
# Default names for config "DV-U":
#   EM simulation       "DV-U - Anisotropic Conductivity"
#                       (reversed configs, e.g. "DM-C - Reversed", use the
#                        original config's: "DM-C - Anisotropic Conductivity")
#   NEURON simulation   "NEURON - DV-U"
#   spike-site group    "Titration_SitesOfSpikeInitiation_NEURON - DV-U"
#   titration CSV       Publication_Results_Final/DV-U/Titration - DV-U*.csv
#   animation output    Publication_Results_Final/DV-U/Animations/...
#
# Every step is a flag; nothing slow runs unless asked. A pre-flight
# report (what exists, what's missing) is always printed first, and
# dry_run=True stops after it.
#
# This only CONNECTS existing code. Run these cells first (top to
# bottom, in this order):
#   "New code for hotspot marking"              (hotspots)
#   "Rename nodes"                              (only if spike points
#                                                still need renaming)
#   "Create Surface Projections (New)"          (projection)
#   "Current Slider: Function Definitions"      (current control)
#   "Animation: Capture Functions", "View Tester",
#   "Master Script", "Stitch Frames"            (animation)
# ============================================================

import copy
import os
import __main__

import s4l_v1.document as document
import s4l_v1.model as model

from hotspot_marking import (
    find_titration_csv, get_hotspot_spheres,
    create_threshold_hotspots, set_hotspot_palette,
)
from surface_projection import (
    create_deds_projection, find_algorithm_exact,
    ensure_trajectory_line_radius, DEFAULT_TRAJECTORY_LINE_RADIUS,
)
from current_slider import (
    set_stimulation_current, clear_projection_animation_cache,
    set_projection_scale, get_analysis_tree,
    default_projection_name,
)
from animation_capture import (render_animation, RESULTS_ROOT, saved_view_names, nb_var, find_entity,
                               animation_paths)
from view_tester import check_stages
from animation_stitch import make_interactive_html, INTERACTIVE_SCENES
from animation_stitch import (
    make_side_by_side, make_animation_gif, make_animation_mp4,
    RAMP_SPEED as _DEFAULT_RAMP_SPEED, LABEL_SCENES as _DEFAULT_LABEL_SCENES,
)


def _require(names, cell):
    missing = [n for n in names
               if n not in globals() and nb_var(n) is None]
    if missing:
        raise RuntimeError(
            f"Run the '{cell}' cell first (missing: {', '.join(missing)})."
        )


def _default_names(config, em_simulation=None, neuron_simulation=None):
    # Reversed configs ("DM-C - Reversed") use the original config's
    # anisotropic EM simulation for the projection (see current_slider).
    em = em_simulation or default_projection_name(config)
    neuron_sim = neuron_simulation or f"NEURON - {config}"
    return em, neuron_sim, f"Titration_SitesOfSpikeInitiation_{neuron_sim}"


def _simulation_names():
    return [str(s.Name) for s in document.AllSimulations]


def _group_members(group_name):
    out = []
    for ent in model.AllEntities():
        try:
            parent = ent.ParentGroup()
        except Exception:
            continue
        if parent is not None and parent.Name == group_name:
            out.append(ent)
    return out


# ------------------------------------------------------------
# Trajectories for the projection
# ------------------------------------------------------------

def collect_projection_trajectories(verbose=True):
    """
    The anatomical trajectories used for the dE/ds projection: the
    same selection as "Build Critical Nerves List" (new script) plus
    the de-duplication in "Assemble Nerve Meshes for Surface
    Projection" (no NEURON fibres, no triangle meshes, unique names).
    """
    excluded_neuron_patterns = ["Motor MRG Neuron", "Sensory MRG Neuron"]
    triangle_mesh_type = "<class 'XCoreModeling.TriangleMesh'>"
    all_ents = list(model.AllEntities())

    def not_neuron(ent):
        return not any(p in ent.Name for p in excluded_neuron_patterns)

    def not_mesh(ent):
        return str(type(ent)) != triangle_mesh_type

    sciatic_patterns = [
        "L5_sciatic_nerve", "L5_sciatic_muscular_branches",
        "S1_sciatic_nerve", "S1_sciatic_muscular_branches",
        "S2_sciatic_nerve", "S2_sciatic_muscular_branches",
        "L5_muscular_branches_of_nerve_sciatic",
        "S1_muscular_branches_of_nerve_sciatic",
        "S2_muscular_branches_of_nerve_sciatic",
    ]
    sciatic_ents = [
        e for e in all_ents
        if any(p in e.Name for p in sciatic_patterns) and not_neuron(e) and not_mesh(e)
    ]

    thoracic = ["T7", "T8", "T9", "T10", "T11", "T12"]

    def root_ents(thoracic_tag, lumbar_tags):
        return [
            e for e in all_ents
            if not_neuron(e) and not_mesh(e) and (
                (any(l in e.Name for l in thoracic) and thoracic_tag in e.Name)
                or (
                    any(p in e.Name for p in lumbar_tags)
                    and "cutaneous" not in e.Name.lower()
                    and e.Name[-2:].isdigit()
                    and int(e.Name[-2:]) < 2
                )
            )
        ]

    dorsal_ents = root_ents("_dorsal_root_", ["Dorsal_root_L1", "Dorsal_root_L2"])
    ventral_ents = root_ents("_ventral_root_", ["Ventral_root_L1", "Ventral_root_L2"])

    femoral_motor = [
        e for e in all_ents
        if "nerve_femoral" in e.Name
        and not any(p in e.Name for p in ["Motor MRG", "Sensory MRG", "Dorsal"])
        and not_mesh(e)
    ]
    femoral_sensory = [
        e for e in all_ents
        if "nerve_femoral" in e.Name
        and not any(p in e.Name for p in ["Motor MRG", "Sensory MRG", "Ventral"])
        and not_mesh(e)
    ]

    trajectories, seen = [], set()
    for group in [sciatic_ents, dorsal_ents, ventral_ents, femoral_motor, femoral_sensory]:
        for ent in group:
            name = ent.Name
            if "Motor MRG Neuron" in name or "Sensory MRG Neuron" in name:
                continue
            if type(ent).__name__ == "TriangleMesh":
                continue
            if name in seen:
                continue
            seen.add(name)
            trajectories.append(ent)

    if verbose:
        print(f"Trajectories for projection: {len(trajectories)}")
    return trajectories


# ------------------------------------------------------------
# Pre-flight report
# ------------------------------------------------------------

def visualization_preflight(
    config,
    diameter_um=15,
    em_simulation=None,
    neuron_simulation=None,
    surface_entity="Grid_filter_ents",
    template=None,
    verbose=True,
):
    """
    Check (without changing anything) what exists for this config.
    Returns a dict of findings; prints a short report.
    """
    em, neuron_sim, site_group = _default_names(config, em_simulation, neuron_simulation)
    sims = _simulation_names()
    r = {"config": config, "diameter_um": diameter_um, "em_simulation": em,
         "neuron_simulation": neuron_sim, "spike_site_group": site_group}

    r["em_simulation_found"] = em in sims
    r["neuron_simulation_found"] = neuron_sim in sims

    find_alg = find_algorithm_exact
    r["voltage_multiplier_found"] = bool(find_alg and find_alg(f"Voltage Multiplier - {em}", required=False))
    r["projection_exists"] = bool(find_alg and find_alg(f"DEDSPROJ::{em}::SURFACE::VIEWER", required=False))

    points = _group_members(site_group)
    r["spike_points"] = len(points)
    r["spike_points_need_rename"] = sum(1 for p in points if str(p.Name).startswith("node"))

    try:
        r["titration_csv"] = find_titration_csv(config)
    except Exception as e:
        r["titration_csv"] = None
        r["titration_csv_error"] = str(e)

    r["existing_hotspots"] = (
        len(get_hotspot_spheres(config, diameter_um))
    )

    try:
        model.AllEntities[surface_entity]
        r["surface_entity_found"] = True
    except Exception:
        r["surface_entity_found"] = False

    tmpl = template or nb_var("MASTER_ANIMATION")
    r["results_folder"] = os.path.join(RESULTS_ROOT, config)
    r["results_folder_found"] = os.path.isdir(r["results_folder"])
    if tmpl is not None and tmpl.get("shroud_entity"):
        try:
            find_entity(tmpl["shroud_entity"])
            r["shroud_found"] = True
        except Exception:
            r["shroud_found"] = False
    r["saved_cameras"] = saved_view_names()

    if verbose:
        ok = lambda b: "ok" if b else "MISSING"
        print(f"=== Pre-flight: {config}, {diameter_um} µm")
        print(f"  EM simulation       {em!r}: {ok(r['em_simulation_found'])}")
        print(f"  Voltage multiplier  'Voltage Multiplier - {em}': {ok(r['voltage_multiplier_found'])}")
        print(f"  Projection          {'exists' if r['projection_exists'] else 'not built yet'}")
        print(f"  Projection surface  {surface_entity!r}: {ok(r['surface_entity_found'])}")
        print(f"  NEURON simulation   {neuron_sim!r}: {ok(r['neuron_simulation_found'])}")
        print(f"  Spike-site group    {site_group!r}: {r['spike_points']} points"
              + (f" ({r['spike_points_need_rename']} still need renaming)" if r["spike_points_need_rename"] else ""))
        print(f"  Titration CSV       {r['titration_csv'] or 'MISSING ' + r.get('titration_csv_error', '')}")
        print(f"  Hotspot spheres     {r['existing_hotspots']} existing for {diameter_um} µm")
        print(f"  Results folder      {ok(r['results_folder_found'])}  {r['results_folder']}")
        if "shroud_found" in r:
            print(f"  Shroud entity       {tmpl['shroud_entity']!r}: {ok(r['shroud_found'])}")
        print(f"  Saved cameras       {', '.join(r['saved_cameras']) or 'none'}")
    return r


# ------------------------------------------------------------
# Steps
# ------------------------------------------------------------

def build_config_hotspots(
    config,
    diameter_um=15,
    neuron_simulation=None,
    palette="lime_purple",
    rename_nodes=True,
    csv_path=None,
    frequency_hz=30,
):
    """
    Hotspot spheres for one config + diameter from the NEURON
    spike-initiation sites and the titration CSV. Reuses (recolours,
    resizes) existing spheres for that config/diameter.
    """
    _require(["create_threshold_hotspots", "set_hotspot_palette"], "New code for hotspot marking")
    _, neuron_sim, site_group = _default_names(config, None, neuron_simulation)

    points = _group_members(site_group)
    if not points:
        raise RuntimeError(
            f"No spike-initiation points in group '{site_group}'.\n"
            f"Export the sites of spike initiation from the titration of "
            f"'{neuron_sim}' into the model first."
        )

    unrenamed = [p for p in points if str(p.Name).startswith("node")]
    if unrenamed:
        if not rename_nodes:
            raise RuntimeError(f"{len(unrenamed)} spike points still have raw 'node[...]' names.")
        _require(["node_rename"], "Rename nodes")
        if neuron_sim != f"NEURON - {config}":
            raise ValueError("node_rename() expects the NEURON simulation to be named 'NEURON - <config>'.")
        print(f"Renaming {len(unrenamed)} spike points (node_rename('{config}'))...")
        nb_var("node_rename")(config)

    spheres = create_threshold_hotspots(
        sim_name=config,
        diameter_um=int(diameter_um),
        csv_path=csv_path,
        frequency_hz=frequency_hz,
        reuse_existing=True,
    )
    if palette:
        set_hotspot_palette(sim_name=config, palette=palette, diameter_um=int(diameter_um))
    print(f"Hotspots ready: {len(spheres)} spheres for {config}, {diameter_um} µm.")
    return spheres


def build_config_projection(
    config,
    em_simulation=None,
    rebuild=False,
    surface_entity="Grid_filter_ents",
    trajectory_entities=None,
    **projection_kwargs,
):
    """
    |dE_parallel/ds| surface projection for the config's anisotropic
    EM simulation. Skipped if it already exists (unless rebuild=True):
    it is the slow step. Extra keyword arguments go straight to
    create_deds_projection (smoothing_length_m, scalar_range, ...).
    """
    _require(["create_deds_projection", "find_algorithm_exact"], "Create Surface Projections (New)")
    em, _, _ = _default_names(config, em_simulation, None)

    if em not in _simulation_names():
        raise RuntimeError(f"EM simulation '{em}' not found in the document.")

    if find_algorithm_exact(f"DEDSPROJ::{em}::SURFACE::VIEWER", required=False) and not rebuild:
        print(f"Projection for '{em}' already exists - skipped (rebuild_projection=True to rebuild).")
        return None

    trajectories = trajectory_entities or collect_projection_trajectories()
    surface = model.AllEntities[surface_entity]

    print(f"Building projection for '{em}' on '{surface_entity}' (slow)...")
    result = create_deds_projection(
        simulation_name=em,
        trajectory_entities=trajectories,
        surface_entity=surface,
        **projection_kwargs,
    )

    # Algorithms changed: drop cached lookups used by the slider/renders.
    clear_projection_animation_cache(em)
    return result


def make_config_animation(config, diameter_um=15, em_simulation=None, template=None,
                          electrode_transparency=None, show_hotspots=True, palette=None):
    """
    A copy of the master animation script for another config/diameter.
    The animation keeps the template's name (e.g. "master") for the
    template's diameter, and gets "-D<d>" appended for other
    diameters so their renders don't overwrite each other.
    """
    _require(["MASTER_ANIMATION"], "Animation: Master Script")
    tmpl = template or nb_var("MASTER_ANIMATION")
    em, _, _ = _default_names(config, em_simulation, None)
    anim = copy.deepcopy(tmpl)
    anim["config"] = config
    anim["projection_simulation_name"] = em
    anim["diameter_um"] = int(diameter_um)
    if tmpl.get("diameter_um") is not None and int(tmpl["diameter_um"]) != int(diameter_um):
        anim["name"] = f"{tmpl['name']}-D{int(diameter_um)}"
    # electrode_transparency: 0-1 on this config's electrodes + gels (None = as they are)
    if electrode_transparency is not None:
        anim["electrode_transparency"] = float(electrode_transparency)
    # palette: hotspot sphere palette, used for the sphere legend
    if palette:
        anim["hotspot_palette"] = palette
    # show_hotspots=False: the sphere-free copy (own folder "<name>-nospheres")
    if not show_hotspots:
        anim["show_hotspots"] = False
        anim["name"] = f"{anim['name']}-nospheres"
    return anim


def _check_render_ready():
    _require(["render_animation", "set_stimulation_current"],
             "Current Slider: Function Definitions / Animation: Capture Functions")
    # Running "Create Surface Projections (New)" AFTER the slider cell
    # replaces set_projection_scale with an older version.
    if "force" not in set_projection_scale.__code__.co_varnames:
        raise RuntimeError(
            "set_projection_scale is the older version (from the projection cell). "
            "Re-run 'Current Slider: Function Definitions', then try again."
        )
    try:
        get_analysis_tree()
    except AttributeError:
        raise RuntimeError("Switch Sim4Life to the Analysis tab, then run again.")


# ------------------------------------------------------------
# Interactive page outside the kernel
# ------------------------------------------------------------

def launch_offline_html(config, anim_name="master", polarity=None, title=None):
    """
    Start tools/build_html_offline.py in a separate background process
    (Sim4Life's Python, no kernel) and return at once, so the kernel can go
    on rendering while the page encodes (~4-8 min per page).
    polarity: the reversed config (e.g. "DV-I - Reversed") -> Polarity page.
    Returns the log file path; the log ends with "RESULT <html path>".
    """
    import subprocess, sys, datetime
    tool = os.path.join(os.path.dirname(os.path.abspath(__file__)), "tools", "build_html_offline.py")
    py = os.path.join(sys.prefix, "python.exe")     # sys.executable is Sim4Life.exe in the kernel
    args = [py, "-I", tool, config, "--anim", anim_name]
    if polarity:
        args += ["--polarity", polarity]
    if title:
        args += ["--title", title]
    log_dir = os.path.join(RESULTS_ROOT, "_batch_logs")
    os.makedirs(log_dir, exist_ok=True)
    safe = "".join(ch if ch.isalnum() or ch in "-_" else "_" for ch in f"{config}_{anim_name}")
    log = os.path.join(log_dir, f"html_{safe}{'_polarity' if polarity else ''}_"
                                f"{datetime.datetime.now():%Y%m%d-%H%M%S}.log")
    fh = open(log, "w", encoding="utf-8")
    subprocess.Popen(args, stdout=fh, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
                     creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    fh.close()   # the child keeps its own handle
    print(f"Interactive page building in the background (log: {log})")
    return log


# ------------------------------------------------------------
# Master
# ------------------------------------------------------------

def run_visualization(
    config,
    diameter_um=15,
    *,
    # what to do
    hotspots=True,
    projection=True,
    rebuild_projection=False,
    check=False,
    render=False,
    sample_fps=None,
    stitch=False,
    dry_run=False,
    # animation options
    views=("back", "front"),
    overwrite=False,
    stitch_format="gif",
    html="offline",
    speed="script",
    line_radius=DEFAULT_TRAJECTORY_LINE_RADIUS,
    electrode_transparency=None,
    sphere_free=True,
    projection_min_change=None,
    # names / inputs (defaults follow the config name)
    em_simulation=None,
    neuron_simulation=None,
    surface_entity="Grid_filter_ents",
    trajectory_entities=None,
    palette="lime_purple",
    template=None,
    projection_kwargs=None,
):
    """
    Build and animate the visualization for one configuration.

    config          e.g. "DV-U"
    diameter_um     fibre diameter for the hotspot spheres: 10, 15 or 20

    Steps (flags):
    hotspots        build/refresh hotspot spheres from NEURON - <config>
    projection      build the dE/ds projection from
                    "<config> - Anisotropic Conductivity" if missing
    rebuild_projection  rebuild it even if it exists (slow)
    check           pre-flight snapshots of key stages (check_stages)
    render          render the frames
    sample_fps      with render: quick sample at ~N frames/s (preview
                    folders) instead of the full render
    stitch          make the GIF/MP4 (side by side if 2+ views)
    dry_run         only print the pre-flight report

    Animation options:
    views           ("back", "front"), ("back",), ... or view paths
    overwrite       replace existing frames when rendering
    stitch_format   "gif" or "mp4"
    html            "offline" (default): after a full render or a stitch (2+
                    views), build the interactive current-slider page in a
                    separate background process (launch_offline_html), so
                    the kernel and the Sim4Life GUI are free right away.
                    True = build it inside the kernel instead, with stitch
                    (blocks the GUI for ~4-8 min). False = skip.
    speed           "script" = RAMP_SPEED from the Stitch Frames cell,
                    None = real time, or a speed dict
    line_radius     trajectories viewer "Line Radius" (default 0.5).
                    Used when the projection is built; with projection=True
                    an existing viewer is checked and fixed in place; and it
                    is always checked/fixed before check or render.
                    None = leave the viewer as it is.
    electrode_transparency  transparency of this config's electrodes + gels
                    while checking/rendering (Sim4Life Transparency is an
                    opacity: 1 = opaque, 0 = invisible),
                    so hotspot spheres behind them show through. Set and
                    verified before the render. None = leave as they are.
    sphere_free     with render (full, 2+ views): also render the 0-500 mA
                    sweep WITHOUT hotspot spheres (Animations/<name>-nospheres)
                    so the interactive page can switch the spheres on/off.
                    False = skip (the page then has no sphere toggle).
    projection_min_change  minimum 100 vs 500 mA change for the pre-render
                    check (render_animation default 0.25). The front view
                    behind the 0.9 shroud can sit just under it (DH-C: 0.248)
                    - 0.15 lets those through. None = the default.

    Returns a dict with the pre-flight report, the animation script
    used and the output paths.
    """
    out = {"config": config, "diameter_um": int(diameter_um)}
    out["preflight"] = visualization_preflight(
        config, diameter_um, em_simulation, neuron_simulation, surface_entity, template)
    if dry_run:
        print("\nDry run - nothing changed.")
        return out

    # 1. Hotspots
    if hotspots:
        print("\n=== 1. Hotspot spheres")
        out["hotspots"] = build_config_hotspots(
            config, diameter_um, neuron_simulation, palette=palette)

    # 2. Projection
    if projection or rebuild_projection:
        print("\n=== 2. Surface projection")
        pkw = dict(projection_kwargs or {})
        if line_radius is not None:
            pkw.setdefault("trajectory_line_radius", float(line_radius))
        out["projection"] = build_config_projection(
            config, em_simulation, rebuild=rebuild_projection,
            surface_entity=surface_entity, trajectory_entities=trajectory_entities,
            **pkw)
        if line_radius is not None:
            # New or existing projection: make sure the radius is right (in place).
            em_name, _, _ = _default_names(config, em_simulation, None)
            out["line_radius"] = ensure_trajectory_line_radius(
                em_name, pkw["trajectory_line_radius"])

    if not (check or render or stitch):
        return out

    # 3. Animation
    anim = make_config_animation(config, diameter_um, em_simulation, template,
                                 electrode_transparency=electrode_transparency, palette=palette)
    out["animation"] = anim
    anim_ns = make_config_animation(config, diameter_um, em_simulation, template,
                                    electrode_transparency=electrode_transparency, palette=palette,
                                    show_hotspots=False)

    named = {"back": nb_var("BACK_VIEW"), "front": nb_var("FRONT_VIEW")}
    view_list = [named.get(v, v) if isinstance(v, str) else v for v in views]
    titles = [v.title() if isinstance(v, str) else None for v in views]
    if any(v is None for v in view_list):
        raise RuntimeError("BACK_VIEW / FRONT_VIEW not defined - run 'Animation: Master Script'.")

    if check or render:
        _check_render_ready()
        if line_radius is not None:
            print("\n=== Line radius check")
            out["line_radius"] = ensure_trajectory_line_radius(
                anim["projection_simulation_name"], line_radius)

    if check:
        print("\n=== 3a. Pre-flight stage checks")
        out["checks"] = [check_stages(anim, view=v) for v in view_list]

    pmc = {} if projection_min_change is None else {"projection_min_change": float(projection_min_change)}
    if render:
        print("\n=== 3b. Render" + (f" (sample, ~{sample_fps} frames/s)" if sample_fps else ""))
        for v, t in zip(view_list, titles):
            print(f"\n--- {t or 'view'}")
            render_animation(anim, view=v, overwrite=overwrite, sample_fps=sample_fps, **pmc)
        if sphere_free and not sample_fps and len(view_list) > 1:
            print("\n=== 3b'. Render WITHOUT hotspot spheres (0-500 mA sweep, for the page's sphere toggle)")
            for v, t in zip(view_list, titles):
                print(f"\n--- {t or 'view'} (no spheres)")
                render_animation(anim_ns, view=v, overwrite=overwrite,
                                 only_scenes=list(INTERACTIVE_SCENES), subset=True, **pmc)

    if stitch:
        print("\n=== 3c. Stitch")
        _require(["make_side_by_side", "make_animation_gif"], "Animation: Stitch Frames")
        spd = nb_var("RAMP_SPEED", _DEFAULT_RAMP_SPEED) if speed == "script" else speed
        labels = nb_var("LABEL_SCENES", _DEFAULT_LABEL_SCENES)
        sample = bool(sample_fps)
        if len(view_list) > 1:
            out["output"] = make_side_by_side(
                anim, view_list, titles=titles, sample=sample, fmt=stitch_format,
                speed=spd, label_scenes=labels, scale=0.5 if stitch_format == "gif" else None)
        else:
            maker = make_animation_gif if stitch_format == "gif" else make_animation_mp4
            out["output"] = maker(anim, view=view_list[0], sample=sample, speed=spd, label_scenes=labels)

        if html and html != "offline" and not sample and len(view_list) > 1:
            print("\n=== 3d. Interactive HTML")
            out["html"] = make_interactive_html(
                anim, view_list, titles=[t or f"View {k + 1}" for k, t in enumerate(titles)],
                nosphere_dirs=([animation_paths(anim_ns, v)[2] for v in view_list]
                               if sphere_free else None))

    if html == "offline" and (render or stitch) and not sample_fps and len(view_list) > 1:
        print("\n=== 3d. Interactive HTML (offline, background)")
        out["html_log"] = launch_offline_html(config, anim["name"])

    return out