# Microeletrônica — ensaios de bancada

## Apresentação

Três práticas experimentais:

1. resistor de grafite depositado em celulose
2. inversor CMOS em protoboard
3. espelhos de corrente com transistor array

O material versionado é fotográfico, com uma planilha de cálculos dos espelhos. Não há relatório em PDF neste diretório. Os números abaixo vêm das fotos, da planilha ou, quando indicado, da leitura visual dos instrumentos.

## Objetivo

Registrar e quantificar três ensaios de microeletrônica: resistência de filme de grafite, inversor CMOS e topologias de espelho de corrente.

## Tecnologias

Instrumentos visíveis nas fotos:

- multímetro Minipa ET-2507A
- multímetros Politerm
- osciloscópios Tektronix TBS1052C / TBS1000C e TDS2002B
- gerador Politerm POL-40
- protoboard e fonte simétrica de bancada

As fotos da bancada mostram identificação UTFPR. O ensaio do inversor está datado nas capturas do osciloscópio em 23 e 24 de outubro de 2025; o ensaio dos espelhos, em 31 de outubro de 2025.

A resistência de um filme depende da resistividade de folha e da razão L/W. Cortar a fita altera o comprimento e a largura efetivos, e a resistência medida muda.

O inversor CMOS comuta entre níveis lógicos, com atraso de propagação, ganho na região de transição e sensibilidade a carga capacitiva. Encadear inversores em série soma atrasos; a carga extra na saída altera tempos de subida e descida.

Espelhos de corrente copiam uma corrente de referência. O espelho simples sofre erro de corrente de base e efeito Early. Topologias com transistor auxiliar, Wilson e Widlar atacam esses limites. A fonte CTAT explora o coeficiente negativo de VBE.

## Arquitetura

```mermaid
flowchart TD
    A[01 resistor de carbono] --> D[Medição de R em função da geometria]
    B[02 inversor CMOS] --> E[Níveis, atraso, ganho e detector IR]
    C[03 espelhos de corrente] --> F[Ganho, Early, Wilson, Widlar, CTAT]
```

```
.
├── 01-resistor-carbono/
├── 02-inversor-cmos/
└── 03-espelhos-corrente/
    ├── CalculosQuestoes.xlsx
    └── fotos das montagens e do osciloscópio
```

## Resultados

### Resistor de carbono

A fita grafitada é medida com o multímetro. Leituras visíveis nas fotos:

| Foto | Leitura no display |
|---|---|
| `1.jpeg` | 4,469 kΩ, pontas afastadas sobre a fita inteira |
| `2.jpeg` | 2,514 kΩ |
| `3.jpeg` | 3,693 kΩ |
| `4.jpeg` | 3,100 kΩ, pontas próximas |

Esses valores mostram que a resistência depende da geometria medida. A foto não registra a cota da fita.

![Medição da fita inteira](01-resistor-carbono/1.jpeg)

![Leitura de 3,100 kΩ](01-resistor-carbono/4.jpeg)

### Inversor CMOS

A montagem usa um CI DIP de 14 pinos, gerador de funções e osciloscópio. A marcação do CI não ficou legível o bastante nas fotos para confirmar o código comercial.

Ensaios registrados nas fotos:

- teste de níveis das portas, com gerador PQL-40 e três multímetros
- onda quadrada de aproximadamente 10 kHz
- inversores em série e em paralelo
- inversor com capacitor
- entrada triangular ou rampa e saída do inversor, para estimar ganho
- entrada senoidal de 10 kHz com saída quadrada
- detector de infravermelho e trem de pulsos na saída

![Bancada do teste das portas](02-inversor-cmos/1-TesteDasPortasInversoras.jpeg)

![CI montado na protoboard](02-inversor-cmos/2-CircuitoMontado.jpeg)

![Onda quadrada próxima de 10 kHz](02-inversor-cmos/4-OndasQuadrada10kHz.jpeg)

![Entrada em rampa e transição do inversor](02-inversor-cmos/8a-VariacaoDeTensaoDeEntrada-Vo1.jpeg)

![Montagem do detector de infravermelho](02-inversor-cmos/10a-CircuitioDetectorDeInfravermelho.jpeg)

![Pulsos de saída do detector](02-inversor-cmos/10b-OndaDeSaidaDoDetectorInfravermelho.jpeg)

Nas capturas de ganho, o osciloscópio registra intervalos da ordem de 1,8 µs e 96 ns, e variações de tensão de centenas de milivolts a alguns volts. O ganho numérico não foi recalculado nesta documentação.

### Espelhos de corrente

A planilha define `R0 = 50 kΩ`, `R1 = 10 kΩ`, `V0 = 5 V` e `Vx = 2 V` para o início do ensaio. Há medições com dois CIs.

Resultados calculados na planilha:

| Experimento | Resultado registrado |
|---|---|
| Espelho simples, parte A | ganho ≈ 10,83 e 10,82; erro ≈ 9,83% e 9,82% |
| Espelho simples, parte B | ganho muito alto; IR0 da ordem de 0,13 µA e 0,067 µA |
| Espelho simples, parte C | ganho ≈ 1,13; erro ≈ 13,3% |
| Redução de corrente de base | ganho ≈ 1,018 e 0,981; erro ≈ 1,76% e −1,91% |
| Wilson | ganho ≈ 3,14 e 3,13; erro ≈ 2,14% e 2,13% |
| Wilson com Vx = 20 V | ganho ≈ 6,51 e 6,22; erro ≈ 5,51% e 5,22% |
| Widlar | R2 = 47 kΩ; IR1 ≈ 4,3 µA |
| Widlar aquecido | VBE medido 0,519 V; ΔT estimado 25,5 °C; Tfinal ≈ 30,9 °C |

A parte B, com ganho da ordem de milhares, indica corrente de referência muito baixa ou condição de medida inadequada. O valor foi mantido como está na planilha, sem correção.

![Espelho simples](03-espelhos-corrente/Figura%202%20espelho%20simples.jpeg)

![Espelho com múltiplas saídas](03-espelhos-corrente/Figura%203%20espelho%20simples%20com%20multiplas%20saida.jpeg.jpeg)

![Redução de corrente de base](03-espelhos-corrente/Figura%204%20Espelho%20simples%20com%20reducao%20de%20corrente%20de%20base..jpeg)

![Espelho de Wilson](03-espelhos-corrente/Figura%205%20-%20Espelho%20de%20Wilson.jpeg)

![Espelho de Widlar](03-espelhos-corrente/Figura%206%20-%20Espelho%20de%20wildar.jpeg)

![Fonte CTAT](03-espelhos-corrente/Figura%207%20-%20Fonte%20de%20corrente%20CTAT.jpeg)

A planilha da parte C registra IR0 ≈ 86,5 µA, mas o código do CI não está escrito nos arquivos de texto. A identificação do componente precisa ser confirmada pelo autor.

Comprovado:

- a resistência da fita muda com a posição das pontas
- o inversor foi caracterizado com onda quadrada, carga, rampa e aplicação em detector IR
- a planilha quantifica ganho e erro de várias topologias de espelho
- a redução de corrente de base e o Wilson reduziram o erro em relação ao espelho simples da parte C

Limitações:

- não há relatório escrito com o procedimento completo
- várias conclusões dependem de leitura visual de displays
- códigos comerciais de CI e fototransistor não foram confirmados nas fotos
- a parte B do espelho simples produziu ganhos fisicamente pouco plausíveis para um espelho 1:1 ou 1:10

## Execução

Não há software para executar. As fotos abrem em qualquer visualizador. A planilha abre em editor de `.xlsx`.

Para repetir os ensaios, são necessários protoboard, fonte, multímetro, osciloscópio, gerador, o CI inversor, o transistor array, LDR ou fototransistor do detector e os resistores da planilha.

## Licença

A licença MIT ainda não foi aplicada neste repositório. O nome do titular e a confirmação formal de autoria estão pendentes.

As práticas foram realizadas em bancada identificada como UTFPR.
