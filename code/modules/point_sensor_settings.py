def set_point_sensors(neurosimulation, entities):

    globals().update(entities)  # Make all names available as variables

    # Root Entry Point Sensors

    point_sensor_settings = neurosimulation.AddPointSensor([entity__nerve_ventral_root_spinal_t10_left_01_motor_mrg_neuron2000um])
    point_sensor_settings.Name = "Root Entry Point Sensors - ventral T10 left"
    point_sensor_settings.SectionName = u"node[0]"
    point_sensor_settings.RecordEExtracellular = True
    point_sensor_settings.RecordIMembrane = True

    point_sensor_settings = neurosimulation.AddPointSensor([entity__nerve_ventral_root_spinal_t10_right_01_motor_mrg_neuron2000um])
    point_sensor_settings.Name = "Root Entry Point Sensors - ventral T10 right"
    point_sensor_settings.SectionName = u"node[0]"
    point_sensor_settings.RecordEExtracellular = True
    point_sensor_settings.RecordIMembrane = True

    point_sensor_settings = neurosimulation.AddPointSensor([entity__nerve_ventral_root_spinal_t11_left_01_motor_mrg_neuron2000um])
    point_sensor_settings.Name = "Root Entry Point Sensors - ventral T11 left"
    point_sensor_settings.SectionName = u"node[0]"
    point_sensor_settings.RecordEExtracellular = True
    point_sensor_settings.RecordIMembrane = True

    point_sensor_settings = neurosimulation.AddPointSensor([entity__nerve_ventral_root_spinal_t11_right_01_motor_mrg_neuron2000um])
    point_sensor_settings.Name = "Root Entry Point Sensors - ventral T11 right"
    point_sensor_settings.SectionName = u"node[0]"
    point_sensor_settings.RecordEExtracellular = True
    point_sensor_settings.RecordIMembrane = True

    point_sensor_settings = neurosimulation.AddPointSensor([entity__nerve_ventral_root_spinal_t12_left_01_motor_mrg_neuron2000um])
    point_sensor_settings.Name = "Root Entry Point Sensors - ventral T12 left"
    point_sensor_settings.SectionName = u"node[0]"
    point_sensor_settings.RecordEExtracellular = True
    point_sensor_settings.RecordIMembrane = True

    point_sensor_settings = neurosimulation.AddPointSensor([entity__nerve_ventral_root_spinal_t12_right_01_motor_mrg_neuron2000um])
    point_sensor_settings.Name = "Root Entry Point Sensors - ventral T12 right"
    point_sensor_settings.SectionName = u"node[0]"
    point_sensor_settings.RecordEExtracellular = True
    point_sensor_settings.RecordIMembrane = True

    point_sensor_settings = neurosimulation.AddPointSensor([entity__nerve_dorsal_root_spinal_t10_left_01_sensory_mrg_neuron2000um])
    point_sensor_settings.Name = "Root Entry Point Sensors - dorsal T10 left"
    point_sensor_settings.SectionName = u"node[0]"
    point_sensor_settings.RecordEExtracellular = True
    point_sensor_settings.RecordIMembrane = True

    point_sensor_settings = neurosimulation.AddPointSensor([entity__nerve_dorsal_root_spinal_t10_right_01_sensory_mrg_neuron2000um])
    point_sensor_settings.Name = "Root Entry Point Sensors - dorsal T10 right"
    point_sensor_settings.SectionName = u"node[0]"
    point_sensor_settings.RecordEExtracellular = True
    point_sensor_settings.RecordIMembrane = True

    point_sensor_settings = neurosimulation.AddPointSensor([entity__nerve_dorsal_root_spinal_t11_left_01_sensory_mrg_neuron2000um])
    point_sensor_settings.Name = "Root Entry Point Sensors - dorsal T11 left"
    point_sensor_settings.SectionName = u"node[0]"
    point_sensor_settings.RecordEExtracellular = True
    point_sensor_settings.RecordIMembrane = True

    point_sensor_settings = neurosimulation.AddPointSensor([entity__nerve_dorsal_root_spinal_t11_right_01_sensory_mrg_neuron2000um])
    point_sensor_settings.Name = "Root Entry Point Sensors - dorsal T11 right"
    point_sensor_settings.SectionName = u"node[0]"
    point_sensor_settings.RecordEExtracellular = True
    point_sensor_settings.RecordIMembrane = True

    point_sensor_settings = neurosimulation.AddPointSensor([entity__nerve_dorsal_root_spinal_t12_left_01_sensory_mrg_neuron2000um])
    point_sensor_settings.Name = "Root Entry Point Sensors - dorsal T12 left"
    point_sensor_settings.SectionName = u"node[0]"
    point_sensor_settings.RecordEExtracellular = True
    point_sensor_settings.RecordIMembrane = True

    point_sensor_settings = neurosimulation.AddPointSensor([entity__nerve_dorsal_root_spinal_t12_right_01_sensory_mrg_neuron2000um])
    point_sensor_settings.Name = "Root Entry Point Sensors - dorsal T12 right"
    point_sensor_settings.SectionName = u"node[0]"
    point_sensor_settings.RecordEExtracellular = True
    point_sensor_settings.RecordIMembrane = True


     # DRG Sensors

    point_sensor_settings = neurosimulation.AddPointSensor([entity__nerve_ventral_root_spinal_t10_left_01_motor_mrg_neuron2000um])
    point_sensor_settings.Name = "DRG Sensors - ventral T10 left"
    point_sensor_settings.SectionName = u"node[9]"
    point_sensor_settings.RecordEExtracellular = True
    point_sensor_settings.RecordIMembrane = True

    point_sensor_settings = neurosimulation.AddPointSensor([entity__nerve_ventral_root_spinal_t10_right_01_motor_mrg_neuron2000um])
    point_sensor_settings.Name = "DRG Sensors - ventral T10 right"
    point_sensor_settings.SectionName = u"node[9]"
    point_sensor_settings.RecordEExtracellular = True
    point_sensor_settings.RecordIMembrane = True

    point_sensor_settings = neurosimulation.AddPointSensor([entity__nerve_ventral_root_spinal_t11_left_01_motor_mrg_neuron2000um])
    point_sensor_settings.Name = "DRG Sensors - ventral T11 left"
    point_sensor_settings.SectionName = u"node[11]"
    point_sensor_settings.RecordEExtracellular = True
    point_sensor_settings.RecordIMembrane = True

    point_sensor_settings = neurosimulation.AddPointSensor([entity__nerve_ventral_root_spinal_t11_right_01_motor_mrg_neuron2000um])
    point_sensor_settings.Name = "DRG Sensors - ventral T11 right"
    point_sensor_settings.SectionName = u"node[11]"
    point_sensor_settings.RecordEExtracellular = True
    point_sensor_settings.RecordIMembrane = True

    point_sensor_settings = neurosimulation.AddPointSensor([entity__nerve_ventral_root_spinal_t12_left_01_motor_mrg_neuron2000um])
    point_sensor_settings.Name = "DRG Sensors - ventral T12 left"
    point_sensor_settings.SectionName = u"node[11]"
    point_sensor_settings.RecordEExtracellular = True
    point_sensor_settings.RecordIMembrane = True

    point_sensor_settings = neurosimulation.AddPointSensor([entity__nerve_ventral_root_spinal_t12_right_01_motor_mrg_neuron2000um])
    point_sensor_settings.Name = "DRG Sensors - ventral T12 right"
    point_sensor_settings.SectionName = u"node[11]"
    point_sensor_settings.RecordEExtracellular = True
    point_sensor_settings.RecordIMembrane = True

    point_sensor_settings = neurosimulation.AddPointSensor([entity__nerve_dorsal_root_spinal_t10_left_01_sensory_mrg_neuron2000um])
    point_sensor_settings.Name = "DRG Sensors - dorsal T10 left"
    point_sensor_settings.SectionName = u"node[9]"
    point_sensor_settings.RecordEExtracellular = True
    point_sensor_settings.RecordIMembrane = True

    point_sensor_settings = neurosimulation.AddPointSensor([entity__nerve_dorsal_root_spinal_t10_right_01_sensory_mrg_neuron2000um])
    point_sensor_settings.Name = "DRG Sensors - dorsal T10 right"
    point_sensor_settings.SectionName = u"node[9]"
    point_sensor_settings.RecordEExtracellular = True
    point_sensor_settings.RecordIMembrane = True

    point_sensor_settings = neurosimulation.AddPointSensor([entity__nerve_dorsal_root_spinal_t11_left_01_sensory_mrg_neuron2000um])
    point_sensor_settings.Name = "DRG Sensors - dorsal T11 left"
    point_sensor_settings.SectionName = u"node[13]"
    point_sensor_settings.RecordEExtracellular = True
    point_sensor_settings.RecordIMembrane = True

    point_sensor_settings = neurosimulation.AddPointSensor([entity__nerve_dorsal_root_spinal_t11_right_01_sensory_mrg_neuron2000um])
    point_sensor_settings.Name = "DRG Sensors - dorsal T11 right"
    point_sensor_settings.SectionName = u"node[13]"
    point_sensor_settings.RecordEExtracellular = True
    point_sensor_settings.RecordIMembrane = True

    point_sensor_settings = neurosimulation.AddPointSensor([entity__nerve_dorsal_root_spinal_t12_left_01_sensory_mrg_neuron2000um])
    point_sensor_settings.Name = "DRG Sensors - dorsal T12 left"
    point_sensor_settings.SectionName = u"node[11]"
    point_sensor_settings.RecordEExtracellular = True
    point_sensor_settings.RecordIMembrane = True

    point_sensor_settings = neurosimulation.AddPointSensor([entity__nerve_dorsal_root_spinal_t12_right_01_sensory_mrg_neuron2000um])
    point_sensor_settings.Name = "DRG Sensors - dorsal T12 right"
    point_sensor_settings.SectionName = u"node[11]"
    point_sensor_settings.RecordEExtracellular = True
    point_sensor_settings.RecordIMembrane = True









