# Layout do Amplificador Operacional em Policilício para Klayout

Este projeto contém scripts Python para gerar o layout de um amplificador operacional em policilício usando o software Klayout.

## Arquivos

- `layout_circuito.py`: Script principal com classe orientada a objetos para geração do layout
- `klayout_script.py`: Script simplificado para execução direta no Klayout

## Requisitos

- Klayout instalado (versão com suporte a Python/PyCell)
- Python 3.x

## Como Usar

### Método 1: Script Direto no Klayout

1. Abra o Klayout
2. Vá em **Tools > Macros > Development > Macro Development IDE**
3. Ou use **File > Run Script...**
4. Carregue o arquivo `klayout_script.py`
5. Execute o script (Ctrl+Enter ou botão Run)

### Método 2: Script Python Completo

1. Abra o terminal/PowerShell
2. Navegue até o diretório do projeto
3. Execute:
```bash
python layout_circuito.py
```

Ou importe no Klayout:
```python
exec(open('layout_circuito.py').read())
```

## Estrutura do Circuito

O layout implementa um amplificador operacional de 3 estágios:

### Estágio de Entrada (Diferencial)
- Par diferencial: Q76, Q77 (NMOS)
- Fonte de corrente: Q73 (NMOS)
- Espelho de corrente: Q74, Q75 (PMOS)
- Transistor de bias: Q72 (NMOS)
- Resistores: R31 (400k), R32 (10k), R33 (10k)

### Estágio de Saída (Classe AB)
- Transistor NMOS: Q64
- Transistor PMOS: Q71
- Resistores: R28 (4.7k), R30 (4.7k)
- Diodos: D1, D2 (1N4148)

### Compensação
- Capacitor C3 (33pF)

## Camadas do Layout

O script define as seguintes camadas (ajuste conforme seu processo de fabricação):

| Camada | Número | Tipo | Descrição |
|--------|--------|------|-----------|
| Poly | 1/0 | Policilício | Gates dos transistores e resistores |
| Active | 2/0 | Difusão Ativa | Regiões de source/drain |
| N+ | 3/0 | Implantação | Implantação N+ |
| P+ | 4/0 | Implantação | Implantação P+ |
| Contact | 5/0 | Contato | Vias de contato |
| Metal1 | 6/0 | Metal 1 | Primeira camada de metal |
| Metal2 | 7/0 | Metal 2 | Segunda camada de metal |
| Via | 8/0 | Via | Conexão entre Metal1 e Metal2 |

## Parâmetros de Tecnologia

Os parâmetros padrão são (em micrômetros):
- Largura mínima de policilício: 0.2 μm
- Largura mínima de metal: 0.25 μm
- Tamanho de contato: 0.22 μm
- Enclosure de contato: 0.05 μm
- Comprimento do canal NMOS: 0.5 μm
- Comprimento do canal PMOS: 0.5 μm

**Importante**: Ajuste estes valores conforme as regras de design (DRC) do seu processo de fabricação.

## Personalização

Para adaptar o layout ao seu processo:

1. Ajuste os números das camadas no dicionário `layers`
2. Modifique os parâmetros em `tech_params`
3. Altere as dimensões dos transistores conforme necessário
4. Verifique as regras de espaçamento mínimo

## Notas

- Este layout é uma representação simplificada. Para fabricação real, verifique:
  - Regras de design (DRC)
  - Simulação de extração (LVS)
  - Alinhamento de máscaras
  - Densidade de layout

- Os transistores BJT do esquemático original (BC547B, BC557B) são convertidos para MOSFETs no layout de CI.

## Suporte

Para mais informações sobre Klayout e PyCell, consulte:
- Documentação do Klayout: https://www.klayout.de/doc/
- Guia de PyCell: https://www.klayout.de/doc/manual/python_api.html
