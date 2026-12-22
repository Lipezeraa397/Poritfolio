"""
Script para executar diretamente no Klayout
Carregue este arquivo no Klayout através de: Tools > Macros > Development > Macro Development IDE
Ou execute: File > Run Script...
"""

import pya

# Obtém o layout atual ou cria um novo
try:
    # Tenta obter o layout atual da view
    layout_view = pya.Application.instance().main_window().current_view()
    layout = layout_view.active_cellview().layout()
    cell = layout_view.active_cellview().cell()
    print("Usando layout existente")
except:
    # Cria um novo layout se não houver um aberto
    layout = pya.Layout()
    cell = layout.create_cell("OPAMP_LAYOUT")
    print("Novo layout criado")

# Definição das camadas (ajuste conforme seu processo)
layers = {
    'poli': layout.layer(1, 0),      # Policilício
    'active': layout.layer(2, 0),    # Região ativa
    'nplus': layout.layer(3, 0),     # Implantação N+
    'pplus': layout.layer(4, 0),     # Implantação P+
    'contact': layout.layer(5, 0),   # Contatos
    'metal1': layout.layer(6, 0),    # Metal 1
    'metal2': layout.layer(7, 0),    # Metal 2
    'via': layout.layer(8, 0),       # Vias
}

# Parâmetros em micrômetros
min_poly_width = 0.2
min_metal_width = 0.25
contact_size = 0.22
contact_enc = 0.05

def draw_box(layer, x1, y1, x2, y2):
    """Auxiliar para desenhar retângulo"""
    box = pya.Box(x1, y1, x2, y2)
    cell.shapes(layer).insert(box)

def draw_contact(x, y):
    """Desenha um contato"""
    size = contact_size
    # Metal1
    draw_box(layers['metal1'], x - size/2, y - size/2, x + size/2, y + size/2)
    # Via
    draw_box(layers['contact'], x - size/2, y - size/2, x + size/2, y + size/2)

def draw_nmos(x, y, w=2.0, l=0.5):
    """Desenha transistor NMOS"""
    # Diffusion
    draw_box(layers['active'], x - w/2 - 0.25, y - l/2 - 0.25, x + w/2 + 0.25, y + l/2 + 0.25)
    # Gate (Poly)
    draw_box(layers['poli'], x - w/2 - 0.2, y - l/2 - 0.1, x + w/2 + 0.2, y + l/2 + 0.1)
    # N+
    draw_box(layers['nplus'], x - w/2 - 0.25, y - l/2 - 0.25, x + w/2 + 0.25, y + l/2 + 0.25)

def draw_pmos(x, y, w=4.0, l=0.5):
    """Desenha transistor PMOS"""
    # Diffusion
    draw_box(layers['active'], x - w/2 - 0.25, y - l/2 - 0.25, x + w/2 + 0.25, y + l/2 + 0.25)
    # Gate (Poly)
    draw_box(layers['poli'], x - w/2 - 0.2, y - l/2 - 0.1, x + w/2 + 0.2, y + l/2 + 0.1)
    # P+
    draw_box(layers['pplus'], x - w/2 - 0.25, y - l/2 - 0.25, x + w/2 + 0.25, y + l/2 + 0.25)

def draw_metal_wire(layer, x1, y1, x2, y2, w=0.25):
    """Desenha fio de metal"""
    if abs(x2 - x1) > abs(y2 - y1):
        draw_box(layer, min(x1, x2), min(y1, y2) - w/2, max(x1, x2), max(y1, y2) + w/2)
    else:
        draw_box(layer, min(x1, x2) - w/2, min(y1, y2), max(x1, x2) + w/2, max(y1, y2))

def draw_resistor(x, y, value_k=10, hor=True):
    """Desenha resistor em policilício"""
    length = value_k * 1.5
    width = 0.5
    if hor:
        draw_box(layers['poli'], x - length/2, y - width/2, x + length/2, y + width/2)
        draw_contact(x - length/2, y)
        draw_contact(x + length/2, y)
    else:
        draw_box(layers['poli'], x - width/2, y - length/2, x + width/2, y + length/2)
        draw_contact(x, y - length/2)
        draw_contact(x, y + length/2)

# === DESENHO DO CIRCUITO ===

# Estágio diferencial
cx, cy = 50, 50
sp = 10

# Q76, Q77 (par diferencial)
draw_nmos(cx - sp/2, cy, 4, 0.5)
draw_nmos(cx + sp/2, cy, 4, 0.5)

# Q73 (fonte de corrente)
draw_nmos(cx, cy - sp*1.5, 2, 0.5)

# Q74, Q75 (espelho de corrente)
draw_pmos(cx - sp/2, cy + sp*1.5, 6, 0.5)
draw_pmos(cx + sp/2, cy + sp*1.5, 6, 0.5)

# Q72 (bias)
draw_nmos(cx + sp*2, cy - sp*2, 1.5, 0.5)

# Resistores
draw_resistor(cx + sp*2.5, cy - sp*2, 400, False)  # R31
draw_resistor(cx - sp/2, cy + sp*2.5, 10, True)    # R32
draw_resistor(cx + sp/2, cy + sp*2.5, 10, True)    # R33

# Conexões
draw_metal_wire(layers['metal1'], cx - sp/2, cy - 2, cx, cy - sp*1.5 + 1)
draw_metal_wire(layers['metal1'], cx + sp/2, cy - 2, cx, cy - sp*1.5 + 1)
draw_metal_wire(layers['metal1'], cx - sp/2, cy + 2, cx - sp/2, cy + sp*1.5 - 2)
draw_metal_wire(layers['metal1'], cx + sp/2, cy + 2, cx + sp/2, cy + sp*1.5 - 2)

# Estágio de saída
cx2, cy2 = 150, 50
draw_nmos(cx2, cy2, 8, 0.5)      # Q64
draw_pmos(cx2, cy2 - sp, 8, 0.5) # Q71

draw_resistor(cx2 - sp*1.5, cy2 + sp*0.7, 4.7, False)  # R28
draw_resistor(cx2 + sp*1.5, cy2 - sp*1.3, 4.7, False)  # R30

# Conexão entre estágios
out_y = cy + sp*1.5 + 2
draw_metal_wire(layers['metal1'], cx + sp/2, out_y, cx2, out_y)
draw_metal_wire(layers['metal1'], cx2, out_y, cx2, cy2 + 2)

# Saída Vout
draw_metal_wire(layers['metal1'], cx2, cy2 - 2, cx2, cy2 - sp + 2)

# Entradas
draw_metal_wire(layers['metal1'], cx - sp/2, cy - 5, cx - sp/2, cy - 2)  # Vin-
draw_metal_wire(layers['metal1'], cx + sp/2, cy - 5, cx + sp/2, cy - 2)  # Vin+

# Alimentação
draw_metal_wire(layers['metal2'], 20, 100, 180, 100)  # VDD
draw_metal_wire(layers['metal2'], 20, 10, 180, 10)    # VSS

# Capacitor C3
cap_x, cap_y = cx, cy + 15
draw_box(layers['metal1'], cap_x - 2.5, cap_y - 2.5, cap_x + 2.5, cap_y + 2.5)
draw_box(layers['metal2'], cap_x - 2, cap_y - 2, cap_x + 3, cap_y + 3)

print("Layout gerado com sucesso!")
