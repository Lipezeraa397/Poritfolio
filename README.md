# Engineering Portfolio

This repository collects ten academic engineering projects in biomedical signal processing, medical image reconstruction, analog circuit design, integrated-circuit layout, printed-circuit assembly, experimental microelectronics, and mechanical CAD.

The work was developed during Electrical and Electronics Engineering studies at UTFPR. Laboratory photographs identify UTFPR benches and instruments. Project maturity varies: some folders contain simulation and analysis only, others include PCB design, prototype photographs, or bench measurements.

Each project folder has its own README describing what the files actually contain, how to open or run the material, and which limitations remain.

## Technical focus areas

| Area | Projects |
|---|---|
| Signal Processing and Biomedical Engineering | [01-ecg-signal-processing](01-ecg-signal-processing/), [02-ct-medical-image-reconstruction](02-ct-medical-image-reconstruction/), [03-ecg-rhythm-analysis](03-ecg-rhythm-analysis/) |
| Electronic Hardware and Circuit Design | [04-analog-opamp-design-and-layout](04-analog-opamp-design-and-layout/), [06-ldr-based-relay-control](06-ldr-based-relay-control/), [07-bjt-temperature-sensor-and-readout](07-bjt-temperature-sensor-and-readout/), [10-lm35-analog-signal-conditioning](10-lm35-analog-signal-conditioning/) |
| Embedded Systems and Instrumentation | [05-dual-led-flasher-prototype](05-dual-led-flasher-prototype/), [06-ldr-based-relay-control](06-ldr-based-relay-control/), [09-microelectronics-experimental-characterization](09-microelectronics-experimental-characterization/), [10-lm35-analog-signal-conditioning](10-lm35-analog-signal-conditioning/) |
| Computational Engineering and CAD | [02-ct-medical-image-reconstruction](02-ct-medical-image-reconstruction/), [05-dual-led-flasher-prototype](05-dual-led-flasher-prototype/), [08-mechanical-cad-design](08-mechanical-cad-design/) |

## Featured projects

These four projects are highlighted because they currently provide the clearest combination of documented method and repository evidence. Featured status is an editorial choice.

### ECG Signal Processing

Python and MATLAB pipeline that imports an ECGsim export, aligns transmembrane potential with ECG leads, filters the signals, estimates activation timing, and presents the result in a Streamlit dashboard.

- Folder: [01-ecg-signal-processing](01-ecg-signal-processing/)
- Evidence: source code, aligned export files, overlay plot, unit tests
- Maturity: analysis pipeline; clinical validation is not claimed

![TMP versus ECG overlay](01-ecg-signal-processing/analysis_export/overlay_first_node_lead.png)

### CT Medical Image Reconstruction

Python reconstruction of a CT volume from a DICOM series, with orthogonal slices, maximum-intensity projection, and a 3D isosurface.

- Folder: [02-ct-medical-image-reconstruction](02-ct-medical-image-reconstruction/)
- Evidence: reconstruction scripts and declared dependencies
- Maturity: numerical reconstruction code; the DICOM series is not published in this repository

### Analog Op-Amp Design and Layout

Discrete BJT operational-amplifier studies in LTspice, a Simscape electrical-thermal model, MATLAB geometry calculations, and educational KLayout scripts with a generated GDS file.

- Folder: [04-analog-opamp-design-and-layout](04-analog-opamp-design-and-layout/)
- Evidence: schematics, simulation logs, MATLAB outputs, layout scripts, GDS
- Maturity: simulation and educational layout; silicon fabrication is not claimed

![LTspice op-amp schematic from Draft7](04-analog-opamp-design-and-layout/SimulacaoLT/Draft7.png)

### LDR-Based Relay Control

Light-dependent relay circuit with LTspice simulation, KiCad schematic and PCB, a custom relay footprint, and a soldered prototype.

- Folder: [06-ldr-based-relay-control](06-ldr-based-relay-control/)
- Evidence: simulation files, KiCad project, prototype photograph, fabrication notes
- Maturity: designed, simulated, and assembled prototype; switching thresholds were not measured in the repository

![Assembled relay board](06-ldr-based-relay-control/Rel%C3%AACima.jpeg)

## Additional projects

| Project | Folder | Maturity evidenced in the repository |
|---|---|---|
| ECG Rhythm Analysis | [03-ecg-rhythm-analysis](03-ecg-rhythm-analysis/) | Python analysis of synthetic sinus-rhythm and atrial-fibrillation demo signals |
| Dual LED Flasher Prototype | [05-dual-led-flasher-prototype](05-dual-led-flasher-prototype/) | Hand-built board photographs and CAD enclosure files |
| BJT Temperature Sensor and Readout | [07-bjt-temperature-sensor-and-readout](07-bjt-temperature-sensor-and-readout/) | LTspice simulation, resistor spreadsheet, and KiCad PCB; no assembled-board photograph |
| Mechanical CAD Design | [08-mechanical-cad-design](08-mechanical-cad-design/) | Fusion 360 source and STEP export of a phone stand; no fabrication photograph |
| Microelectronics Experimental Characterization | [09-microelectronics-experimental-characterization](09-microelectronics-experimental-characterization/) | Bench photographs and a current-mirror spreadsheet |
| LM35 Analog Signal Conditioning | [10-lm35-analog-signal-conditioning](10-lm35-analog-signal-conditioning/) | LTspice, Simulink/Simscape, MATLAB sweep script, and bench spreadsheet |

## Skills and tools evidenced by the repository

- Digital filtering, event detection, and spectral analysis of ECG-like signals
- DICOM loading, Hounsfield conversion, and volumetric visualization
- Analog circuit simulation in LTspice
- Simulink / Simscape Electrical models
- Educational IC layout with KLayout and GDS export
- KiCad schematic, custom footprint, and PCB layout
- Bench assembly, soldering, and instrument photographs
- Mechanical modeling and STEP export
- Python pipelines with automated tests in the ECG project

| Category | Items identified in project files |
|---|---|
| Languages | Python, MATLAB |
| Python libraries | NumPy, Pandas, SciPy, Matplotlib, Streamlit, Plotly, pydicom, scikit-image, PyVista |
| Simulation | LTspice, Simulink, Simscape Electrical |
| Layout and PCB | KLayout, KiCad 9 |
| CAD | Fusion 360, STEP AP214 |
| Instruments visible in photographs | Minipa / Politerm multimeters, Tektronix TBS1000C and TDS2002B oscilloscopes, PQL-40 function generator |

## License

No open-source license has been applied. Authorship, third-party rights, and a license choice remain pending.

Third-party materials keep their own rights and are not part of the published tree until origin and permission are confirmed: ECGsim helper routines and meshes, MathWorks Simscape examples, CT/COVID-19 figures, illustrative images of unconfirmed origin, and photographed course handouts. LTspice, KiCad, KLayout, MATLAB, and Fusion 360 remain under the licenses of their respective vendors.

## Contact

The repository files do not record an email address, telephone number, or professional profile. Those details need to be added by the author before publication.
