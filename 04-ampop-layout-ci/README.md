# AmpOp discreto e layout educacional de CI

## Apresentação

Este projeto percorre o ciclo de um amplificador operacional: especificação, simulação em LTspice, modelo Simscape com análise térmica, dimensionamento geométrico em MATLAB e layout no KLayout.

Há vários estágios de maturidade no mesmo diretório. Os rascunhos `Draft1.asc` a `Draft8.asc`, o esquemático `ProjetoFInal.asc` e o símbolo `CircuitoFinalComoSimbolo.asc` não são o mesmo circuito. A documentação abaixo descreve cada grupo pelo que os arquivos realmente contêm.

## Objetivo

Especificar, simular, dimensionar e gerar um layout educacional de um amplificador operacional multiestágio.

## Tecnologias

| Ferramenta | Arquivos |
|---|---|
| LTspice | `SimulacaoLT/*.asc`, `*.cir`, `*.log`, `*.asy` |
| MATLAB | `CalculoValores.m`, `CalculoValoresTransistores.m`, `compare_current_mirrors.m` |
| Simulink / Simscape | `SimulacaoSimulink/Simulacao.slx` |
| KLayout / Python | `Nova pasta/klayout_script.py`, `Nova pasta/layout_circuito.py`, `Layoult/Opamp1.txt`, `Layoult/Opamp2.txt` |
| GDS | `Layoult/opamp_full_with_AB.gds` |

Um AmpOp real é montado em estágios: polarização, par diferencial, estágio de ganho de tensão, compensação e saída. Espelhos de corrente elevam a resistência de carga e o CMRR. A compensação Miller desloca o polo dominante. A saída classe AB reduz a distorção de cruzamento com diodos ou multiplicador de VBE.

No layout educacional, os BJTs do esquemático discreto são redesenhados como dispositivos MOS. Os scripts do KLayout deixam isso explícito.

## Arquitetura

`EspecificacaoAMPOP.txt` descreve a arquitetura pretendida:

1. referência de corrente com fonte Widlar
2. espelho Wilson
3. par diferencial de entrada
4. estágio de ganho / seguidor
5. saída classe AB

Alimentação anotada na especificação: 15 V. Transistor citado: BC547. A mesma nota registra testes de comparador, slew rate, buffer e malha fechada.

### Simulações LTspice

| Arquivo | Conteúdo observado |
|---|---|
| `ampop_discreto.cir` | AmpOp BC547/BC557 em buffer, ±10 V, Miller 10 pF, `.tran` |
| `Draft7.asc` | par diferencial, carga, classe AB com 1N4148, Miller 33 pF, comentário `.ac dec 200 1 10000` |
| `FinalFinal.asc` | várias cópias de um estágio só com BC547B, ±10 V, `.tran 20ms` |
| `ProjetoFInal.asc` | folha grande com Widlar, Wilson, pares diferenciais, testes e estágios finais; alimentação 15 V e também trechos em 10 V |
| `CircuitoFinalComoSimbolo.asc` | circuito BC547B/BC557B com C1 = 5 pF |
| `SimboloFinal.asy` | símbolo LTspice |
| `Draft8.asc` | folha praticamente vazia |

`ampop_discreto.log` registra erro fatal de nós ausentes. `FinalFinal.log` concluiu o ponto de operação. `ProjetoFInal.log` concluiu após Gmin stepping e registra nós com menos de duas conexões. Os arquivos `.raw` não estão no repositório, então ganhos, GBW e slew rate **não** puderam ser extraídos das formas de onda.

### Simscape

`Simulacao.slx` contém transistores NPN/PNP, capacitor de 5 pF, fontes `DC 12V`, sensores de temperatura e resistores térmicos. É um modelo elétrico-térmico, distinto do LTspice.

### Dimensionamento MATLAB

`CalculoValores.m` usa parâmetros de exemplo: `Cox = 4e-3 F/m²`, `Rsq_p = 120 Ω/□`, `Wmin = 1,2 µm`. Calcula:

- R1 = 100 Ω, R2 = 360 Ω, R3 = 10 kΩ, Rbias = 20 kΩ, todos p-diff
- Cdom2 = 5 pF, área 1250 µm², lado 35,36 µm

`CalculoValoresTransistores.m` dimensiona Q1–Q14 a partir de `Id = ½ μ Cox (W/L) Vov²`, com `Lmin = 0,6 µm`. Os resultados estão em `transistors_dimensions.csv`.

O próprio comentário do script pede substituição pelos valores reais do processo.

### Layout KLayout

Há dois estilos:

- `Nova pasta/`: camadas genéricas 1/0 a 8/0, regras de exemplo (poly 0,20 µm, metal 0,25 µm, contato 0,22 µm)
- `Layoult/Opamp1.txt` e `Opamp2.txt`: mapeamento educacional tipo SKY130 (`65/20`, `66/20`, `67/44`, `68/20`, `69/20`)

`Opamp1.txt` grava `opamp_full_with_AB.gds` e desenha capacitor Miller nomeado `C1_33p`.

```
.
├── EspecificacaoAMPOP.txt
├── ChecagemDoAmpOp.jpeg
├── Rasbiscos.png
├── SimulacaoLT/
├── SimulacaoSimulink/
├── Layoult/
└── Nova pasta/
```

Os exemplos MathWorks `AudioPowerAmplifier/`, `ClassERFAmplifier/` e `DifferentialPairAmplifier/` permanecem na cópia local e ficam de fora desta publicação.

## Resultados

Esquemático de referência usado no estudo do estágio diferencial:

![Amplificador diferencial com saída single-ended](Rasbiscos.png)

Anotações de teste: ganho diferencial, buffer, slew rate e resposta a degrau.

![Quadro com testes do AmpOp](ChecagemDoAmpOp.jpeg)

Composição com esquemático, layout colorido e células de transistor:

![Esquemático e layout do AmpOp](SimulacaoLT/Layout.png)

Snapshot MATLAB dos resistores e do capacitor Cdom2 = 5 pF (1250 µm²):

![Layouts calculados de resistores e capacitor](SimulacaoSimulink/ic_layout_outputs/layout_snapshot.png)

O GDS `Layoult/opamp_full_with_AB.gds` existe, mas é binário. Não foi aberto no KLayout nesta auditoria; a captura `Layout.png` é a evidência visual disponível.

Comprovado:

- há uma especificação de AmpOp multiestágio com Widlar e Wilson
- há simulações LTspice em diferentes revisões
- há modelo Simscape com sensores térmicos
- o MATLAB gerou dimensões de R, C e Q1–Q14
- há scripts KLayout e um GDS gerado

Não comprovado nesta auditoria:

- ganho de malha aberta, GBW, slew rate, offset e CMRR medidos ou simulados com forma de onda
- DRC/LVS do GDS
- equivalência elétrica entre o esquemático discreto e o layout MOS

## Execução

LTspice:

1. Abrir `SimulacaoLT/Draft7.asc`, `ProjetoFInal.asc` ou `CircuitoFinalComoSimbolo.asc`
2. Executar a análise indicada no esquemático (`.tran` ou `.ac`)
3. Não usar `ampop_discreto.cir` como caso pronto: o log registra nós ausentes

MATLAB, na pasta `SimulacaoSimulink/`:

```matlab
CalculoValores
CalculoValoresTransistores
```

Simulink: abrir `SimulacaoSimulink/Simulacao.slx` com Simscape Electrical.

KLayout:

1. `File > Run Script` ou Macro Development
2. Executar `Nova pasta/klayout_script.py` ou colar `Layoult/Opamp1.txt`
3. `Opamp1.txt` grava o GDS no diretório de trabalho do KLayout

`Nova pasta/README.md` também sugere `python layout_circuito.py`. Esse script importa `pya`, a API do KLayout; fora do KLayout a execução direta em CPython tende a falhar.

## Licença

A licença MIT ainda não foi aplicada neste repositório. O nome do titular e a confirmação formal de autoria estão pendentes.

Os exemplos MathWorks não fazem parte desta publicação. O KLayout e o LTspice são ferramentas de terceiros.
