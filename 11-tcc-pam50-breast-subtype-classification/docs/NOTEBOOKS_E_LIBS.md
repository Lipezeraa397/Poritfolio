# Notebooks e bibliotecas do Projeto PAM50

O projeto classifica subtipos PAM50 de câncer de mama (Basal, Her2, LumA, LumB e Normal) a partir de tiles histológicos TCGA-BRCA dos sítios A2 e E2. Os tiles já vêm recortados e normalizados por Macenko (DeepMED). O rótulo é do paciente e vale para todos os tiles dele.

O contrato científico está em `configs/default.yaml`: semente 42, cinco classes, split por paciente, QC de tecido ≥ 80%, filtro tumoral, 40 épocas, voto mole e probes congelados. O notebook só chama uma função. A lógica mora em `lib/`. Cada etapa grava os seus artefactos em `results/` e, se o trabalho já estiver feito, reutiliza o que existe em vez de retreinar.

A métrica-rainha é o **F1-macro no paciente** (`metric_queen: f1_macro_patient`). O protocolo oficial é validação cruzada de 5 folds. Cada paciente entra no teste de exatamente um fold. As predições desses testes, concatenadas, formam a estimativa out-of-fold (OOF) da coorte inteira.

Os números de cada etapa estão no parágrafo **Resultado** do notebook correspondente. Saem dos CSV e JSON já gravados em `results/` (coorte de 190 pacientes, treino na GTX 1080). O F1 e a acurácia estão arredondados a 3 casas decimais; o ficheiro citado guarda o valor completo.

## Ordem do pipeline

```text
00 config/hardware
        ↓
01 manifesto + QC de tecido          → tiles_manifest_qc.csv
        ↓
02 split por paciente                → folds.csv  (+ hold-out só para comparação)
        ↓
12 extração BCSS (pode correr antes) → ext_bcss_tiles/
        ↓
03 filtro tumoral                    → tiles_manifest_tumor.csv   (universo tumor_f5)
        ↓
04 CNNs ImageNet  ─┐
05 Phikon probe   ─┼─ um treino por fold → predicoes_tile_oof.csv
051 UNI probe     ─┘
        ↓
06 voto mole no paciente             → TABELA_OFICIAL_PACIENTE.csv
        ↓
07 Venn, Grad-CAM, embeddings
08 fundos sintéticos só no teste
09 MIL (apêndice, rótulo no paciente)
11 curvas agregadas dos 5 folds
13 curvas de hardware dos treinos
        ↓
10 laudo PDF + HTML a partir do que já está em results/
```

As etapas 07, 08, 09, 11 e 13 leem checkpoints e CSVs. Nenhuma delas altera o treino oficial.

---

## Notebooks

Todos os notebooks resolvem a raiz do projeto (a pasta que contém `lib/`), põem essa pasta no `sys.path`, chamam `load_cfg()` e depois a função da etapa. O perfil de hardware impresso no início vem da detecção da CPU e da GPU.

### `00_config_hardware.ipynb` — config e hardware

**O que faz.** Detecta a máquina, escolhe o perfil do YAML e grava `results/hardware_profile.json`.

**Como faz.** `lib.common.load_cfg()` lê `configs/default.yaml`, lê CPU (WMI no Windows), GPU (`nvidia-smi`) e RAM (`psutil`), e casa o texto com `profiles.*.match`. Os três perfis são `i7_13650hx_rtx4050`, `r9_9900x_gtx1080` e `i7_3820_rtx5060`. Com `hardware_profile: auto` o casamento é automático; dá para forçar um nome. `run_config()` aplica a semente, liga AMP/TF32 conforme o perfil, valida as chaves marcadas como fixas e aborta se o YAML contradisser o código (por exemplo `background.on_folds: false` com validação cruzada). `effective_batches()` mostra o batch efetivo de cada CNN: micro-batch × acumulação de gradiente. Na RTX 4050 (6 GB) o micro-batch cai e a acumulação recupera o efetivo das máquinas de 8 GB, para o protocolo continuar comparável.

**Resultado.** Os treinos medidos abaixo (etapas 04 e 05) correram no perfil `r9_9900x_gtx1080`: Ryzen 9 9900X e GTX 1080. O uso da máquina durante esses treinos está na etapa 13.

### `01_dados_qc.ipynb` — dados e QC de tecido

**O que faz.** Indexa os tiles JPEG de A2 e E2 e mantém só os que têm pelo menos 80% de tecido. Grava `results/manifests/tiles_manifest_qc.csv`.

**Como faz.** `lib.qc.run_qc()` junta as tabelas clínicas e de lâmina (`TCGA-BRCA-A2-CLINI.csv`, `TCGA-BRCA-E2-CLINI.csv` e os `_SLIDE.csv`), normaliza o rótulo PAM50 para `BRCA.Basal`, `BRCA.Her2`, `BRCA.LumA`, `BRCA.LumB` e `BRCA.Normal`, e extrai `patient_id` do caminho (`TCGA-XX-XXXX`). O QC em si corre em processos separados (`lib.qc_white_worker`): abre o JPEG em draft de 128 px, converte para luminância, conta pixels com luma ≥ 230 como branco e define `tissue_ratio = 1 − white_ratio`. O tile fica se `tissue_ratio ≥ 0.80`. JPEG ilegível volta com `ok=False`, para não ser confundido com um tile legitimamente todo branco. As versões de NumPy e Pillow estão pinadas em `requirements.txt` porque o resize bilinear muda a fração no terceiro decimal e pode mover a fronteira dos 80%. O notebook mostra exemplos mantidos e descartados.

**Resultado** (`results/manifests/qc/qc_summary.json`). De 482.958 tiles, 382.436 ficaram (79,19%) e 100.522 saíram. Nenhum JPEG falhou a leitura. Os 190 pacientes e as 190 lâminas continuam todos representados.

| Sítio | Tiles lidos | Mantidos | Percentagem |
|---|---:|---:|---:|
| A2 | 268.838 | 218.737 | 81,36% |
| E2 | 214.120 | 163.699 | 76,45% |
| Total | 482.958 | 382.436 | 79,19% |

Pacientes por classe e sítio, depois do QC:

| Classe | A2 | E2 | Total |
|---|---:|---:|---:|
| LumA | 44 | 47 | 91 |
| Basal | 23 | 15 | 38 |
| LumB | 19 | 11 | 30 |
| Normal | 7 | 12 | 19 |
| Her2 | 7 | 5 | 12 |
| Total | 100 | 90 | 190 |

Tiles mantidos por classe: Basal 72.923 (79,52%), Her2 27.212 (84,14%), LumA 185.302 (78,33%), LumB 64.085 (79,43%), Normal 32.914 (78,97%).

### `02_split.ipynb` — split por paciente

**O que faz.** Parte os pacientes em 5 folds estratificados. Grava `results/manifests/folds.csv`, `folds_by_label.csv` e a figura `folds_pacientes_pam50.png`. Também grava `split_holdout.csv` (70/15/15), usado só para comparar com a pipeline antiga A2E2.

**Como faz.** `lib.split.run_split()` trabalha na unidade `patient_id`. Um tile nunca muda de split sozinho: ou o paciente inteiro está num conjunto, ou não está. `StratifiedGroupKFold` (scikit-learn) faz os 5 folds estratificados por PAM50 × sítio. Dentro do treino de cada fold, um sorteio próprio reserva cerca de 15% para validação, estrato a estrato, sem esvaziar o estrato de origem. A etapa aborta se alguma classe presente no treino do fold ficar de fora da validação. Depois de montar a tabela, `assert_patient_exclusive_splits` confirma que nenhum paciente aparece em dois conjuntos ao mesmo tempo. A chave `splits.protocol` decide o que as etapas 04–08 consomem. O valor oficial é `cross_validation`.

**Resultado** (`results/manifests/split_summary.json`). 190 pacientes, semente 42, estratificação PAM50 × sítio. Cada paciente é teste em exatamente um fold. A validação de cada fold cobre as 5 classes. Nenhum `patient_id` aparece em dois conjuntos.

| Fold | Treino | Validação | Teste |
|---|---:|---:|---:|
| 0 | 129 | 23 | 38 |
| 1 | 130 | 22 | 38 |
| 2 | 128 | 24 | 38 |
| 3 | 127 | 25 | 38 |
| 4 | 129 | 23 | 38 |

### `12_extrair_bcss.ipynb` — extração dos tiles do BCSS

**O que faz.** Baixa o dataset Breast Cancer Semantic Segmentation (MedOtter/BCSS) e recorta janelas puras de tumor e de não-tumor. Saída: `results/cascata/ext_bcss_tiles/tumor/`, `nao_tumor/` e `manifest.csv`. Se a extração já existir, só relê o manifesto. `force=True` refaz.

**Como faz.** `lib.bcss_filter.extract_bcss()` percorre as ROIs do Hugging Face. Pacientes `TCGA-A2-` e `TCGA-E2-` são ignorados, porque são a coorte que o filtro depois vai pontuar: treiná-lo neles vazaria tecido. Cada ROI é varrida com janela de 224 px e passo de 112. Na máscara, os códigos 0 e 7 não entram na fração. Tumor é a fração dos códigos 1 (tumor) e 20 (DCIS) ≥ 70%, com pelo menos 80% da janela válida. Não-tumor é essa fração < 15%. O meio do caminho é descartado. A última célula do notebook monta uma figura de exemplo (sítios A1, A7, AR, EW, BH, OL) para o escrito.

A etapa 03 chama esta extração sozinha quando o checkpoint do filtro ainda não existe. O notebook 12 existe para correr a extração à parte e inspecionar os tiles.

**Resultado** (`results/cascata/ext_bcss_tiles/_extract_done.json`), fonte `MedOtter/BCSS`. Das 151 ROIs, 34 foram excluídas por serem A2 ou E2. Das 148.413 janelas, 22.624 ficaram no meio (nem tumor puro nem fundo puro) e 84.455 foram gravadas: 35.405 tumor e 49.050 não-tumor, de 117 pacientes. O split interno do filtro é 81 / 17 / 19 pacientes (56.563 / 9.788 / 18.104 tiles).

### `03_filtro_tumoral.ipynb` — filtro tumoral

**O que faz.** Pontua cada tile do QC com a probabilidade de ser tumor e monta o universo oficial de treino, `tumor_f5`, em `results/manifests/tiles_manifest_tumor.csv`.

**Como faz.** `lib.tumor.run_tumor_filter()` pede o checkpoint a `lib.bcss_filter.ensure_tumor_checkpoint()`. Se `results/cascata/checkpoints/resnet18_tumor.pt` não existir, essa função treina uma ResNet-18 binária (ImageNet → cabeça de 2 classes) nos tiles do BCSS: AdamW, pesos de classe, early stopping, limiar de Youden no conjunto de validação gravado em `threshold.json`. O Youden é o ponto da curva ROC que maximiza sensibilidade + especificidade − 1.

Com o checkpoint pronto, cada tile do QC passa pela rede (softmax da classe tumor). Fica quem tem `p_tumor ≥ limiar`. As pontuações ficam em cache (`p_tumor_cache.csv`) para não rescorear tudo numa segunda corrida. Se um paciente perder todos os tiles, o saco ficaria vazio e ele sairia do estudo: nesse caso a etapa devolve **todos** os tiles QC desse paciente e marca `restored_qc=True`. O notebook mostra as curvas de treino do filtro e o histograma de `p_tumor`.

**Resultado** (`results/cascata/checkpoints/threshold.json` e `results/manifests/tumor/tumor_summary.json`). O checkpoint escolhido é o da época 4. O limiar de Youden, medido na validação do BCSS, ficou em **0,923**.

| Conjunto BCSS | n | AUC | Acurácia | Acurácia balanceada | F1 |
|---|---:|---:|---:|---:|---:|
| Validação | 9.788 | 0,982 | 0,937 | 0,933 | 0,921 |
| Teste | 18.104 | 0,982 | 0,944 | 0,934 | 0,925 |

Matriz de teste do filtro, na ordem não-tumor / tumor: 10.827 verdadeiros não-tumor, 265 falsos tumor, 754 falsos não-tumor, 6.258 verdadeiros tumor.

Na coorte do TCC, dos 382.436 tiles do QC, 41.122 passaram o limiar. A restauração de saco vazio devolveu os tiles de 3 pacientes e o universo `tumor_f5` fechou em **43.194 tiles** e os mesmos 190 pacientes. Tiles por classe nesse universo: Basal 5.286, Her2 3.059, LumA 25.204, LumB 7.448, Normal 2.197. Os três pacientes restaurados são `TCGA-E2-A15I` e `TCGA-E2-A1L7` (Normal) e `TCGA-E2-A1LE` (Her2).

### `04_treino_cnns.ipynb` — quatro CNNs ImageNet

**O que faz.** Faz fine-tune de ResNet-50, EfficientNet-B3, DenseNet-161 e VGG-19, uma vez por fold. Saída: `results/checkpoints/<modelo>/fold<k>/` ( `best.pt`, `last.pt`, painel de figuras, `training_history.csv`, `system_health.csv`) e, quando os cinco folds existem, `predicoes_tile_oof.csv`.

**Como faz.** `lib.train_cnn.run_train_cnn()` lê o universo tumoral, aplica o fold (`lib.split.apply_fold`) e, para cada rede, chama `train_one_model`. `lib.models.build_model()` carrega o backbone do torchvision com pesos ImageNet e troca o classificador por `Linear → ReLU → Dropout(0.4) → Linear(512 → 5)`. A ResNet-50 usa `IMAGENET1K_V2`; as outras, `IMAGENET1K_V1`. O otimizador é AdamW com duas taxas: o backbone a 10% do `lr` (5e-5) e a cabeça na taxa cheia, weight decay 0.03. O scheduler é `CosineAnnealingWarmRestarts` com `T_0 = 10`. O desbalanceamento entra como peso de classe na cross-entropy (`compute_class_weights`), calculado sobre os pacientes do treino daquele fold.

O loop é `lib.engine.fit`: AMP em FP16, acumulação de gradiente até o batch efetivo do perfil, resume a partir de `last.pt`. A cada época mede perda, acurácia e F1 no tile e, na validação, o F1-macro **no paciente** (voto mole dos tiles daquele paciente). O `best.pt` é o de maior `val_f1_patient`. No fim do fold o teste gera o CSV de predições (caminho, paciente, classe verdadeira, classe prevista e as cinco probabilidades). `consolidate_oof_predictions` junta os cinco CSVs de teste. Um fold já completo (épocas atingidas e predições presentes) é reutilizado. `only_folds=[0, 1]` divide o trabalho entre sessões; `extra_epochs` continua; `force=True` recomeça.

Durante o `fit`, `lib.hw_monitor.TrainingHwMonitor` amostra a máquina a cada 5 s. O agregado da etapa vai para `results/relatorios/hardware_04_cnn.*`. O painel visual de cada fold (curvas, matrizes, F1 por classe) é `lib.train_panel`.

Augmentação, em `lib.datasets.build_transforms`, só no treino: flip horizontal, flip vertical, rotação de k×90° e color jitter leve. Não há `RandomResizedCrop`: o tile DeepMED já é o recorte. Treino, validação e teste oficial usam normalização ImageNet. Fundo sintético não entra aqui.

**Resultado.** As quatro redes completaram 5 folds × 40 épocas. O `best.pt` de cada fold é a época de maior F1-macro de paciente na validação (`train_summary.json` de cada fold). O F1 abaixo é esse valor de validação, não o da tabela oficial: a validação muda de fold para fold, e o número que vai ao escrito é o OOF da etapa 06.

| Modelo | Fold 0 | Fold 1 | Fold 2 | Fold 3 | Fold 4 |
|---|---:|---:|---:|---:|---:|
| ResNet-50 | 0,399 (ép. 15) | 0,432 (ép. 1) | 0,417 (ép. 15) | 0,340 (ép. 7) | 0,398 (ép. 4) |
| EfficientNet-B3 | 0,425 (ép. 28) | 0,347 (ép. 4) | 0,337 (ép. 17) | 0,486 (ép. 3) | 0,405 (ép. 4) |
| DenseNet-161 | 0,412 (ép. 11) | 0,279 (ép. 32) | 0,453 (ép. 7) | 0,504 (ép. 40) | 0,312 (ép. 2) |
| VGG-19 | 0,339 (ép. 16) | 0,270 (ép. 21) | 0,367 (ép. 31) | 0,427 (ép. 3) | 0,250 (ép. 4) |

No teste OOF, em tile (`results/figuras/11_agregado/teste_oof_resumo.csv`, 43.194 tiles): ResNet-50 F1 0,260 e acurácia 0,404; EfficientNet-B3 F1 0,254 e acurácia 0,387; DenseNet-161 F1 0,289 e acurácia 0,488; VGG-19 F1 0,258 e acurácia 0,472. O F1 de paciente correspondente está na etapa 06.

### `05_phikon_probe.ipynb` — probe Phikon

**O que faz.** Treina uma cabeça linear em cima do Phikon congelado, um ViT-B de patologia (`owkin/phikon`, 768 dimensões no token CLS). Mesma disciplina da etapa 04: um probe por fold, checkpoint por `val_f1_patient`, OOF em `results/checkpoints/phikon/predicoes_tile_oof.csv`.

**Como faz.** `lib.train_probe.run_train_probe()` monta `FrozenEncoderProbe`. O encoder vem do Hugging Face (`transformers`). Todos os parâmetros do backbone ficam com `requires_grad=False`, e o `forward` aborta se algum voltar a treinar. A única camada treinável é `Linear(768 → 5)`. A taxa é 1e-3 (só a cabeça aprende). O tile é reencodado a cada época, com a mesma augmentação das CNNs (`cache_embeddings: false`). Ligar o cache extrairia o CLS uma vez, sem augment, e treinaria só a cabeça: é mais rápido e **não** é o mesmo número. O hardware do treino vai para `results/relatorios/hardware_05_phikon.*`.

**Resultado.** Os cinco folds completaram 40 épocas. F1-macro de paciente na validação, na época gravada em `best.pt`: fold 0 = 0,527 (época 31), fold 1 = 0,382 (época 9), fold 2 = 0,324 (época 5), fold 3 = 0,510 (época 28), fold 4 = 0,439 (época 2). No teste OOF de tile, F1 0,309 e acurácia 0,488, em 43.194 tiles. No paciente, o Phikon é o maior F1-macro da tabela oficial: **0,331** (IC 95% 0,263–0,400).

### `051_uni_probe.ipynb` — probe UNI v1

**O que faz.** Repete o protocolo do Phikon com o UNI v1 (`MahmoodLab/UNI`, ViT-L/16, token CLS de 1024 dimensões, Chen et al., Nature Medicine 2024). Saída em `results/checkpoints/uni/`.

**Como faz.** A mesma `lib.train_probe`, pela função `run_train_uni`. A diferença é a carga do encoder: o repositório é gated, os pesos entram pelo `timm` (`vit_large_patch16_224`, `num_classes=0`) a partir do cache Hugging Face, e exige `HF_TOKEN` na primeira descarga. O batch efetivo acompanha o do Phikon; o micro-batch é menor porque o ViT-L ocupa mais VRAM (na 1080, 4×4 = 16; na 4050, 1×8 = 8). Hardware em `results/relatorios/hardware_051_uni.*`.

**Resultado.** Só o fold 0 tem treino concluído, e parou em 10 épocas, abaixo das 40 do protocolo. Não há `predicoes_tile_oof.csv` e o UNI não entra na tabela oficial. Nesse único fold, o `best.pt` é a época 5, com F1 de paciente na validação 0,412. No teste desse fold (38 pacientes, 11.360 tiles): F1 de paciente 0,339, acurácia de paciente 0,553, F1 de tile 0,308, acurácia de tile 0,660.

### `06_voto_paciente.ipynb` — voto mole e tabela oficial

**O que faz.** Converte as predições de tile em uma decisão por paciente e grava a tabela que vai ao escrito: `results/relatorios/TABELA_OFICIAL_PACIENTE.csv`, mais a matriz de confusão, o intervalo bootstrap e a dispersão entre folds.

**Como faz.** `lib.aggregate.run_aggregate()` lê o `predicoes_tile_oof.csv` de cada modelo e confere se cada caminho pertence ao universo e ao split de teste declarados. `soft_vote` agrupa por `patient_id`, tira a média das softmax e faz argmax. O voto majoritário (moda dos `y_pred`) é gravado ao lado, só para comparação. A métrica oficial usa `y_pred_soft`. Entram também o baseline “sempre LumA” (a classe mais frequente), o bootstrap de 1000 reamostras **de pacientes** (IC 95% do F1-macro) e o desvio do F1 entre os cinco folds. Pacientes restaurados pelo filtro (`restored_qc`) saem numa tabela à parte, para o escrito poder dizer quantos entraram com tiles que o limiar tinha descartado.

**Resultado** (`results/relatorios/TABELA_OFICIAL_PACIENTE.csv`). Voto mole, 190 pacientes, protocolo OOF de 5 folds. O F1 está arredondado a 3 casas; o CSV guarda a precisão completa. O intervalo é o percentil 2,5–97,5 do bootstrap de pacientes.

| Modelo | Acurácia | F1-macro | IC 95% | Média ± dp entre folds |
|---|---:|---:|---|---|
| Sempre LumA | 0,479 | 0,130 | 0,116–0,143 | — |
| ResNet-50 | 0,384 | 0,256 | 0,199–0,312 | 0,246 ± 0,041 |
| EfficientNet-B3 | 0,374 | 0,300 | 0,233–0,358 | 0,282 ± 0,033 |
| DenseNet-161 | 0,468 | 0,258 | 0,212–0,304 | 0,257 ± 0,037 |
| VGG-19 | 0,484 | 0,270 | 0,222–0,318 | 0,263 ± 0,074 |
| Phikon | 0,474 | **0,331** | 0,263–0,400 | 0,327 ± 0,037 |

F1 por classe, no mesmo voto mole:

| Modelo | Basal | Her2 | LumA | LumB | Normal |
|---|---:|---:|---:|---:|---:|
| Sempre LumA | 0,000 | 0,000 | 0,648 | 0,000 | 0,000 |
| ResNet-50 | 0,427 | 0,091 | 0,580 | 0,143 | 0,039 |
| EfficientNet-B3 | 0,500 | 0,148 | 0,506 | 0,196 | 0,147 |
| DenseNet-161 | 0,427 | 0,000 | 0,690 | 0,174 | 0,000 |
| VGG-19 | 0,463 | 0,000 | 0,663 | 0,222 | 0,000 |
| Phikon | 0,587 | 0,190 | 0,622 | 0,140 | 0,118 |

O voto majoritário muda pouco o F1-macro: ResNet-50 0,255, EfficientNet-B3 0,313, DenseNet-161 0,258, VGG-19 0,266, Phikon 0,332. Na EfficientNet-B3 o majoritário supera o voto mole (0,313 contra 0,300). A métrica citada no escrito continua a ser o voto mole.

F1-macro de paciente em cada fold de teste (`TABELA_POR_FOLD.csv`, 38 pacientes por fold):

| Modelo | 0 | 1 | 2 | 3 | 4 |
|---|---:|---:|---:|---:|---:|
| ResNet-50 | 0,218 | 0,280 | 0,190 | 0,281 | 0,262 |
| EfficientNet-B3 | 0,273 | 0,277 | 0,340 | 0,259 | 0,264 |
| DenseNet-161 | 0,291 | 0,254 | 0,255 | 0,287 | 0,199 |
| VGG-19 | 0,371 | 0,203 | 0,294 | 0,256 | 0,188 |
| Phikon | 0,350 | 0,376 | 0,317 | 0,281 | 0,310 |

Dos 3 pacientes restaurados pelo filtro, as quatro CNNs erram os três. O Phikon acerta 1 em 3 (acurácia 0,333). Retirá-los muda o F1-macro oficial em menos de um centésimo: Phikon passa de 0,331 para 0,325 (`TABELA_RESTORED_QC.csv`).

### `07_venn_gradcam.ipynb` — concordância, Grad-CAM e embeddings

**O que faz.** Mede onde as quatro CNNs e o Phikon concordam, desenha Grad-CAM em tiles escolhidos e projeta embeddings do teste. Tudo em inferência. Saída em `results/relatorios/venn/`, `gradcam/` e `certeza/`.

**Como faz.** `lib.explain.run_explain()` alinha os CSVs de predição pelo caminho do tile e marca acerto (`ok_<modelo>`). As quatro CNNs geram 16 regiões (2⁴): cada região é uma máscara de quem acertou. A “família ImageNet” é a regra `any`: a família acertou se **qualquer** CNN acertou. O quociente com o Phikon tem quatro casas: `neither`, `imagenet_only`, `phikon_only` e `both`. Figuras de Venn 2⁴, UpSet, Venn de duas famílias e heatmaps de Jaccard/kappa saem em matplotlib puro, sem `matplotlib-venn`.

O Grad-CAM roda no tile, com alvo igual à classe PAM50 verdadeira, na última convolução útil de cada CNN (ResNet: `layer4[-1].conv3`; VGG: última `Conv2d`; DenseNet: `features.norm5`; EfficientNet: último bloco de `features`). O mapa é a combinação linear das ativações pelos gradientes médios no espaço, passada por ReLU e normalizada. A DenseNet tem o forward remendado para a ReLU não ser in-place, senão o hook de gradiente quebra. Não há Grad-CAM na lâmina inteira. O overlay na thumbnail da lâmina é um retângulo na borda do tile. A amostragem padrão pede tiles da região `both` (CNN e Phikon acertaram), um por classe.

A extração de features tira o vetor de 512 da cabeça das CNNs e o CLS dos probes, nos tiles de teste, e mede a coesão intra-grupo pelo cosseno médio. A projeção 2D usa UMAP se `umap-learn` estiver instalado; sem ele, cai para PCA.

**Resultado**, sobre os 43.194 tiles do OOF. Família ImageNet (qualquer CNN acerta) contra Phikon (`PARTICAO_FAMILIA.csv`):

| Região | Tiles | Percentagem |
|---|---:|---:|
| Os dois erram | 12.192 | 28,23% |
| Só a família ImageNet acerta | 9.909 | 22,94% |
| Só o Phikon acerta | 2.108 | 4,88% |
| Os dois acertam | 18.985 | 43,95% |

Nas 16 regiões das quatro CNNs, o bit da máscara segue a ordem ResNet-50, EfficientNet-B3, DenseNet-161, VGG-19, e 1 significa acerto (`REGION_COUNTS_16.csv`). As quatro acertam juntas em 9.334 tiles (21,61%, máscara `1111`). Nenhuma acerta em 14.300 (33,11%, `0000`).

| Máscara | Tiles | % | Máscara | Tiles | % |
|---|---:|---:|---|---:|---:|
| 0000 | 14.300 | 33,11 | 1000 | 1.315 | 3,04 |
| 0001 | 2.184 | 5,06 | 1001 | 808 | 1,87 |
| 0010 | 2.163 | 5,01 | 1010 | 946 | 2,19 |
| 0011 | 2.520 | 5,83 | 1011 | 2.256 | 5,22 |
| 0100 | 1.266 | 2,93 | 1100 | 691 | 1,60 |
| 0101 | 680 | 1,57 | 1101 | 852 | 1,97 |
| 0110 | 880 | 2,04 | 1110 | 1.267 | 2,93 |
| 0111 | 1.732 | 4,01 | 1111 | 9.334 | 21,61 |

Certeza entre as CNNs (`CERTAINTY_COUNTS.csv`): 3 ou 4 redes acertam em 15.441 tiles (35,75%); o grupo discordante tem 13.453 (31,15%); nenhuma acerta em 14.300 (33,11%). Desses 15.441 de alta certeza, 12.861 são LumA.

Cosseno médio intra-grupo, todas as classes juntas (`HOMOGENEIDADE_COSSENO.csv`):

| Modelo | 3–4 CNNs certas | Discordante | Nenhuma certa |
|---|---:|---:|---:|
| ResNet-50 | 0,573 | 0,547 | 0,534 |
| EfficientNet-B3 | 0,489 | 0,444 | 0,435 |
| DenseNet-161 | 0,522 | 0,499 | 0,489 |
| VGG-19 | 0,361 | 0,301 | 0,296 |
| Phikon | 0,492 | 0,402 | 0,404 |

Jaccard dos acertos, o par mais próximo é DenseNet-161 com VGG-19 (0,618). O Phikon fica entre 0,512 (EfficientNet-B3) e 0,583 (DenseNet-161).

### `08_fundos.ipynb` — testes de fundo

**O que faz.** Mede se o modelo usa o tecido ou se aprendeu atalho no fundo da lâmina. Roda só no teste, sem retreinar. Grava `results/relatorios/background_tests.csv`.

**Como faz.** `lib.backgrounds.run_backgrounds()` carrega o `best.pt` de cada fold e infere o teste daquele fold três vezes, trocando o fundo na hora (`BackgroundTransform`). Pixel de fundo é luma < 207. Os modos são:

- `gaussian`: ruído N(128, 40), semente estável derivada do caminho do ficheiro;
- `blur`: desfoque gaussiano de raio 12 no fundo;
- `black`: fundo preto.

Treino, validação e teste oficial continuam com fundo `none`. No protocolo de validação cruzada os cinco folds são concatenados antes do voto mole; usar um único checkpoint na coorte inteira misturaria pacientes de treino. A comparação com o teste limpo é um McNemar pareado no paciente: conta os casos em que um acerta e o outro erra e tira o p-valor do teste binomial exato (`scipy.stats.binomtest`). O χ² com correção fica registrado ao lado e só é considerado válido com pelo menos 25 discordantes. Os p-valores da família (modelos × fundos) passam por Holm–Bonferroni.

**Resultado** (`FUNDOS_TESTE_PACIENTE.csv` e `FUNDOS_MCNEMAR_PACIENTE.csv`). F1-macro de paciente, 190 pacientes. O modo `none` é uma inferência nova, por isso o terceiro decimal pode diferir da tabela oficial da etapa 06.

| Modelo | Sem fundo | Gaussiano | Desfoque | Preto |
|---|---:|---:|---:|---:|
| ResNet-50 | 0,253 | 0,244 | 0,236 | 0,175 |
| EfficientNet-B3 | 0,313 | 0,243 | 0,217 | 0,189 |
| DenseNet-161 | 0,263 | 0,220 | 0,251 | 0,098 |
| VGG-19 | 0,270 | 0,245 | 0,239 | 0,143 |
| Phikon | 0,331 | 0,147 | 0,270 | 0,234 |

McNemar do paciente contra o teste sem fundo. `p` é o binomial exato; Holm ajusta os 15 testes. Quatro comparações ficam abaixo de 0,05 depois do ajuste:

| Modelo | Fundo | Discordantes | p exato | p de Holm |
|---|---|---:|---:|---:|
| EfficientNet-B3 | gaussiano | 51 | 5,7×10⁻⁵ | 6,8×10⁻⁴ |
| DenseNet-161 | preto | 88 | 9,2×10⁻⁷ | 1,3×10⁻⁵ |
| VGG-19 | preto | 81 | 5,2×10⁻⁷ | 7,8×10⁻⁶ |
| Phikon | gaussiano | 100 | 1,7×10⁻⁶ | 2,2×10⁻⁵ |

Nas outras onze comparações o Holm fica acima de 0,05. O χ² com correção é válido em todas: cada par tem pelo menos 30 discordantes.

### `09_mil.ipynb` — multiple instance learning (apêndice)

**O que faz.** Classifica o paciente direto, com um saco de tiles, em vez de votar tile a tile. Não substitui as CNNs nem a tabela oficial. Grava `results/relatorios/MIL_PACIENTE.csv`.

**Como faz.** `lib.mil.run_mil()` primeiro encoda os tiles uma vez com o Phikon congelado e guarda o CLS de cada paciente em `results/mil/cache/{f5,qc}/<paciente>.npz`. O universo `f5` é o pós-filtro; `qc` é o manifesto só com QC de tecido. Os dois testam a hipótese de que parte de Normal e Her2 vive em tecido que o limiar de Youden descarta. O universo `qc` é cerca de dez vezes maior na primeira codificação.

O modelo é `GatedAttentionMIL` (Ilse et al.): atenção com porta `tanh(Vh) ⊙ σ(Uh)`, softmax sobre os tiles do saco (máximo 512, reamostrados a cada época) e uma linear de 768 para 5 em cima da soma ponderada. O encoder não treina. Há hold-out e 5-fold. A loss padrão é cross-entropy com peso de classe; a ablação de desbalanceamento mede o efeito desse peso e do oversampling de pacientes raros, separados e juntos. Early stopping está ligado aqui (paciência 10 sobre `val_f1_patient`), ao contrário das CNNs.

**Resultado.** OOF de 190 pacientes (`MIL_UNIVERSO_A_vs_B.csv`). O apêndice fica abaixo do Phikon da tabela oficial (F1 0,331).

| Universo | Tiles | Acurácia | F1-macro | IC 95% |
|---|---:|---:|---:|---|
| A, pós-filtro (`f5`) | 43.194 | 0,305 | 0,246 | 0,190–0,303 |
| B, só QC | 382.436 | 0,258 | 0,241 | 0,186–0,296 |

F1 por classe no OOF: no universo A, Basal 0,354, Her2 0,150, LumA 0,462, LumB 0,073, Normal 0,190. No universo B, Basal 0,500, Her2 0,063, LumA 0,162, LumB 0,311, Normal 0,169. Tirar o filtro tumoral sobe LumB e Basal e derruba LumA. O hold-out de 38 pacientes deu o mesmo F1 nos dois universos, 0,280 (IC 0,153–0,386).

Ablação do desbalanceamento, também em OOF (`MIL_ABLACAO_DESBALANCEAMENTO.csv`). No universo `f5`, pesos e oversampling juntos dão o maior F1 (0,300) e a menor acurácia das quatro variantes (0,389). Sem nenhuma correção a acurácia sobe para 0,526 e o F1 cai para 0,223, com Her2, LumB e Normal em zero.

| Variante | Acurácia | F1-macro | Her2 | Normal |
|---|---:|---:|---:|---:|
| Pesos e oversampling | 0,389 | 0,300 | 0,227 | 0,133 |
| Só pesos | 0,505 | 0,258 | 0,000 | 0,091 |
| Só oversampling | 0,347 | 0,256 | 0,207 | 0,100 |
| Sem correção | 0,526 | 0,223 | 0,000 | 0,000 |

A linha do apêndice (F1 0,246 no universo A) e a variante «pesos e oversampling» da ablação (F1 0,300) estão em ficheiros diferentes e não coincidem. As duas estão reproduzidas como foram gravadas.

### `10_laudo.ipynb` — laudo

**O que faz.** Monta um PDF e um HTML único com o que já está em `results/`. Etapa sem ficheiro aparece como «não executada». Saída: `results/relatorios/LAUDO_PIPELINE.pdf` e `LAUDO_PIPELINE.html`.

**Como faz.** `lib.laudo.run_laudo()` percorre os sidecars (JSON, CSV, figuras) de cada etapa em `collect_stages`, formata tabelas e embute as figuras. O PDF usa `reportlab`. O HTML é autocontido: figuras em data-URI, sem depender de internet. Não retreina e não recalcula métrica; só apresenta.

### `11_curvas_agregadas.ipynb` — curvas e matrizes dos cinco folds

**O que faz.** Junta os cinco folds de cada CNN numa figura só. Não retreina. Saída: `results/figuras/11_agregado/`.

**Como faz.** `lib.panel_agregado.run_panel_agregado()` lê `training_history.csv` de cada `fold<k>`. Treino e validação viram média ± desvio entre folds (perda, acurácia, F1-macro; na validação a linha cheia é tile e a tracejada é paciente). O teste não tem curva por época: a barra é a métrica no OOF e a haste é o desvio entre folds. A matriz de confusão também é a do OOF (tile e paciente), não a de um fold isolado como no notebook 04. Phikon e UNI entram no resumo quando os CSVs existem; as curvas de época seguem a ordem das CNNs.

**Resultado** (`results/figuras/11_agregado/teste_oof_resumo.csv`). As barras de teste coincidem com a etapa 06 no paciente e acrescentam o tile. Desvio entre folds ao lado.

| Modelo | F1 tile | dp | Acurácia tile | F1 paciente | dp | Acurácia paciente |
|---|---:|---:|---:|---:|---:|---:|
| ResNet-50 | 0,260 | 0,031 | 0,404 | 0,256 | 0,041 | 0,384 |
| EfficientNet-B3 | 0,254 | 0,029 | 0,387 | 0,300 | 0,033 | 0,374 |
| DenseNet-161 | 0,289 | 0,020 | 0,488 | 0,258 | 0,037 | 0,468 |
| VGG-19 | 0,258 | 0,022 | 0,472 | 0,270 | 0,074 | 0,484 |
| Phikon | 0,309 | 0,018 | 0,488 | 0,331 | 0,037 | 0,474 |

O Phikon entra no resumo OOF e não nas curvas de época deste painel (`n_folds_curva` = 0 no CSV). O UNI não tem OOF dos cinco folds, por isso não aparece.

### `13_hardware_treino.ipynb` — máquina durante o treino

**O que faz.** Desenha utilização de GPU, VRAM, potência, temperatura e CPU/RAM ao longo do treino das quatro CNNs e do Phikon. Não retreina. Saída: `results/figuras/13_hardware/`.

**Como faz.** Este notebook não chama uma lib de etapa. Lê os `system_health.csv` que `lib.hw_monitor` gravou em cada fold, alinha as amostras pelo tempo desde o início daquele fold, e plota a média dos cinco folds com uma faixa de desvio. Cada rede tem uma cor fixa, a mesma paleta do notebook 11; o Phikon entra em vermelho.

**Resultado** (`results/relatorios/hardware_04_cnn.md` e `hardware_05_phikon.md`), na GTX 1080. Médias ao longo da amostragem de 5 em 5 segundos.

| Etapa | Duração | Utilização GPU | VRAM média | Potência média | Temperatura média | Energia GPU |
|---|---:|---:|---:|---:|---:|---:|
| 04, quatro CNNs | 383 min | 94,2% (p95 99%) | 2,85 GB | 169 W | 62 °C | 1.078 Wh |
| 05, Phikon | 210 min | 95,6% (p95 99%) | 1,46 GB | 197 W | 71 °C | 689 Wh |

A utilização de CPU ficou em cerca de 8% nos dois treinos. O limite de potência por software da GPU (`sw_power_cap`) apareceu em 3.649 amostras das CNNs e em 3.961 do Phikon. Não houve thermal throttle (`sw_thermal` e `hw_slowdown` em zero amostras). A temperatura de encapsulamento da CPU não foi lida: o LibreHardwareMonitor não estava ativo, e a energia da CPU ficou por preencher.

---

## Bibliotecas do projeto (`lib/`)

`lib/__init__.py` só reexporta `load_cfg`, `progress`, `project_root` e `run_config`. O notebook importa o módulo da etapa pelo nome.

| Módulo | Etapa | Função de entrada | Papel |
|---|---|---|---|
| `common.py` | 00 | `load_cfg`, `run_config` | YAML, máquina, semente, validação do contrato |
| `qc.py` | 01 | `run_qc` | Manifesto A2∪E2 e filtro de tecido |
| `qc_white_worker.py` | 01 | `white_metrics` | Contagem de luma num processo à parte |
| `split.py` | 02 | `run_split` | Folds e hold-out por paciente |
| `bcss_filter.py` | 03 e 12 | `extract_bcss`, `train_tumor_filter` | Tiles BCSS, ResNet-18 binária, limiar de Youden |
| `tumor.py` | 03 | `run_tumor_filter` | Scoreia o QC e monta `tumor_f5` |
| `datasets.py` | 04–08 | `make_loader`, `load_universe` | Leitura de tile, augmentação, DataLoader |
| `models.py` | 04, 07, 08 | `build_model` | As quatro CNNs e a camada do Grad-CAM |
| `engine.py` | 04, 05, 051 | `fit` | Loop de treino, resume, OOF |
| `train_cnn.py` | 04 | `run_train_cnn` | Orquestra as quatro redes nos folds |
| `train_probe.py` | 05 e 051 | `run_train_probe`, `run_train_uni` | Probes Phikon e UNI |
| `train_panel.py` | 04, 05, 051 | painel por fold | Curvas, matrizes e CSVs de um treino |
| `hw_monitor.py` | 04, 05, 051, 13 | `TrainingHwMonitor` | Amostragem nvidia-smi + psutil |
| `metrics.py` | 04–09 | `macro_f1`, `bootstrap_f1_patient` | F1, acurácia, matriz, bootstrap |
| `aggregate.py` | 06 | `run_aggregate` | Voto mole e tabela oficial |
| `explain.py` | 07 | `run_explain` | Venn, Grad-CAM, embeddings |
| `backgrounds.py` | 08 | `run_backgrounds` | Fundos sintéticos e McNemar |
| `mil.py` | 09 | `run_mil` | Atenção por saco de tiles |
| `panel_agregado.py` | 11 | `run_panel_agregado` | Média dos folds e matriz OOF |
| `laudo.py` | 10 | `run_laudo` | PDF e HTML |

### `common.py`

É a única porta do YAML. `load_cfg` faz o merge do perfil por cima das secções de runtime (`qc`, `tumor`, `cnn`, `phikon`, `uni`, `mil`): batch, workers, AMP e TF32 mudam com a GPU; semente, classes, épocas e critério de checkpoint não. `apply_seed` fixa `random`, NumPy e PyTorch. `apply_torch_runtime` liga `cudnn.benchmark`, TF32 e `matmul_precision` quando o perfil permite (Pascal/GTX 1080 fica sem TF32). `apply_project_caches` aponta o cache do Hugging Face e do Torch para `results/`, fora do disco C:. `assert_supported_config` confere as chaves fixas: se o YAML disser uma coisa que o código não implementa, a etapa 00 aborta. `progress` devolve a barra do `tqdm`, com fallback silencioso fora do notebook.

### `qc.py` e `qc_white_worker.py`

`qc.py` descobre os tiles nas raízes de A2 e E2, casa cada ficheiro com o paciente e o rótulo clínico, e despacha a medição. O worker vive noutro módulo de propósito: no Windows o `ProcessPoolExecutor` usa spawn, e o processo filho precisa importar a função sem puxar o resto do projeto. `init_worker` recebe o limiar e o lado mínimo; `white_metrics` devolve `(tissue_ratio, white_ratio, keep, ok)`. O número de processos vem do perfil (`qc.max_workers`: 20 na 1080, 8 no laptop, 6 no i7-3820).

### `split.py`

Além de gerar os folds, expõe o que o resto do pipeline consome: `split_protocol`, `load_folds`, `apply_fold` (marca train/val/test de um fold sobre o manifesto de tiles), `apply_holdout` e `n_folds_available`. `SplitLeakError` e `StratificationError` são as duas falhas que param a etapa em vez de seguir com um split inválido.

### `bcss_filter.py`

Cobre o lado “de onde vem o filtro”. `extract_bcss` fala com `datasets` (Hugging Face), com fallback de repositório (`MedOtter/BCSS`, depois `Angelou0516/BCSS`), ou lê uma pasta local `tumor/` e `nao_tumor/` se `tumor.ext_root` estiver preenchido. `train_tumor_filter` parte os pacientes do BCSS em treino/val/teste, treina a ResNet-18 com AMP e escolhe o limiar pelo Youden no val. `ensure_tumor_checkpoint` é o que a etapa 03 chama: devolve o `.pt` e o limiar, treinando só se faltarem.

### `tumor.py`

Aplica o filtro na coorte do TCC. `score_paths` faz a inferência em batch. `apply_keep_and_restore` aplica o limiar e a regra do saco vazio. `save_tumor_figures` grava o histograma e os exemplos que o notebook mostra. O manifesto de saída já traz a coluna `split` quando o hold-out ou os folds existem, para as etapas seguintes não precisarem redescobrir o paciente.

### `datasets.py`

`TileDataset` abre o JPEG, aplica um `bg_fn` opcional (usado só na etapa 08) e a transform. `make_loader` lê workers, `pin_memory` e `prefetch_factor` do perfil fundido em `cfg`. `load_qc_manifest`, `load_tumor_manifest` e `load_universe` são as três leituras de disco: QC, pós-filtro, e o universo que 04/05/051/08 treinam. `load_universe` exige a coluna `split`; se ela não vier no manifesto tumoral, aplica o hold-out gravado pela etapa 02.

### `models.py`

Centraliza os quatro nomes (`resnet50`, `efficientnet_b3`, `densenet161`, `vgg19`) e os aliases. `backbone_parameters` e `head_parameters` separam o que recebe `lr × 0.1` do que recebe `lr` cheio. `gradcam_target_layer` aponta a camada do Grad-CAM e recusa Phikon/UNI, que são ViT. `TinyCNN` existe só para smoke test em CPU.

### `engine.py`

O loop partilhado. Por época: treino com acumulação e `GradScaler`, validação em tile, agregação no paciente, registo no histórico, gravação de `last.pt`. Se a métrica de checkpoint subir, grava `best.pt`. No fim, se `run_test`, avalia o teste com o melhor checkpoint e grava o CSV de predições. `is_training_complete` é o que permite reabrir o notebook sem retreinar. `consolidate_oof_predictions` só escreve o CSV OOF quando todos os folds pedidos têm predição. `EpochEarlyStop` existe e é usado pelo MIL; nas CNNs e nos probes o YAML deixa `early_stopping.enabled: false`.

### `train_cnn.py` e `train_probe.py`

São orquestradores finos em cima de `fit`. O da CNN constrói o modelo, o otimizador de dois grupos e o scheduler, e itera `model_order × folds`. O do probe faz o mesmo para um `ProbeSpec`: Phikon (`encoder=hf_vit`, 768) ou UNI (`encoder=timm_vit`, 1024). `assert_frozen` percorre o backbone antes do treino. `build_embedding_cache` / `train_probe_cached` implementam o atalho de cache de CLS; o YAML oficial deixa isso desligado. `load_trained_model` e `load_probe` reconstroem a rede para as etapas 07 e 08, com `pretrained=False`, porque o estado vem do checkpoint.

### `train_panel.py`

Roda no fim de cada fold. A partir do histórico e das predições de teste grava curvas treino/validação, matriz de confusão de tile, F1 por classe, matriz de paciente e `classification_report`. O critério do `best.pt` já foi decidido dentro do `fit`; este módulo só desenha.

### `hw_monitor.py`

`SystemHealthLogger` amostra a cada `hardware_monitor.interval_sec` (5 s). GPU: `nvidia-smi` (utilização, VRAM, potência, temperatura, clocks, throttle). CPU e RAM: `psutil`. Temperatura e potência de encapsulamento da CPU no Windows só aparecem se o LibreHardwareMonitor estiver a correr via WMI; sem isso esses campos ficam vazios. O TDP de referência vem do perfil (datasheet), não de uma medição. Cada fold ganha `system_health.csv`, um PNG e um markdown. `aggregate_stage_hardware` junta os folds da etapa num relatório em `results/relatorios/`.

### `metrics.py`

Funções pequenas, usadas por todo o lado: F1-macro com `zero_division=0` e rótulos 0–4 fixos (uma classe ausente não some da média), acurácia, balanced accuracy como média dos recalls com suporte, F1 por classe, matriz, e bootstrap de pacientes para o IC 95% do F1-macro.

### `aggregate.py`

Implementa o voto e a checagem de universo. `check_universe` aborta se o CSV de predição trouxer tiles de outro manifesto ou de um split que não é teste. `always_luma` é o baseline. `fold_dispersion` parte a tabela oficial por fold e devolve média e desvio do F1. `print_aggregate_report` é o texto que o notebook imprime antes da tabela.

### `explain.py`

Além do Venn e do Grad-CAM descritos no notebook 07, tem a amostragem de tiles (`sample_cam_tiles`), o overlay na thumbnail (`draw_overlay`, `overlays_for_regions`) e a extração de embeddings (`extract_model_embeddings`, `homogeneity_table`, `plot_certeza_2d`). `_reuse_finished` salta a etapa se as figuras daquela tag de métricas já existirem.

### `backgrounds.py`

`make_bg_fn` devolve `None` para o modo `none` e um `BackgroundTransform` para os outros. A classe está no módulo (não dentro da função) porque o DataLoader do Windows precisa de a conseguir importar no processo filho. `infer_with_background` reutiliza `eval_loader` do engine. `run_background_tests_oof` é o caminho da validação cruzada: um `best.pt` por fold, concatenação, e só então o McNemar. `holm_bonferroni` ajusta a família de testes.

### `mil.py`

`encode_universe` é a passagem cara: Phikon em inferência, um `.npz` por paciente. `EmbeddingBagDataset` lê esse cache, corta ou reamostra até `max_tiles_per_patient` e devolve o saco. `GatedAttentionMIL.forward` devolve logits e os pesos de atenção. `train_mil_once` é o loop próprio (o `fit` das CNNs é por tile; aqui o batch é de pacientes, por omissão tamanho 1). `run_imbalance_ablation` repete o treino com as combinações de peso de classe e oversampling. `run_mil` empilha os universos configurados em `mil.universes` e escreve a tabela comparativa, com uma linha de referência das CNNs quando a tabela oficial já existe.

### `panel_agregado.py`

Lê históricos e o CSV OOF. `_mean_std` alinha as épocas e calcula média e desvio. As curvas de teste são barras porque o teste oficial é uma passagem só, no checkpoint escolhido, não uma série por época. `_write_cm` grava a matriz OOF em CSV ao lado da figura.

### `laudo.py`

`collect_stages` conhece o layout de `results/` e devolve uma lista de blocos (título, pares chave-valor, tabelas, figuras). `build_pdf` e `build_html` renderizam a mesma lista. O HTML inclui um gráfico simples de F1 a partir dos números já coletados, desenhado no próprio documento.

---

## Bibliotecas externas e onde entram

Instalação: o PyTorch **não** está no `requirements.txt`, porque a roda depende da GPU (`cu118` na GTX 1080, `cu124` na RTX 4050, `cu128` na RTX 5060). O comentário no topo desse ficheiro tem o comando. O resto é `pip install -r requirements.txt`.

| Biblioteca | Onde entra | Para que serve neste projeto |
|---|---|---|
| **PyTorch** | `engine`, `models`, `train_*`, `tumor`, `mil`, `explain`, `backgrounds` | Tensores, autograd, AMP (`autocast` + `GradScaler`), `state_dict` dos checkpoints, dispositivo CUDA. |
| **torchvision** | `models.py`, `datasets.py`, `bcss_filter.py` | ResNet, VGG, DenseNet, EfficientNet e os pesos ImageNet. `transforms` do treino (resize 224, flips, color jitter, ToTensor, normalização ImageNet). A rotação de 90° é uma classe própria (`RandomRot90`), porque o ângulo contínuo interpolaria o tecido. |
| **NumPy** `2.4.6` | QC, métricas, fundos, MIL, painéis | Contagem de pixels brancos, máscaras de tecido, médias de softmax, bootstrap. Versão pinada: entra na conta do QC. |
| **pandas** | manifestos, votos, tabelas, laudo | CSV de tiles, de predições e da tabela oficial. O `groupby` por paciente é o voto mole. |
| **Pillow** `12.2.0` | QC, datasets, BCSS, fundos, Grad-CAM | Abre os JPEG. No QC faz o draft e o resize bilinear que definem a fração de tecido. No BCSS grava os recortes. Nos fundos aplica o desfoque gaussiano (`ImageFilter`). Versão pinada pelo mesmo motivo do NumPy. |
| **scikit-learn** | `split`, `metrics`, `bcss_filter`, `train_panel` | `StratifiedGroupKFold` e `StratifiedShuffleSplit` no split. `f1_score` e `confusion_matrix` nas métricas. No filtro tumoral: ROC, AUC e o ponto de Youden. `classification_report` no painel de cada fold. |
| **SciPy** | `backgrounds.py` | `scipy.stats.binomtest` no McNemar exato. Não usa `statsmodels`. |
| **matplotlib** | painéis, explain, tumor, aggregate, notebook 13 | Todas as figuras do escrito. O Venn e o UpSet são desenhados com primitivas do matplotlib, sem `matplotlib-venn`. |
| **transformers** | `train_probe.py` (Phikon) | `AutoModel` do `owkin/phikon`. O processor oficial não é instanciado: a normalização ImageNet, aplicada em `datasets.py`, coincide com a desse processor. |
| **timm** | `train_probe.py` (UNI) | Constrói o ViT-L/16 e carrega o `state_dict` do UNI. O Phikon não passa por aqui. |
| **datasets** (Hugging Face) | `bcss_filter.py` | Descarga do BCSS (`load_dataset`). O cache fica em `results/hf_cache`. |
| **PyYAML** | `common.py` | Lê `configs/default.yaml`. |
| **tqdm** | notebooks e `common.progress` | Barras. Nos notebooks, `tqdm.auto`. |
| **psutil** | `common.py`, `hw_monitor.py` | RAM na detecção da máquina e amostragem de CPU/RAM durante o treino. |
| **reportlab** | `laudo.py` | PDF do laudo. |
| **ipywidgets** | notebooks | Barra de progresso como widget. |
| **IPython** | notebooks | `display`, `Image`, `Markdown`, `FileLink`. Não faz parte da lib. |

Opcionais, de propósito fora do `requirements.txt`:

- **umap-learn.** Se estiver instalado, `explain.py` projeta os embeddings em 2D com UMAP. Sem ele, a mesma função usa PCA (`sklearn.decomposition`). O import fica dentro da função.
- **LibreHardwareMonitor** (aplicação Windows, não é pacote pip). Se estiver a correr, o monitor lê temperatura e potência da CPU por WMI. Sem ele o treino segue, e esses campos saem vazios no relatório.

Deliberadamente ausentes: `statsmodels` (o McNemar exato cabe no SciPy) e `matplotlib-venn` (a figura é matplotlib puro, para o ambiente não ganhar mais uma dependência).
