# Biopotenciais — ritmo sinusal versus fibrilação atrial

## Apresentação

O script `scripts/analisar_ecg.py` compara dois traçados de ECG: um rotulado como ritmo sinusal e outro como fibrilação atrial. O fluxo filtra os sinais, detecta picos R, calcula intervalos RR e SDNN e gera três figuras.

A pasta `data/` contém apenas `.gitkeep`. Os resultados versionados em `outputs/figures/` correspondem ao modo `--demo`, que gera sinais sintéticos. Não há CSV clínico neste diretório.

## Objetivo

Comparar um traçado de ritmo sinusal e um traçado de fibrilação atrial por filtragem, detecção de picos R, intervalos RR, SDNN e espectro.

## Tecnologias

- Python
- NumPy, Pandas, SciPy, Matplotlib (`requirements.txt`)

O ECG de superfície é a projeção extracelular da atividade elétrica cardíaca. Em ritmo sinusal, os intervalos RR tendem a ser regulares. Na fibrilação atrial, a ativação atrial deixa de ser organizada e os intervalos RR ficam irregulares.

O código implementa:

1. Butterworth passa-banda de 4ª ordem, padrão 0,5–40 Hz, com `filtfilt`
2. detecção de picos R por energia da derivada, média móvel de 30 ms, distância mínima de 300 ms e limiar robusto baseado em mediana e MAD
3. refinamento do pico no próprio ECG filtrado
4. intervalos RR e SDNN amostral (`ddof=1`)
5. FFT com janela de Hann; a figura destaca a faixa padrão 3–9 Hz

O detector é uma versão simplificada da família Pan-Tompkins. Não há classificador automático de fibrilação atrial: a comparação é visual e estatística.

## Arquitetura

```mermaid
flowchart TD
    A[CSV ou --demo] --> B[Estimativa de fs]
    B --> C[Passa-banda 0,5-40 Hz]
    C --> D[Detecção de picos R]
    D --> E[RR e SDNN]
    C --> F[FFT com Hann]
    E --> G[01_sinais_tempo.png]
    E --> H[02_histograma_rr.png]
    F --> I[03_fft.png]
```

Entrada CSV:

- `--signal-col` padrão: `ecg`
- `--time-col` opcional; se ausente, `--fs` é obrigatório

```
.
├── scripts/analisar_ecg.py
├── requirements.txt
├── data/.gitkeep
└── outputs/figures/
    ├── 01_sinais_tempo.png
    ├── 02_histograma_rr.png
    └── 03_fft.png
```

## Resultados

As figuras abaixo foram regeneradas com `python scripts/analisar_ecg.py --demo` durante a documentação. O gerador usa `seed=42`, duração de 12 s e `fs` padrão de 360 Hz.

![Sinais no tempo com picos R](outputs/figures/01_sinais_tempo.png)

![Histograma RR e SDNN](outputs/figures/02_histograma_rr.png)

![Espectro FFT com faixa 3-9 Hz](outputs/figures/03_fft.png)

Resumo impresso pelo modo demo nesta execução:

| Métrica | Ritmo sinusal sintético | Fibrilação atrial sintética |
|---|---|---|
| fs | 360 Hz | 360 Hz |
| Picos R | 14 | 16 |
| RR médio | 835,90 ms | 745,37 ms |
| FC média | 71,8 bpm | 80,5 bpm |
| SDNN | 6,94 ms | 410,50 ms |

O histograma confirma a separação: o traçado sinusal concentra RR perto de 830–840 ms; o traçado de FA se espalha. No espectro, a FA sintética apresenta picos na faixa 3–9 Hz, coerente com as ondas f inseridas pelo gerador (`4,2 Hz` e `6,0 Hz`).

Esses números descrevem o gerador sintético, não um registro clínico.

Comprovado pelo código e pela execução `--demo`:

- filtragem, detecção de R, RR, SDNN e FFT
- três figuras em `outputs/figures/`
- SDNN bem maior no traçado sintético de FA do que no sinusal

Limitações:

- não há dados reais em `data/`
- o detector pode falhar em ECG com ruído, onda T alta ou baixa amplitude
- a faixa 3–9 Hz é um destaque visual; o script não calcula um índice espectral de FA
- o modo demo não reproduz morfologia P-QRS-T completa; o QRS é uma gaussiana

## Execução

```powershell
pip install -r requirements.txt
```

Demonstração com sinais sintéticos:

```powershell
python scripts/analisar_ecg.py --demo
```

CSV com coluna de tempo:

```powershell
python scripts/analisar_ecg.py --normal data/seu_normal.csv --afib data/seu_fa.csv --time-col time --signal-col ecg
```

CSV sem coluna de tempo:

```powershell
python scripts/analisar_ecg.py --normal data/normal.csv --afib data/fa.csv --signal-col II --fs 360
```

Parâmetros úteis já implementados: `--window`, `--out-dir`, `--dpi`, `--low-hz`, `--high-hz`, `--fft-band-lo`, `--fft-band-hi`, `--demo-fs`.

## Licença

A licença MIT ainda não foi aplicada neste repositório. O nome do titular e a confirmação formal de autoria estão pendentes.

O modo `--demo` gera dados sintéticos locais; não utiliza base PhysioNet nem outro banco clínico.
