def update_material_settings(simulation, Unit, electrode_combinations, model):
    
        # Remove old boundary settings
    for i in list(simulation.AllSettings):
        if i is None:
            continue
        if i.Name == "Gel":
            simulation.RemoveSettings(i)
            
    combo = electrode_combinations[combo]

    cathodes = combo["cathodes"]
    anodes = combo["anodes"]

    gel_components = []

    for name in cathodes:

        gel_name = (f'{name}_gel')
        gel_entity = model.AllEntities()[gel_name]
        gel_components.append(gel_entity)

    for name in anodes:

        gel_name = (f'{name}_gel')
        gel_entity = model.AllEntities()[gel_name]
        gel_components.append(gel_entity)

    # Adding a new MaterialSettings
    material_settings = emlf.MaterialSettings()
    components = gel_components
    material_settings.Name = "Gel"
    material_settings.ElectricProps.Conductivity = 0.6, Unit("S/m")
    material_settings.ElectricProps.RelativePermittivity = 76.5
    simulation.Add(material_settings, components)
    
    simulation.UpdateAllMaterials()
    