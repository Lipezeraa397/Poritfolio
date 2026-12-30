# PAM50 Breast Subtype Classification

## Overview

Undergraduate thesis on classifying the five PAM50 intrinsic subtypes of breast cancer from TCGA-BRCA histology tiles. The published folder contains the thesis PDF, selected result figures, and a short description of the official evaluation protocol.

The full training tree, tile archive, and model checkpoints remain outside this repository. They include TCGA-derived images and large binary files that are not redistributed here.

## Objectives

Predict patient-level PAM50 subtype (Basal, Her2, LumA, LumB, Normal-like) from histology tiles, using patient-wise splits and out-of-fold evaluation.

## Engineering Approach

The label belongs to the patient and is shared by every tile of that patient's slide. Accuracy alone is misleading because LumA is the majority class. The official metric is therefore patient-level macro F1 after soft voting.

The recorded protocol uses:

- 190 patients and 190 slides from TCGA-BRCA sites A2 and E2
- tissue QC at 80 percent, then a tumor filter
- five-fold cross-validation stratified by subtype and site
- ImageNet CNNs and a frozen Phikon probe
- soft voting from tile softmax scores to a patient decision

## Results

Official patient-level soft-voting table from the thesis:

| Model | Accuracy | Macro F1 | 95% CI |
|---|---|---|---|
| Phikon | 0.474 | 0.331 | [0.263, 0.400] |
| EfficientNet-B3 | 0.374 | 0.300 | [0.233, 0.358] |
| VGG19 | 0.484 | 0.270 | [0.222, 0.318] |
| DenseNet-161 | 0.468 | 0.258 | [0.212, 0.304] |
| ResNet-50 | 0.384 | 0.256 | [0.199, 0.312] |
| Always LumA | 0.479 | 0.130 | [0.116, 0.143] |

Phikon has the highest patient-level macro F1 in this table. VGG19 has the highest accuracy, close to the majority-class baseline. These numbers are research metrics, not a clinical claim.

![Five-fold patient split](figures/distribuicao_folds.png)

![CNN training curves across five folds](figures/01_curvas_treino.png)

![Out-of-fold test metrics](figures/03_teste_oof.png)

![Phikon patient-level confusion matrix](figures/matriz_paciente_oof_phikon.png)

## Files

```
.
├── README.md
├── docs/
│   ├── FilipeBudin_TCC2.pdf
│   └── NOTEBOOKS_E_LIBS.md
└── figures/
    ├── 01_curvas_treino.png
    ├── 03_teste_oof.png
    ├── distribuicao_folds.png
    └── matriz_paciente_oof_phikon.png
```

`NOTEBOOKS_E_LIBS.md` is the original Portuguese pipeline note from the academic working copy. The thesis PDF is the full written report.

## How to Read / Reproduce

- Open `docs/FilipeBudin_TCC2.pdf` for the complete method, results, and discussion.
- The figures in this folder are the same result plots used in the written thesis.
- Retraining requires the original TCGA-BRCA tiles, the PAM50 working tree, and a CUDA GPU. Those assets are not in this repository.

## Limitations

- Tile images, checkpoints, and patient identifiers are not published here.
- UNI training was incomplete in the academic report and is not part of the official table.
- The work is a research classifier. It is not a diagnostic device.

## References

- The Cancer Genome Atlas Breast Invasive Carcinoma collection (TCGA-BRCA)
- Thesis: Filipe da Costa Budin, UTFPR, *Aplicação de Métodos de Deep Learning para a Classificação de Imagens de Tumores*
