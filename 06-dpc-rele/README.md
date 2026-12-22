# Relé foto-sensível — LTspice, KiCad e protótipo

## Apresentação

Circuito que aciona um relé a partir da iluminação medida por um LDR. O diretório contém a simulação em LTspice, o projeto KiCad, um footprint próprio para o relé, foto do protótipo e uma nota sobre problemas de fabricação.

## Objetivo

Projetar, simular, fabricar e caracterizar um circuito de relé foto-sensível com LDR, LTspice e KiCad.

## Tecnologias

| Item | Evidência |
|---|---|
| LTspice | `PlacaPedrao/Circuito.asc`, `PlacaPedrao/Draft1.asc` |
| KiCad 9 | `.kicad_pro`, `.kicad_sch`, `.kicad_pcb` |
| Footprint próprio | `FootLip.pretty/Relay_Pedrao.kicad_mod` |
| Componentes no KiCad | BC547, BC557, LDR03, LED, 1N4148WT, relé Fujitsu FTR-LYCA005x |
| Componentes no LTspice | BC547B, BC557B, 1N4007, LDR parametrizado, chave `relay` |

A placa fotografada usa diodos de encapsulamento axial e relé azul.

## Arquitetura

O circuito implementado usa um LDR em divisor, um par diferencial para comparar a tensão com um limiar, um estágio de acionamento do relé e proteção da bobina. O esquemático KiCad e a netlist LTspice devem ser lidos como a implementação do grupo, que pode diferir em valores e referências.

```mermaid
flowchart LR
    A[LDR] --> B[Par diferencial]
    C[Limiar ajustável] --> B
    B --> D[Schmitt / driver]
    D --> E[Bobina do relé]
    E --> F[Contatos: lâmpada e carga]
```

`Circuito.asc` varre o LDR com `.step dec param R 10 1Meg 1000` e modela o relé como chave `SW(Ron=0.5 Roff=1Meg Vt=.5 Vh=.2)`. A alimentação da simulação é 12 V.

`Draft1.asc` é outro circuito: apenas divisores resistivos e fonte de 10 V. Não é a simulação do relé.

```
.
├── RelêCima.jpeg
├── Problema relê.txt
└── PlacaPedrao/
    ├── PlacaPedrao.kicad_pro
    ├── PlacaPedrao.kicad_sch
    ├── PlacaPedrao.kicad_pcb
    ├── PlacaPedrao.kicad_prl
    ├── Circuito.asc
    ├── Draft1.asc
    └── FootLip.pretty/Relay_Pedrao.kicad_mod
```

As fotos do roteiro da disciplina permanecem na cópia local e ficam de fora desta publicação.

## Resultados

Protótipo montado, vista superior. O LDR está à esquerda, o relé à direita, e há fios de ligação adicionais na placa.

![Placa do relé montada](RelêCima.jpeg)

A PCB no KiCad tem contorno retangular de 50 mm × 50 mm (`Edge.Cuts` de 94,4; 65,5 até 144,4; 115,5). Os footprints dos transistores são `TO-92_Inline`, o que coincide com a nota de fabricação.

Não há foto da face inferior neste repositório.

Comprovado:

- projeto completo em KiCad, com footprint local do relé
- simulação LTspice com varredura do LDR
- protótipo soldado
- registro explícito de falhas de layout, footprint e solda

Problemas anotados em `Problema relê.txt`:

1. organização dos componentes inadequada para a soldagem
2. footprint de transistor com terminais em linha, em vez do padrão triangular
3. ferro de solda quente demais; retrabalhos arrancaram trilhas

Limitações:

- o esquemático KiCad deixa resistores com valor genérico `R`
- não há medidas de limiar de comutação, histerese ou corrente da bobina
- `Draft1.asc` não simula o circuito do relé

## Execução

KiCad 9:

```
PlacaPedrao/PlacaPedrao.kicad_pro
```

LTspice:

```
PlacaPedrao/Circuito.asc
```

Os arquivos `.raw` não estão versionados. A simulação precisa ser reexecutada para obter formas de onda.

## Licença

A licença MIT ainda não foi aplicada neste repositório. O nome do titular e a confirmação formal de autoria estão pendentes.

O roteiro fotografado da disciplina *Ferramentas Computacionais para Projetos de Circuitos Eletrônicos*, Laboratório 2, UTFPR Campus Cornélio Procópio, não faz parte desta publicação.
