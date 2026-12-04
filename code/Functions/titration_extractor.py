import s4l_v1.document as document
import s4l_v1.analysis as analysis


def titration_config_name(sim_name):
    """
    "NEURON - DV-I"            -> "DV-I"
    "NEURON - DV-I - Reversed" -> "DV-I - Reversed"   (everything after the
    first " - ", so reversed configs keep their own name)
    """
    parts = sim_name.split(' - ', 1)
    return parts[1] if len(parts) > 1 else sim_name


def tit_extract(sim_name):
    """
    Titration Sensor + Evaluator for one NEURON simulation, named
    "Titration Sensor - <config>" / "Titration Evaluator - <config>".
    Earlier ones with exactly those names are replaced; nothing else is
    removed. (Fixed 2026-11-26: the config used to be cut at the second
    " - ", so "NEURON - DV-I - Reversed" removed DV-I's own algorithms, and
    the evaluator was assumed to sit right after the sensor.)
    """
    simulation = document.AllSimulations[sim_name]
    simulation_extractor = simulation.Results()
    simulation_extractor.UpdateAttributes()
    simulation_extractor.UpdateAll()

    combo = titration_config_name(sim_name)
    sensor_name = f'Titration Sensor - {combo}'
    evaluator_name = f'Titration Evaluator - {combo}'

    old = [alg for alg in document.AllAlgorithms
           if getattr(alg, "Name", None) in (sensor_name, evaluator_name)]
    if old:
        print(f"Replacing {len(old)} existing algorithm(s): "
              + ", ".join(sorted({alg.Name for alg in old})))
    for alg in old:
        document.AllAlgorithms.Remove(alg)

    sensor_extractor = simulation_extractor["Titration Sensor"]
    sensor_extractor.Name = sensor_name
    document.AllAlgorithms.Add(sensor_extractor)
    inputs = [sensor_extractor.Outputs["Titration"]]
    titration_evaluator = analysis.neuron_evaluators.TitrationEvaluator(inputs=inputs)
    titration_evaluator.Name = evaluator_name
    titration_evaluator.UpdateAttributes()
    titration_evaluator.UpdateAll()
    document.AllAlgorithms.Add(titration_evaluator)

    return titration_evaluator


def create_spike_sites(sim_name, evaluator=None):
    """
    Make the spike-initiation points group "Titration_SitesOfSpikeInitiation_<sim_name>"
    (1 point per fibre, named node[...]) - the same as ticking "Visualize spikes"
    on the Titration Evaluator and clicking Refresh in the GUI.

    What the GUI does (found 2026-11-26 by diffing the evaluator before/after the
    clicks): the tick only sets the evaluator's "Visualize spikes" property; the
    Refresh updates the evaluator's output 0 ("Titration"), which creates the group.
    Updating the whole pipeline / the viewers does not.

    evaluator: an existing TitrationEvaluator for this simulation; None = make a
    fresh sensor + evaluator with tit_extract(sim_name).
    Skips (returns the existing group) if the group already exists.
    """
    import s4l_v1.model as model
    group_name = f"Titration_SitesOfSpikeInitiation_{sim_name}"

    def find_group():
        hits = [e for e in model.AllEntities() if getattr(e, "Name", "") == group_name]
        return hits[0] if hits else None

    group = find_group()
    if group is not None:
        print(f"{group_name} already exists ({len(list(group.Entities))} points) - skipped.")
        return group

    if evaluator is None:
        evaluator = tit_extract(sim_name)
    prop = next((c for c in evaluator.raw.Children
                 if getattr(c, "Description", "") == "Visualize spikes"), None)
    if prop is None:
        raise RuntimeError("'Visualize spikes' property not found on the evaluator.")
    prop.Value = True
    evaluator.raw.Update(0)          # = the GUI's Refresh

    group = find_group()
    if group is None:
        raise RuntimeError(f"Update(0) ran but {group_name} was not created.")
    print(f"{group_name}: {len(list(group.Entities))} points created.")
    return group
