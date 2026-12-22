# Tomografia computadorizada — reconstrução volumétrica

## Apresentação

Este repositório contém o código de reconstrução 3D a partir de uma série DICOM, com exportação de volume, cortes ortogonais, MIP e isosuperfície.

A série DICOM usada para gerar as figuras locais de `output/` não está versionada. Sem os arquivos `.dcm`, os scripts de reconstrução não reproduzem essas figuras.

## Objetivo

Ler uma série DICOM de TC, converter os pixels para unidades Hounsfield, reconstruir o volume e gerar cortes, MIP, isosuperfície e, em etapa seguinte, um GIF de rotação 3D.

## Tecnologias

| Item | Evidência |
|---|---|
| Python | `reconstruir_volume_3d.py`, `gerar_gif_3d.py` |
| pydicom | leitura da série `.dcm` |
| NumPy, SciPy | volume, `zoom` |
| scikit-image | `marching_cubes` |
| Matplotlib | cortes, MIP e superfície |
| PyVista / VTK | GIF 3D |
| Pillow, imageio | leitura de JPG e dependências declaradas |
| CuPy | caminho opcional em `gerar_gif_3d.py` |

`requirements.txt`:

```
pydicom>=2.4
numpy>=1.24
matplotlib>=3.7
scikit-image>=0.21
scipy>=1.10
imageio>=2.31
pillow>=10.0
pyvista>=0.43
```

CuPy não está em `requirements.txt`.

Na TC, cada corte DICOM armazena pixels que precisam de `RescaleSlope` e `RescaleIntercept` para chegar à escala de Hounsfield (HU). O empilhamento segue `ImagePositionPatient` no eixo Z, ou `InstanceNumber` quando a posição não existe.

`reconstruir_volume_3d.py` aplica janela cerebral `WL = 40 HU` e `WW = 80 HU` nos cortes e no MIP. A isosuperfície usa marching cubes no nível padrão de 200 HU, após redução de resolução no plano XY.

`gerar_gif_3d.py` monta um GIF de rotação com PyVista, a partir de JPG numerados, do `.npz` reconstruído ou da série DICOM. O GIF não está neste repositório; `.gif` está no `.gitignore`.

## Arquitetura

```mermaid
flowchart LR
    A[Série DICOM .dcm] --> B[Ordenar por posição Z]
    B --> C[HU = pixel * slope + intercept]
    C --> D[volume .npy / .npz]
    C --> E[Cortes axial, sagital, coronal]
    C --> F[MIP no eixo Z]
    C --> G[Marching cubes 200 HU]
    D --> H[gerar_gif_3d.py]
    G --> H
```

| Etapa | Arquivos |
|---|---|
| Entrada prevista pelo código | pasta com `.dcm`; o padrão do script é `Computed Tomography (CT) of the Brain/files/tumor` |
| Processamento | `reconstruir_volume_3d.py`, `gerar_gif_3d.py` |
| Saída local | `output/tumor_cortes_ortogonais.png`, `output/tumor_mip.png`, `output/tumor_superficie_3d.png` |

A pasta padrão do script **não existe** neste repositório. Para reconstruir, é preciso informar `--pasta`.

```
.
├── reconstruir_volume_3d.py
├── gerar_gif_3d.py
└── requirements.txt
```

As figuras de `output/`, a pasta de classificação COVID-19 e as imagens ilustrativas de RM e do tomógrafo permanecem na cópia local. Elas ficam de fora desta publicação até a confirmação de origem e permissão.

## Resultados

O código implementa conversão DICOM → HU, ordenação por posição do paciente, janela 40/80 HU, MIP axial e isosuperfície em 200 HU.

As figuras geradas localmente indicam axial em `z = 42`, sagital em `y = 256` e coronal em `x = 256`. Isso implica um volume com pelo menos 85 cortes e 512 pixels nos eixos Y e X. O arquivo `.npy` correspondente não está versionado, então o shape completo não pôde ser relido. Essas figuras não estão neste repositório publicado.

Limitações:

- série DICOM, volumes `.npy`/`.npz` e GIFs não estão no repositório
- o caminho padrão dos scripts aponta para uma pasta inexistente
- não há relatório PDF/DOCX versionado neste diretório
- não há script de treinamento de classificação neste repositório

## Execução

```bash
pip install -r requirements.txt
```

Reconstrução, informando a pasta real dos DICOM:

```bash
python reconstruir_volume_3d.py --pasta "caminho/para/os/dicom"
```

Opções existentes no script:

```bash
python reconstruir_volume_3d.py --pasta "caminho/para/os/dicom" --saida output --prefixo tumor --nivel-hu 200
python reconstruir_volume_3d.py --pasta "caminho/para/os/dicom" --sem-superficie
```

GIF 3D, depois que `output/tumor_volume.npz` existir:

```bash
python gerar_gif_3d.py --fonte npz --volume output/tumor_volume.npz
python gerar_gif_3d.py --fonte dicom --pasta-dicom "caminho/para/os/dicom"
python gerar_gif_3d.py --fundo branco
```

O padrão de `gerar_gif_3d.py` é `--fonte jpg`. Essa pasta de JPG também não está no repositório.

Nesta máquina, `pydicom` não estava instalado no interpretador usado para a auditoria. Os comandos acima são os definidos pelos scripts; a reconstrução não foi reexecutada aqui porque faltam o pacote e os DICOM.

## Licença

A licença MIT ainda não foi aplicada neste repositório. O nome do titular e a confirmação formal de autoria estão pendentes.

Figuras de COVID-19, imagens ilustrativas de terceiros e reconstruções da série DICOM de origem ainda não confirmada não fazem parte desta publicação.
