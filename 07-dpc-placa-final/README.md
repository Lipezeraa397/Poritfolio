# Placa final — termômetro com sensor VBE e ICL7107

## Apresentação

Projeto de um termômetro misto: a temperatura é obtida da junção base-emissor de um transistor, condicionada por amplificadores operacionais e apresentada por um conversor ICL7107 com displays de 3½ dígitos.

O diretório contém a simulação LTspice, a planilha de resistores, o projeto KiCad e o log da simulação. Não há foto da placa montada nem do display em funcionamento.

## Objetivo

Condicionar a tensão VBE de um transistor sensor e apresentá-la como temperatura em um conversor ICL7107.

## Tecnologias

- LTspice 24.0.9, conforme `ProjetoFinal.log`
- KiCad 9.0, conforme os arquivos `.kicad_*`
- Planilha de cálculo dos resistores

A tensão VBE de um BJT em corrente aproximadamente constante varia com a temperatura, em torno de −2 mV/°C. O ICL7107, na configuração clássica de 200 mV de fundo de escala, pede um sinal já escalonado. Por isso o circuito precisa:

1. polarizar o transistor sensor
2. atenuar ou deslocar VBE
3. aplicar ganho
4. compensar o offset para que a leitura corresponda à temperatura

A planilha `ValoresDosResistores.xlsx` documenta esse raciocínio com números. A simulação LTspice implementa a cadeia com OP07, zeners 1N750 e transistor 2N2222. O KiCad usa OP07, BC107, zeners BZV55B4V7, ICL7107CPL, displays HDSP-7501 e reguladores L7805/L7905.

Há diferenças entre planilha, LTspice e KiCad. Elas estão listadas em Resultados.

## Arquitetura

```mermaid
flowchart LR
    A[Sensor VBE] --> B[Polarização com zener]
    B --> C[Divisor / atenuação]
    C --> D[Ganho com OP07]
    E[Vcomp com potenciômetro] --> D
    D --> F[ICL7107]
    F --> G[Displays HDSP-7501]
    H[L7805 / L7905] --> F
```

`ProjetoFinal.asc` contém dois trechos comentados: cálculo de R1 e R2, e obtenção de VBE. A análise é `.tran 10` com `.step temp 27 37 1`.

Valores da simulação:

| Ref. | Valor |
|---|---|
| R1 | 978 Ω |
| R2 | 9240 Ω |
| R3 | 14,7 kΩ |
| R4 | 4,9 kΩ |
| R5 | 10 kΩ |
| R6 | 10 kΩ |
| R7 | 470 Ω |
| R8 | 1 kΩ |
| R9 | 8,2 kΩ |
| R10 | 4,55 kΩ |
| Alimentação | ±10 V |
| Sensor | 2N2222 |
| AmpOps | OP07 |
| Zeners | 1N750 |

```
.
├── ProjetoFinal.asc
├── ProjetoFinal.log
├── ValoresDosResistores.xlsx
└── ProjetoFinal/
    ├── ProjetoFinal.kicad_pro
    ├── ProjetoFinal.kicad_sch
    ├── ProjetoFinal.kicad_pcb
    └── ProjetoFinal.kicad_prl
```

## Resultados

Não há imagens da PCB nem do protótipo neste diretório.

O log da simulação mostra:

- LTspice 24.0.9
- falha inicial do ponto de operação, depois sucesso por source stepping
- varredura de 27 °C a 37 °C
- tempo total de 3,066 s

As formas de onda `.raw` não foram versionadas, então VBE e a tensão de saída em cada temperatura não puderam ser lidas aqui.

Planilha `ValoresDosResistores.xlsx`:

| Item | Função | Valor |
|---|---|---|
| R1 | polarizar zener de 4,7 V | 978,18 Ω |
| R2 | corrente constante de 0,5 mA | 9240 Ω |
| R5 | resistor do inversor | 10 kΩ |
| R6 | ganho 2 com R5 | 20 kΩ |
| R4 | parte fixa do divisor de Vcomp | 4,4 kΩ |
| POT1 | ajuste de Vcomp (−288,79 mV) | 5 kΩ |
| POT1 como divisor | aproximação | 14,7 kΩ e 4,9 kΩ |

Divergências observadas:

- a planilha define R6 = 20 kΩ para ganho 2; o LTspice usa R6 = 10 kΩ
- o LTspice usa 2N2222 e 1N750; o KiCad usa BC107 e BZV55B4V7
- os resistores do esquemático KiCad estão com valor genérico `R`
- a PCB tem espessura 1,6 mm e camadas F.Cu/B.Cu, mas não foi encontrado contorno em `Edge.Cuts`; há um retângulo 60 mm × 63 mm apenas em `F.SilkS`
- não há evidência fotográfica de fabricação ou de caracterização térmica da placa

## Execução

LTspice: abrir `ProjetoFinal.asc` e executar a análise transiente já configurada.

KiCad 9: abrir `ProjetoFinal/ProjetoFinal.kicad_pro`.

A planilha abre em qualquer editor de `.xlsx`.

## Licença

A licença MIT ainda não foi aplicada neste repositório. O nome do titular e a confirmação formal de autoria estão pendentes.
