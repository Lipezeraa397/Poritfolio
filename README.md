# Engineering Portfolio

**Filipe da Costa Budin** · Electronics Engineering · UTFPR, Cornélio Procópio

This repository collects academic engineering projects in biomedical signal processing, medical image reconstruction, analog circuit design, integrated-circuit layout, printed-circuit assembly, experimental microelectronics, mechanical CAD, and undergraduate research on histopathological subtype classification.

The work was developed during Electrical and Electronics Engineering studies at UTFPR. Laboratory photographs identify UTFPR benches and instruments. Project maturity varies: some folders contain simulation and analysis only, others include PCB design, prototype photographs, or bench measurements.

Each project folder has its own README describing what the files actually contain, how to open or run the material, and which limitations remain.

## Technical focus areas

| Area | Projects |
|---|---|
| Signal Processing and Biomedical Engineering | [01-ecg-signal-processing](01-ecg-signal-processing/), [02-ct-medical-image-reconstruction](02-ct-medical-image-reconstruction/), [03-ecg-rhythm-analysis](03-ecg-rhythm-analysis/), [11-tcc-pam50-breast-subtype-classification](11-tcc-pam50-breast-subtype-classification/) |
| Electronic Hardware and Circuit Design | [04-analog-opamp-design-and-layout](04-analog-opamp-design-and-layout/), [06-ldr-based-relay-control](06-ldr-based-relay-control/), [07-bjt-temperature-sensor-and-readout](07-bjt-temperature-sensor-and-readout/), [10-lm35-analog-signal-conditioning](10-lm35-analog-signal-conditioning/) |
| Embedded Systems and Instrumentation | [05-dual-led-flasher-prototype](05-dual-led-flasher-prototype/), [06-ldr-based-relay-control](06-ldr-based-relay-control/), [09-microelectronics-experimental-characterization](09-microelectronics-experimental-characterization/), [10-lm35-analog-signal-conditioning](10-lm35-analog-signal-conditioning/) |
| Computational Engineering and CAD | [02-ct-medical-image-reconstruction](02-ct-medical-image-reconstruction/), [05-dual-led-flasher-prototype](05-dual-led-flasher-prototype/), [08-mechanical-cad-design](08-mechanical-cad-design/) |

## Featured projects

These projects are highlighted because they currently provide the clearest combination of documented method and repository evidence. Featured status is an editorial choice.

### ECG Signal Processing

Python and MATLAB pipeline that imports an ECGsim export, aligns transmembrane potential with ECG leads, filters the signals, estimates activation timing, and presents the result in a Streamlit dashboard.

- Folder: [01-ecg-signal-processing](01-ecg-signal-processing/)
- Evidence: source code, aligned export files, overlay plot, unit tests
- Maturity: analysis pipeline; clinical validation is not claimed

![TMP versus ECG overlay](01-ecg-signal-processing/analysis_export/overlay_first_node_lead.png)

### CT Medical Image Reconstruction

Python reconstruction of a CT volume from a DICOM series, with orthogonal slices, maximum-intensity projection, and a 3D isosurface.

- Folder: [02-ct-medical-image-reconstruction](02-ct-medical-image-reconstruction/)
- Evidence: reconstruction scripts, declared dependencies, and published result figures
- Maturity: numerical reconstruction code; the DICOM series is not published in this repository

![Orthogonal CT slices with a brain window](02-ct-medical-image-reconstruction/output/tumor_cortes_ortogonais.png)

### Analog Op-Amp Design and Layout

Discrete BJT operational-amplifier studies in LTspice, a Simscape electrical-thermal model, MATLAB geometry calculations, and educational KLayout scripts with a generated GDS file.

- Folder: [04-analog-opamp-design-and-layout](04-analog-opamp-design-and-layout/)
- Evidence: schematics, simulation logs, MATLAB outputs, layout scripts, GDS
- Maturity: simulation and educational layout; silicon fabrication is not claimed

![LTspice op-amp schematic from Draft7](04-analog-opamp-design-and-layout/SimulacaoLT/Draft7.png)

### LDR-Based Relay Control

Light-dependent relay circuit with LTspice simulation, KiCad schematic and PCB, a custom relay footprint, and a soldered prototype.

- Folder: [06-ldr-based-relay-control](06-ldr-based-relay-control/)
- Evidence: simulation files, KiCad project, schematic and PCB exports, prototype photograph, fabrication notes
- Maturity: designed, simulated, and assembled prototype; switching thresholds were not measured in the repository

![Assembled relay board](06-ldr-based-relay-control/Rel%C3%AACima.jpeg)

### PAM50 Breast Subtype Classification (TCC)

Undergraduate thesis on classifying PAM50 intrinsic subtypes from TCGA-BRCA histology tiles, with patient-level soft voting and out-of-fold evaluation.

- Folder: [11-tcc-pam50-breast-subtype-classification](11-tcc-pam50-breast-subtype-classification/)
- Evidence: thesis PDF, result figures, official patient-level metrics
- Maturity: research pipeline with recorded OOF metrics; clinical use is not claimed

## Additional projects

| Project | Folder | Maturity evidenced in the repository |
|---|---|---|
| ECG Rhythm Analysis | [03-ecg-rhythm-analysis](03-ecg-rhythm-analysis/) | Python analysis of synthetic demo signals and a short PhysioNet MIT-BIH excerpt |
| Dual LED Flasher Prototype | [05-dual-led-flasher-prototype](05-dual-led-flasher-prototype/) | Hand-built board photographs and CAD enclosure files |
| BJT Temperature Sensor and Readout | [07-bjt-temperature-sensor-and-readout](07-bjt-temperature-sensor-and-readout/) | LTspice simulation, resistor spreadsheet, KiCad PCB, and schematic/layout exports; no assembled-board photograph |
| Mechanical CAD Design | [08-mechanical-cad-design](08-mechanical-cad-design/) | Fusion 360 source, STEP export, and a CAD render of a phone stand; no fabrication photograph |
| Microelectronics Experimental Characterization | [09-microelectronics-experimental-characterization](09-microelectronics-experimental-characterization/) | Bench photographs and a current-mirror spreadsheet |
| LM35 Analog Signal Conditioning | [10-lm35-analog-signal-conditioning](10-lm35-analog-signal-conditioning/) | LTspice, Simulink/Simscape, MATLAB sweep script, bench spreadsheet, and comparison plot |

A separate public repository, [Filtragem-de-Audio---Berimbau](https://github.com/Lipezeraa397/Filtragem-de-Audio---Berimbau), contains a Jupyter notebook on audio filtering. It is not merged into this portfolio.

## Skills and tools evidenced by the repository

- Digital filtering, event detection, and spectral analysis of ECG-like signals
- DICOM loading, Hounsfield conversion, and volumetric visualization
- Patient-level classification of histology tiles with convolutional networks and a foundation-model probe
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
| Layout and PCB | KLayout, KiCad |
| CAD | Fusion 360, STEP AP214 |
| Instruments visible in photographs | Minipa / Politerm multimeters, Tektronix TBS1000C and TDS2002B oscilloscopes, PQL-40 function generator |

## Suggested GitHub About text

Electronics Engineering portfolio from UTFPR: ECG and CT processing, analog design, KiCad PCB, bench characterization, CAD, and a PAM50 thesis.

Suggested topics: `electronics-engineering`, `utfpr`, `ecg`, `kicad`, `ltspice`, `biomedical-engineering`, `portfolio`.

## Contact

- Author: Filipe da Costa Budin
- Email: [filipebudin@gmail.com](mailto:filipebudin@gmail.com)
- GitHub: [github.com/Lipezeraa397](https://github.com/Lipezeraa397)

## License

Code and original documentation in this repository are released under the [MIT License](LICENSE). Third-party datasets keep their own licenses, cited in the project READMEs.
