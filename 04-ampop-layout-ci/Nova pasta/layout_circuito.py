"""
Script Python para Klayout - Layout do Amplificador Operacional em Policilício
Baseado no circuito esquemático fornecido
"""

import pya

class OpAmpLayout:
    def __init__(self, layout, cell):
        self.layout = layout
        self.cell = cell
        
        # Definição das camadas (ajuste conforme seu processo de fabricação)
        self.layers = {
            'poli': layout.layer(1, 0),      # Camada de policilício (Poly)
            'active': layout.layer(2, 0),    # Camada ativa (Active/Diffusion)
            'nplus': layout.layer(3, 0),     # N+ implant
            'pplus': layout.layer(4, 0),     # P+ implant
            'contact': layout.layer(5, 0),   # Contatos (Contact)
            'metal1': layout.layer(6, 0),    # Metal 1
            'metal2': layout.layer(7, 0),    # Metal 2
            'via': layout.layer(8, 0),       # Via entre Metal1 e Metal2
        }
        
        # Parâmetros de tecnologia (em micrômetros)
        self.tech_params = {
            'min_poly_width': 0.2,
            'min_metal_width': 0.25,
            'contact_size': 0.22,
            'contact_enclosure': 0.05,
            'min_spacing': 0.2,
            'nmos_length': 0.5,
            'pmos_length': 0.5,
            'nmos_width': 2.0,
            'pmos_width': 4.0,
        }
    
    def draw_rectangle(self, layer, x1, y1, x2, y2):
        """Desenha um retângulo na camada especificada"""
        box = pya.Box(x1, y1, x2, y2)
        self.cell.shapes(layer).insert(box)
        return box
    
    def draw_contact(self, x, y, size=None):
        """Desenha um contato (via)"""
        if size is None:
            size = self.tech_params['contact_size']
        
        enc = self.tech_params['contact_enclosure']
        
        # Contato em Metal1
        self.draw_rectangle(self.layers['metal1'], 
                          x - size/2, y - size/2, 
                          x + size/2, y + size/2)
        
        # Via
        self.draw_rectangle(self.layers['contact'], 
                          x - size/2, y - size/2, 
                          x + size/2, y + size/2)
    
    def draw_nmos_transistor(self, x, y, width=None, length=None):
        """Desenha um transistor NMOS"""
        if width is None:
            width = self.tech_params['nmos_width']
        if length is None:
            length = self.tech_params['nmos_length']
        
        # Região ativa (diffusion)
        active_width = width + 0.5
        active_length = length + 0.5
        self.draw_rectangle(self.layers['active'], 
                          x - active_width/2, y - active_length/2,
                          x + active_width/2, y + active_length/2)
        
        # Gate de policilício
        poly_width = active_width + 0.4
        self.draw_rectangle(self.layers['poli'], 
                          x - poly_width/2, y - length/2 - 0.1,
                          x + poly_width/2, y + length/2 + 0.1)
        
        # Implantação N+
        self.draw_rectangle(self.layers['nplus'], 
                          x - active_width/2, y - active_length/2,
                          x + active_width/2, y + active_length/2)
        
        return {'x': x, 'y': y, 'width': width, 'length': length}
    
    def draw_pmos_transistor(self, x, y, width=None, length=None):
        """Desenha um transistor PMOS"""
        if width is None:
            width = self.tech_params['pmos_width']
        if length is None:
            length = self.tech_params['pmos_length']
        
        # Região ativa (diffusion)
        active_width = width + 0.5
        active_length = length + 0.5
        self.draw_rectangle(self.layers['active'], 
                          x - active_width/2, y - active_length/2,
                          x + active_width/2, y + active_length/2)
        
        # Gate de policilício
        poly_width = active_width + 0.4
        self.draw_rectangle(self.layers['poli'], 
                          x - poly_width/2, y - length/2 - 0.1,
                          x + poly_width/2, y + length/2 + 0.1)
        
        # Implantação P+
        self.draw_rectangle(self.layers['pplus'], 
                          x - active_width/2, y - active_length/2,
                          x + active_width/2, y + active_length/2)
        
        return {'x': x, 'y': y, 'width': width, 'length': length}
    
    def draw_metal_wire(self, layer, x1, y1, x2, y2, width=None):
        """Desenha um fio de metal"""
        if width is None:
            width = self.tech_params['min_metal_width']
        
        # Determina a direção do fio
        if abs(x2 - x1) > abs(y2 - y1):
            # Fio horizontal
            y_min = min(y1, y2) - width/2
            y_max = max(y1, y2) + width/2
            x_min = min(x1, x2)
            x_max = max(x1, x2)
        else:
            # Fio vertical
            x_min = min(x1, x2) - width/2
            x_max = max(x1, x2) + width/2
            y_min = min(y1, y2)
            y_max = max(y1, y2)
        
        self.draw_rectangle(layer, x_min, y_min, x_max, y_max)
    
    def draw_resistor(self, x, y, value_kohm=10, orientation='horizontal'):
        """Desenha um resistor usando policilício"""
        # Largura e comprimento do resistor baseado no valor
        length = value_kohm * 2.0  # Escala aproximada
        width = 0.5
        
        if orientation == 'horizontal':
            self.draw_rectangle(self.layers['poli'], 
                              x - length/2, y - width/2,
                              x + length/2, y + width/2)
            # Contatos nas extremidades
            self.draw_contact(x - length/2, y)
            self.draw_contact(x + length/2, y)
        else:
            self.draw_rectangle(self.layers['poli'], 
                              x - width/2, y - length/2,
                              x + width/2, y + length/2)
            # Contatos nas extremidades
            self.draw_contact(x, y - length/2)
            self.draw_contact(x, y + length/2)
    
    def draw_input_stage(self, x_center, y_center):
        """Desenha o estágio diferencial de entrada"""
        spacing = 10.0
        
        # Par diferencial NMOS (Q76, Q77)
        q76 = self.draw_nmos_transistor(x_center - spacing/2, y_center, width=4.0)
        q77 = self.draw_nmos_transistor(x_center + spacing/2, y_center, width=4.0)
        
        # Fonte de corrente NMOS (Q73)
        q73 = self.draw_nmos_transistor(x_center, y_center - spacing * 1.5, width=2.0)
        
        # Espelho de corrente PMOS (Q74, Q75)
        q74 = self.draw_pmos_transistor(x_center - spacing/2, y_center + spacing * 1.5, width=6.0)
        q75 = self.draw_pmos_transistor(x_center + spacing/2, y_center + spacing * 1.5, width=6.0)
        
        # Transistor de bias (Q72)
        q72 = self.draw_nmos_transistor(x_center + spacing * 2, y_center - spacing * 2, width=1.5)
        
        # Resistores
        r31 = {'x': x_center + spacing * 2.5, 'y': y_center - spacing * 2}
        r32 = {'x': x_center - spacing/2, 'y': y_center + spacing * 2.5}
        r33 = {'x': x_center + spacing/2, 'y': y_center + spacing * 2.5}
        
        self.draw_resistor(r31['x'], r31['y'], value_kohm=400, orientation='vertical')
        self.draw_resistor(r32['x'], r32['y'], value_kohm=10, orientation='horizontal')
        self.draw_resistor(r33['x'], r33['y'], value_kohm=10, orientation='horizontal')
        
        # Conexões com Metal1
        # Conexão dos emissores do par diferencial
        self.draw_metal_wire(self.layers['metal1'],
                           q76['x'], q76['y'] - 2,
                           q73['x'], q73['y'] + 1)
        self.draw_metal_wire(self.layers['metal1'],
                           q77['x'], q77['y'] - 2,
                           q73['x'], q73['y'] + 1)
        
        # Conexão do espelho de corrente
        self.draw_metal_wire(self.layers['metal1'],
                           q74['x'], q74['y'] + 2,
                           q76['x'], q76['y'] + 2)
        self.draw_metal_wire(self.layers['metal1'],
                           q75['x'], q75['y'] + 2,
                           q77['x'], q77['y'] + 2)
        
        return {
            'q72': q72, 'q73': q73, 'q74': q74, 'q75': q75,
            'q76': q76, 'q77': q77,
            'r31': r31, 'r32': r32, 'r33': r33
        }
    
    def draw_output_stage(self, x_center, y_center, input_y):
        """Desenha o estágio de saída classe AB"""
        spacing = 8.0
        
        # Transistor NPN de saída (Q64)
        q64 = self.draw_nmos_transistor(x_center, y_center, width=8.0)
        
        # Transistor PNP de saída (Q71)
        q71 = self.draw_pmos_transistor(x_center, y_center - spacing, width=8.0)
        
        # Diodos D1 e D2 (implementados como transistores conectados como diodo)
        d1_x = x_center - spacing
        d2_x = x_center + spacing
        
        # Resistores
        r28 = {'x': x_center - spacing * 1.5, 'y': y_center + spacing * 0.7}
        r30 = {'x': x_center + spacing * 1.5, 'y': y_center - spacing * 1.3}
        
        self.draw_resistor(r28['x'], r28['y'], value_kohm=4.7, orientation='vertical')
        self.draw_resistor(r30['x'], r30['y'], value_kohm=4.7, orientation='vertical')
        
        # Conexões
        # Saída Vout (entre Q64 e Q71)
        self.draw_metal_wire(self.layers['metal1'],
                           q64['x'], q64['y'] - 2,
                           q71['x'], q71['y'] + 2)
        
        # Conexão com estágio anterior
        self.draw_metal_wire(self.layers['metal1'],
                           q64['x'], input_y,
                           q64['x'], q64['y'] + 2)
        
        return {'q64': q64, 'q71': q71, 'r28': r28, 'r30': r30}
    
    def draw_compensation_capacitor(self, x, y):
        """Desenha o capacitor de compensação C3"""
        size = 5.0
        
        # Placa inferior (Metal1)
        self.draw_rectangle(self.layers['metal1'],
                          x - size/2, y - size/2,
                          x + size/2, y + size/2)
        
        # Placa superior (Metal2) com offset para capacitância
        offset = 0.5
        self.draw_rectangle(self.layers['metal2'],
                          x - size/2 + offset, y - size/2 + offset,
                          x + size/2 + offset, y + size/2 + offset)
        
        # Via entre as camadas
        via_spacing = 1.0
        for i in range(-1, 2):
            for j in range(-1, 2):
                self.draw_contact(x + i * via_spacing, y + j * via_spacing)
    
    def draw_complete_circuit(self):
        """Desenha o circuito completo do amplificador operacional"""
        # Posicionamento geral
        stage1_x = 50.0
        stage1_y = 50.0
        stage2_x = 150.0
        stage2_y = 50.0
        
        # Estágio de entrada
        input_stage = self.draw_input_stage(stage1_x, stage1_y)
        
        # Capacitor de compensação C3
        comp_x = stage1_x
        comp_y = stage1_y + 15.0
        self.draw_compensation_capacitor(comp_x, comp_y)
        
        # Conexão do capacitor
        self.draw_metal_wire(self.layers['metal1'],
                           input_stage['q74']['x'], input_stage['q74']['y'] + 2,
                           comp_x, comp_y - 2.5)
        
        # Estágio de saída
        output_y = input_stage['q75']['y'] + 2
        output_stage = self.draw_output_stage(stage2_x, stage2_y, output_y)
        
        # Conexão entre estágios
        self.draw_metal_wire(self.layers['metal1'],
                           input_stage['q75']['x'], output_y,
                           output_stage['q64']['x'], output_y)
        
        # Alimentação VDD (Metal2)
        vdd_y = 100.0
        self.draw_metal_wire(self.layers['metal2'],
                           20.0, vdd_y,
                           180.0, vdd_y)
        
        # Alimentação VSS (Metal2)
        vss_y = 10.0
        self.draw_metal_wire(self.layers['metal2'],
                           20.0, vss_y,
                           180.0, vss_y)
        
        # Entrada Vin+
        vin_plus_x = input_stage['q77']['x']
        vin_plus_y = input_stage['q77']['y'] - 5
        self.draw_metal_wire(self.layers['metal1'],
                           vin_plus_x, vin_plus_y,
                           vin_plus_x, input_stage['q77']['y'] - 2)
        
        # Entrada Vin-
        vin_minus_x = input_stage['q76']['x']
        vin_minus_y = input_stage['q76']['y'] - 5
        self.draw_metal_wire(self.layers['metal1'],
                           vin_minus_x, vin_minus_y,
                           vin_minus_x, input_stage['q76']['y'] - 2)
        
        # Saída Vout
        vout_x = output_stage['q64']['x']
        vout_y = output_stage['q64']['y'] - 3
        self.draw_metal_wire(self.layers['metal1'],
                           vout_x, output_stage['q64']['y'] - 2,
                           vout_x, vout_y)


def main():
    """Função principal para gerar o layout"""
    # Cria um novo layout
    layout = pya.Layout()
    
    # Cria uma nova célula
    cell = layout.create_cell("OPAMP_LAYOUT")
    
    # Cria a instância do layout do amplificador
    opamp = OpAmpLayout(layout, cell)
    
    # Desenha o circuito completo
    opamp.draw_complete_circuit()
    
    print("Layout do amplificador operacional criado com sucesso!")
    print(f"Célula criada: {cell.name}")
    print(f"Número de shapes: {cell.shapes(1).size()}")
    
    # Salva o layout (descomente a linha abaixo para salvar)
    # layout.write("opamp_layout.gds")
    
    return layout, cell


# Executa o script se for chamado diretamente
if __name__ == "__main__":
    main()
