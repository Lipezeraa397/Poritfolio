# ECGsim — pipeline de importação, análise e visualização

## Apresentação

O [ECGsim](https://www.ecgsim.org/) simula o ECG de superfície a partir de fontes cardíacas. Este repositório não substitui o simulador: ele parte de um caso exportado pelo ECGsim e organiza um pipeline em MATLAB e Python para alinhar potencial transmembrana (TMP) e eletrograma, filtrar o sinal, estimar o instante de ativação e apresentar o resultado em um dashboard Streamlit.

O executável do ECGsim, as DLLs e os casos `.ECGsimcase` não estão neste repositório. Sem um export válido, o pipeline completo não inicia.

## Objetivo

Organizar a leitura de um export ECGsim, alinhar TMP e ECG, pré-processar as derivações, estimar o instante de ativação e apresentar o resultado em um dashboard.

## Tecnologias

| Item | Uso comprovado |
|---|---|
| Python | pipeline, dashboard, testes |
| MATLAB | leitura do export ECGsim e geração de `ecgsim_aligned.mat` |
| NumPy, Pandas, SciPy, Matplotlib | filtragem, CSV, gráficos |
| Streamlit, Plotly | dashboard |
| pytest | testes em `tests/` |
| PyTorch CUDA / CuPy | caminho opcional; `requirements-cuda.txt` |

`requirements.txt` lista `numpy`, `pandas`, `scipy`, `matplotlib`, `streamlit` e `plotly`.

A despolarização ventricular aparece no TMP como uma transição rápida e, no ECG de superfície, como o complexo QRS já filtrado pelo volume condutor. O instante de ativação local costuma ser associado à máxima inclinação do traçado.

No código, o pré-processamento aplica um Butterworth passa-banda de 4ª ordem com `filtfilt`. O corte inferior é fixo em 5 Hz. O corte superior vem de `ECGSIM_LOWPASS_HZ` (padrão 45 Hz, limitado ao intervalo 40–50 Hz). A detecção de ativação usa a derivada `ds/dt` em uma janela temporal; o método padrão `ecg_qrs_robust` procura o mínimo de `ds/dt` e recorre ao máximo de `|ds/dt|` quando a qualidade do trecho é insuficiente.

## Arquitetura

```mermaid
flowchart TD
    A[Export ECGsim: model/, ecgs/, ventricular_beats/] --> B[Resolver pasta do caso]
    B --> C[matlab/batch_export.m]
    C --> D[analysis_export/ecgsim_aligned.mat]
    D --> E[CSV em data_raw/]
    A --> F[.refECG para CSV]
    F --> E
    E --> G[Passa-banda e CSV processado]
    G --> H[Detecção de ativação]
    D --> I[analysis_pa_ecg.py: TMP vs ECG]
    H --> J[Dashboard Streamlit]
    I --> J
```

Fluxo principal (`python run.py full`):

1. Instala as dependências de `requirements.txt`.
2. Resolve a pasta do caso por `ECGSIM_CASE_DIR`, `ecgsim_case_dir.txt` ou pelo dashboard de configuração na porta 8502.
3. Garante `analysis_export/ecgsim_aligned.mat`. Se o arquivo não corresponder ao caso atual, chama o MATLAB (`matlab` precisa estar no `PATH`).
4. Converte `.refECG` para CSV e extrai derivações do `.mat` alinhado.
5. Executa `analysis_pa_ecg.py` com análise de sensibilidade.
6. Sincroniza metadados e chama `src/main.py`: pré-processamento, análise e dashboard.

O dashboard importa ZIP ou pasta de export, mantém um catálogo em `cases/` e gera textos didáticos a partir das métricas. Também há exportação de resumo em CSV e um gerador de PDF do pipeline (`src/export_pipeline_layout_pdf.py`).

```
.
├── run.py
├── executar.bat
├── requirements.txt
├── requirements-cuda.txt
├── src/
├── matlab/
├── tests/
├── scripts/build_ecgsim_monolith.py
├── data_raw/
├── data_processed/
└── analysis_export/
```

As rotinas MATLAB `readECGsim.m`, `loadmat.m`, `loadtri.m` e `matlab/private/`, as malhas em `Geometric Files/`, os arquivos `MCG/` e as capturas do ECGsim permanecem na cópia local de trabalho. Elas ficam de fora desta publicação até a confirmação de origem e permissão.

## Resultados

Sobreposição TMP–ECG gerada por `analysis_pa_ecg.py` para o primeiro nó e a primeira derivação do `.mat` alinhado:

![TMP versus ECG](analysis_export/overlay_first_node_lead.png)

A varredura `analysis_export/sweep_delta_t.csv` registra, para o nó 0, `t_tmp = 0,041 s` e diferenças `t_ecg − t_tmp` que variam conforme a derivação. Esses números descrevem o arquivo exportado neste repositório; não são uma validação clínica.

O gráfico `analysis_export/plots/exemplo_proc_analise.png` existe, mas o traçado armazenado é periódico e de baixa amplitude. Ele não deve ser lido como um ECG típico de 12 derivações.

Comprovado pelos arquivos:

- alinhamento temporal de TMP e ECG em `ecgsim_aligned.mat`
- conversão `.refECG` → CSV, com ordem padrão V1–V6, aVR, aVL, aVF, I, II, III e `fs` padrão de 1000 Hz
- passa-banda e estimativa de tempo de ativação
- dashboard com importação, catálogo de casos e textos de apoio
- cinco módulos de teste (`test_case_manager.py`, `test_deep_analysis.py`, `test_ecgsim_import.py`, `test_refecg_io_minimal.py`, `test_teaching_explanations.py`)

Limitações observadas:

- o caso `normal_male` não está neste repositório
- `analysis_export/ecgsim_aligned_case.txt` está vazio
- `ecgsim_run_params.json` registra `ECGSIM_CASE_DIR` vazio e motor vetorial em CPU/NumPy
- o pipeline completo não foi reexecutado nesta documentação, porque o export do ECGsim e o MATLAB não foram verificados neste ambiente
- a saída é didática; não há validação clínica
- o export MATLAB publicado depende das rotinas de leitura de terceiros, que não estão neste repositório

## Execução

Pré-requisitos:

- Python com as dependências de `requirements.txt`
- MATLAB no `PATH` apenas quando for necessário regenerar `ecgsim_aligned.mat`
- As rotinas `readECGsim.m`, `loadmat.m` e `loadtri.m` na pasta `matlab/`
- Um export ECGsim 3.x com `model/`, `ecgs/` contendo `.refECG` e `ventricular_beats/beat1/user.source`

```bash
pip install -r requirements.txt
```

Windows:

```bat
executar.bat
```

Ou, em qualquer sistema com Python:

```bash
python run.py full
```

| Comando | Função |
|---|---|
| `python run.py full` | pipeline completo |
| `python run.py matlab-export` | somente o export MATLAB |
| `python run.py analysis-pa-ecg` | análise TMP ↔ ECG |
| `python run.py main` | pré-processamento, análise e dashboard |
| `python run.py dashboard-setup` | Streamlit de configuração na porta 8502 |
| `python run.py workflow sync` | grava `analysis_export/ecgsim_run_params.json` |
| `streamlit run src/dashboard.py` | dashboard de resultados |
| `pytest` | testes em `tests/` |

Para apontar o caso:

```powershell
$env:ECGSIM_CASE_DIR = "C:\caminho\para\o\export"
```

O arquivo `ecgsim_case_dir.txt.example` mostra o formato esperado. Copie o caminho para `ecgsim_case_dir.txt` se preferir não usar variável de ambiente.

GPU é opcional:

```bash
pip install -r requirements-cuda.txt
```

O próprio arquivo informa que o `filtfilt` permanece na CPU; a GPU acelera sobretudo normalização e derivada, se PyTorch CUDA ou CuPy estiver disponível.

## Licença

A licença MIT ainda não foi aplicada neste repositório. O nome do titular e a confirmação formal de autoria estão pendentes.

O ECGsim é software de terceiros, com licença própria (GPL v3). As rotinas MATLAB de leitura, as malhas geométricas, os arquivos MCG e as capturas do simulador não fazem parte desta publicação.
