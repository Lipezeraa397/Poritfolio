# Suporte de celular — modelagem mecânica

## Apresentação

Peça mecânica de apoio para celular, modelada em CAD. O diretório contém o arquivo nativo e a exportação STEP. Não há circuito eletrônico, desenho técnico cotado nem foto da peça fabricada.

## Objetivo

Modelar um suporte mecânico para celular e exportar o sólido em STEP.

## Tecnologias

- Autodesk Fusion 360, inferido pelo `.f3d` e pelo gerador do STEP
- STEP AP214

O arquivo STEP está no esquema `AUTOMOTIVE_DESIGN` (AP214) e foi gerado pelo Autodesk Translation Framework, o que é consistente com exportação a partir do Fusion 360. O sólido interno está nomeado `Corpo1`. O produto STEP chama-se `SuporteCelular`, revisão `SuporteCelular v1`.

Sem abrir o modelo em um CAD, não é possível confirmar ângulo de apoio, espessura, folgas ou material previsto.

## Arquitetura

```mermaid
flowchart LR
    A[SuporteCelular v1.f3d] --> B[Exportação STEP]
    B --> C[SuporteCelular v1.step]
    C --> D[CAD, visualizador ou fatiador]
```

```
.
├── SuporteCelular v1.f3d
└── SuporteCelular v1.step
```

## Resultados

Não há imagem da peça neste diretório. Qualquer captura precisaria ser gerada a partir do CAD.

O STEP registra:

- data: 2025-07-07T16:12:41-03:00
- sistema de origem: Autodesk Translation Framework v14.4.0.0
- um sólido BREP

Comprovado:

- existe um modelo editável e uma exportação neutra
- o STEP é um sólido único, não uma montagem com vários produtos nomeados

Não comprovado:

- dimensões
- material e processo de fabricação
- se a peça foi impressa ou usinada
- encaixe com um modelo específico de celular

## Execução

- `SuporteCelular v1.f3d`: Autodesk Fusion 360
- `SuporteCelular v1.step`: FreeCAD, Fusion 360, SolidWorks, ou fatiador com importação STEP

Não há script de geração. A peça precisa ser aberta manualmente.

## Licença

A licença MIT ainda não foi aplicada neste repositório. O nome do titular e a confirmação formal de autoria estão pendentes.
