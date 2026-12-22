# Pisca-pisca — montagem discreta e caixa mecânica

## Apresentação

Primeiro exercício de placa deste conjunto: um circuito discreto que alterna dois LEDs, montado em fenolite, e uma caixa mecânica em CAD para acomodar o conjunto.

Não há esquemático, netlist nem lista de materiais neste diretório. A descrição elétrica abaixo se limita ao que as fotos mostram.

## Objetivo

Montar um pisca-pisca discreto em fenolite e modelar uma caixa mecânica para o conjunto.

## Tecnologias

- Placa de fenolite com trilhas artesanais
- Soldagem manual
- Fonte de bancada com garras jacaré
- CAD: arquivo `.f3d` e exportação `.step`

O pisca-pisca clássico de dois transistores é um astável: cada transistor conduz de forma alternada, os capacitores definem o tempo e os LEDs indicam o estado. As fotos mostram dois encapsulamentos TO-92, dois capacitores eletrolíticos, resistores e dois LEDs, um vermelho e um transparente. Isso é compatível com esse tipo de oscilador. Sem o esquema, valores de componentes e topologia exata não podem ser confirmados.

A caixa é um sólido CAD exportado pelo Autodesk Translation Framework, o que é consistente com Fusion 360. O STEP contém dois sólidos, `Corpo3` e `Corpo4`.

## Arquitetura

```mermaid
flowchart LR
    A[Fonte externa] --> B[Placa discreta]
    B --> C[LED 1]
    B --> D[LED 2]
    E[Caixa CAD] --> B
```

As fotos `Pisca1.jpeg` e `Pisca2.jpeg` registram os dois estados: LED esquerdo aceso e LED direito aceso. `ParteDeBaixo.jpeg` mostra o lado cobreado, com ilhas e trilhas contínuas.

```
.
├── Pisca Pisca/
│   ├── Pisca1.jpeg
│   ├── Pisca2.jpeg
│   └── ParteDeBaixo.jpeg
└── Caixa Pisca Pisca/
    ├── CaixaPiscaPisca v2.f3d
    └── CaixaPiscaPisca v2.step
```

## Resultados

![LED esquerdo aceso](Pisca%20Pisca/Pisca1.jpeg)

![LED direito aceso](Pisca%20Pisca/Pisca2.jpeg)

![Face cobreada da placa](Pisca%20Pisca/ParteDeBaixo.jpeg)

Não há foto da caixa montada. O `.f3d` não foi aberto nesta auditoria; o `.step` foi lido apenas no cabeçalho ISO-10303-21.

Comprovado:

- protótipo funcional o bastante para registrar os dois LEDs em estados opostos
- placa artesanal com alimentação por garras
- modelo mecânico em dois formatos

Não comprovado:

- valores de resistores e capacitores
- tensão de alimentação
- dimensões da placa e da caixa
- se a caixa chegou a ser fabricada

## Execução

Não há software de simulação neste projeto.

- Fotos: qualquer visualizador de imagens
- `CaixaPiscaPisca v2.f3d`: Autodesk Fusion 360
- `CaixaPiscaPisca v2.step`: qualquer CAD ou fatiador que importe STEP

O arquivo STEP está datado de 2025-07-07 e foi gerado por `Autodesk Translation Framework v14.4.0.0`.

## Licença

A licença MIT ainda não foi aplicada neste repositório. O nome do titular e a confirmação formal de autoria estão pendentes.
