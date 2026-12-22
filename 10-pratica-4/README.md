# Prática 4 — condicionamento do LM35

## Apresentação

Condicionamento da tensão de um LM35 com amplificadores operacionais. O diretório contém o modelo Simulink/Simscape, o esquemático LTspice, um script MATLAB de varredura e a planilha de medições.

## Objetivo

Levar a tensão do sensor LM35 a uma faixa condicionada e comparar teoria, simulação e bancada.

## Tecnologias

- LTspice: `Modelos.asc`
- Simulink / Simscape: `Modelos.slx`
- MATLAB: `Pratica4.m`
- Planilha: `Relatorio4_1.xlsx`

O LM35 entrega 10 mV/°C. Em 0 °C a saída é 0 V; em 25 °C, 0,25 V. Um condicionador típico combina ganho e deslocamento:

```
Vout = m · Vsensor + b
```

`Modelos.asc` implementa duas cadeias no mesmo esquemático:

1. subtrator com resistores de 10 kΩ e 100 kΩ
2. amplificador de instrumentação com 45 kΩ, 45 kΩ e 10 kΩ, seguido de outro estágio de 10 kΩ

A fonte do sensor é o parâmetro `VLM35`, varrido de 0,240 V a 0,486 V em passos de 0,01 V. Há também uma referência fixa de 0,5 V.

`Modelos.slx` é um modelo Simscape com oito AmpOps, sensores de tensão, sensores de temperatura nos resistores e fontes `VLM35`. Os nomes dos blocos incluem `Tensão LM35`, `Tensão De Saida` e medições em R2, R4, R6 e R8.

## Arquitetura

```mermaid
flowchart TD
    A[LM35 / VLM35] --> B[Subtrator 10k/100k]
    A --> C[Amplificador de instrumentação]
    B --> D[Tensão de saída]
    C --> D
    D --> E[Comparação com a planilha]
    F[Pratica4.m] --> G[Varredura de R no Simulink]
```

`Pratica4.m` varre `R` de 900 Ω a 1100 Ω, chama `sim` no modelo `Pratica4__Subtrator` e plota a variável `corrente`. O arquivo `.slx` presente chama-se `Modelos.slx`, e a variável `corrente` não aparece nos nomes de blocos inspecionados. O script, portanto, não está alinhado ao modelo versionado sem ajuste manual.

```
.
├── Modelos.asc
├── Modelos.slx
├── Pratica4.m
└── Relatorio4_1.xlsx
```

## Resultados

Não há figuras exportadas. Os resultados numéricos estão na planilha.

Medições práticas:

| Temperatura (°C) | LM35 prático (V) | Saída prática (V) |
|---|---|---|
| 24 | 0,245 | −2,693 |
| 27 | 0,268 | −2,611 |
| 30 | 0,292 | −2,535 |
| 32 | 0,284 | −2,475 |
| 35 | 0,325 | −2,367 |
| 37 | 0,323 | −2,288 |
| 40 | 0,357 | −2,172 |
| 44 | 0,366 | −2,005 |
| 48 | 0,403 | −1,795 |
| 53 | 0,434 | −1,544 |
| 58 | 0,473 | −1,251 |
| 60 | 0,486 | −1,124 |

A planilha também compara, para os mesmos 12 pontos, tensão tabelada do sensor, tensão simulada, saída simulada do condicionador e saída prática. Em 24 °C, a saída simulada é −2,55 V e a prática é −2,693 V. Em 60 °C, a simulada é −0,14 V e a prática é −1,124 V.

Há ainda uma tabela de aquecimento simulado dos resistores. Os valores finais ficam praticamente em 25,15 °C, ou seja, o aquecimento calculado é desprezível nesses pontos.

A saída prática cresce com a temperatura, mas permanece negativa em toda a faixa medida. Os 12 pontos da planilha não cobrem uma saída de −5 V a +5 V: em 60 °C a saída ainda está em −1,124 V.

Dois pontos merecem conferência experimental: em 32 °C o LM35 mediu 0,284 V, abaixo do ponto de 30 °C; em 37 °C mediu 0,323 V, abaixo do ponto de 35 °C.

Comprovado:

- duas topologias de condicionamento no LTspice
- modelo Simscape com medição térmica dos resistores
- 12 pontos de bancada entre 24 °C e 60 °C
- comparação tabular entre simulação e prática

Limitações:

- o script MATLAB não aponta para o `.slx` presente
- não há captura de osciloscópio nem foto da montagem
- a faixa de saída medida não cobre −5 V a +5 V
- a planilha registra aquecimento simulado quase nulo, sem discussão no próprio arquivo

## Execução

LTspice: abrir `Modelos.asc` e executar a análise já configurada (`.tran 10ms`, `.step param VLM35 0.240 0.486 0.01`).

Simulink: abrir `Modelos.slx` com Simscape Electrical e executar o modelo.

MATLAB, depois de alinhar o nome do modelo e a variável de saída:

```matlab
Pratica4
```

Como versionado, o script procura `Pratica4__Subtrator` e a variável `corrente`. Esse nome de modelo não corresponde a `Modelos.slx`.

Pastas `slprj` e `*_grt_rtw` estão no `.gitignore` e não fazem parte desta cópia.

## Licença

A licença MIT ainda não foi aplicada neste repositório. O nome do titular e a confirmação formal de autoria estão pendentes.
