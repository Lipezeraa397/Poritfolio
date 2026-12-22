# Portfólio — Engenharia Eletrônica

Repositório acadêmico com dez projetos de processamento de sinais biomédicos, circuitos analógicos, layout de circuito integrado, placas de circuito impresso e modelagem mecânica.

Os trabalhos foram desenvolvidos no contexto da formação em Engenharia Eletrônica da UTFPR. As fotografias de bancada identificam o campus e os equipamentos de laboratório; o roteiro do circuito com relé cita a UTFPR — Campus Cornélio Procópio.

Este portfólio reúne código, simulações, arquivos de CAD e registros experimentais. Cada pasta tem um README próprio, com o que está implementado, como abrir ou executar o material e quais limitações foram observadas nos arquivos.

## Áreas demonstradas

| Área | Onde aparece |
|---|---|
| Processamento de sinais biomédicos | [01-ecgsim](01-ecgsim/), [03-biopotenciais](03-biopotenciais/) |
| Imagens médicas e visualização 3D | [02-tomografia-computadorizada](02-tomografia-computadorizada/) |
| Circuitos analógicos e simulação SPICE | [04-ampop-layout-ci](04-ampop-layout-ci/), [06-dpc-rele](06-dpc-rele/), [07-dpc-placa-final](07-dpc-placa-final/), [10-pratica-4](10-pratica-4/) |
| Layout de CI e dimensionamento físico | [04-ampop-layout-ci](04-ampop-layout-ci/) |
| PCB, montagem e instrumentação | [05-dpc-pisca-pisca](05-dpc-pisca-pisca/), [06-dpc-rele](06-dpc-rele/), [07-dpc-placa-final](07-dpc-placa-final/), [09-microeletronica](09-microeletronica/) |
| CAD mecânico | [05-dpc-pisca-pisca](05-dpc-pisca-pisca/), [08-dpc-suporte-celular](08-dpc-suporte-celular/) |

## Índice dos projetos

### 01 — ECGsim

Pipeline em Python e MATLAB para importar um caso exportado pelo ECGsim, alinhar potencial transmembrana e ECG, filtrar o sinal, estimar o instante de ativação e visualizar o resultado em um dashboard Streamlit.

- **Tecnologias:** Python, MATLAB, Streamlit, Plotly, SciPy, pytest
- **Competências:** leitura de formatos do ECGsim, filtragem digital, detecção de QRS, integração MATLAB–Python, interface didática
- **Pasta:** [01-ecgsim](01-ecgsim/)
- **Repositório individual:** [Lipezeraa397/01-ecgsim](https://github.com/Lipezeraa397/01-ecgsim)

![Sobreposição TMP versus ECG](01-ecgsim/analysis_export/overlay_first_node_lead.png)

### 02 — Tomografia computadorizada

Reconstrução de volume a partir de série DICOM de TC de crânio, com cortes ortogonais, projeção de máxima intensidade e isosuperfície 3D.

- **Tecnologias:** Python, pydicom, NumPy, scikit-image, Matplotlib, PyVista
- **Competências:** leitura DICOM, conversão para unidades Hounsfield, janelamento, marching cubes, visualização volumétrica
- **Pasta:** [02-tomografia-computadorizada](02-tomografia-computadorizada/)
- **Repositório individual:** [Lipezeraa397/02-tomografia-computadorizada](https://github.com/Lipezeraa397/02-tomografia-computadorizada)

### 03 — Biopotenciais

Comparação entre ritmo sinusal e fibrilação atrial em ECG: filtragem passa-banda, detecção de picos R, intervalos RR, SDNN e espectro por FFT.

- **Tecnologias:** Python, NumPy, Pandas, SciPy, Matplotlib
- **Competências:** filtragem Butterworth de fase zero, detecção de QRS, variabilidade RR, análise espectral
- **Pasta:** [03-biopotenciais](03-biopotenciais/)
- **Repositório individual:** [Lipezeraa397/03-biopotenciais](https://github.com/Lipezeraa397/03-biopotenciais)

![Comparação temporal entre ritmo sinusal e fibrilação atrial](03-biopotenciais/outputs/figures/01_sinais_tempo.png)

### 04 — AmpOp e layout de CI

Projeto de amplificador operacional discreto com BJTs, simulações em LTspice e Simscape, dimensionamento de resistores, capacitor e transistores em MATLAB e geração de layout educacional no KLayout.

- **Tecnologias:** LTspice, MATLAB, Simulink/Simscape, KLayout, Python
- **Competências:** topologias de AmpOp, polarização por espelhos de corrente, compensação, regras geométricas de layout
- **Pasta:** [04-ampop-layout-ci](04-ampop-layout-ci/)
- **Repositório individual:** [Lipezeraa397/04-ampop-layout-ci](https://github.com/Lipezeraa397/04-ampop-layout-ci)

![Esquemático de referência do amplificador diferencial](04-ampop-layout-ci/Rasbiscos.png)

### 05 — Pisca-pisca

Montagem discreta em placa de fenolite, com dois LEDs que se alternam, e caixa mecânica modelada em CAD e exportada em STEP.

- **Tecnologias:** montagem em fenolite, soldagem, Fusion 360 / STEP
- **Competências:** circuito oscilador discreto, fabricação artesanal de placa, integração eletromecânica
- **Pasta:** [05-dpc-pisca-pisca](05-dpc-pisca-pisca/)
- **Repositório individual:** [Lipezeraa397/05-dpc-pisca-pisca](https://github.com/Lipezeraa397/05-dpc-pisca-pisca)

![Protótipo do pisca-pisca com um LED aceso](05-dpc-pisca-pisca/Pisca%20Pisca/Pisca1.jpeg)

### 06 — Relé foto-sensível

Circuito que comuta um relé conforme a iluminação medida por LDR, com simulação em LTspice, esquemático e PCB no KiCad e protótipo montado.

- **Tecnologias:** LTspice, KiCad 9, LDR, transistores BC547/BC557, relé
- **Competências:** condicionamento de sensor óptico, acionamento de carga indutiva, footprint próprio, fabricação de PCB
- **Pasta:** [06-dpc-rele](06-dpc-rele/)
- **Repositório individual:** [Lipezeraa397/06-dpc-rele](https://github.com/Lipezeraa397/06-dpc-rele)

![Placa montada do circuito com relé](06-dpc-rele/RelêCima.jpeg)

### 07 — Placa final: termômetro com ICL7107

Condicionamento da tensão VBE de um transistor para leitura em conversor ICL7107, com simulação térmica no LTspice e projeto de PCB no KiCad.

- **Tecnologias:** LTspice, KiCad 9, OP07, ICL7107, displays HDSP-7501
- **Competências:** sensor de temperatura por junção PN, ganho e compensação de offset, conversão A/D com display, layout de placa mista
- **Pasta:** [07-dpc-placa-final](07-dpc-placa-final/)
- **Repositório individual:** [Lipezeraa397/07-dpc-placa-final](https://github.com/Lipezeraa397/07-dpc-placa-final)

### 08 — Suporte de celular

Peça mecânica modelada em CAD, disponível em formato nativo Fusion 360 e em STEP.

- **Tecnologias:** Fusion 360, STEP AP214
- **Competências:** modelagem de sólido, exportação neutra para fabricação
- **Pasta:** [08-dpc-suporte-celular](08-dpc-suporte-celular/)
- **Repositório individual:** [Lipezeraa397/08-dpc-suporte-celular](https://github.com/Lipezeraa397/08-dpc-suporte-celular)

### 09 — Microeletrônica

Três ensaios de bancada: resistor de grafite em celulose, inversor CMOS e família de espelhos de corrente com transistor array.

- **Tecnologias:** multímetro, osciloscópio, gerador de funções, protoboard
- **Competências:** resistência de filme, atraso e ganho de inversor CMOS, casamento de corrente, efeito Early, Widlar e Wilson
- **Pasta:** [09-microeletronica](09-microeletronica/)
- **Repositório individual:** [Lipezeraa397/09-microeletronica](https://github.com/Lipezeraa397/09-microeletronica)

![Montagem do espelho de corrente simples](09-microeletronica/03-espelhos-corrente/Figura%202%20espelho%20simples.jpeg)

### 10 — Prática 4: condicionamento do LM35

Condicionamento da saída do LM35 com amplificadores operacionais, comparação entre topologias no LTspice e no Simulink, varredura de resistor no MATLAB e medições de bancada.

- **Tecnologias:** LTspice, Simulink/Simscape, MATLAB, LM35
- **Competências:** ganho e deslocamento de nível, subtrator, amplificador de instrumentação, confronto teoria–simulação–medida
- **Pasta:** [10-pratica-4](10-pratica-4/)
- **Repositório individual:** [Lipezeraa397/10-pratica-4](https://github.com/Lipezeraa397/10-pratica-4)

## Competências técnicas

- Aquisição e interpretação de sinais biomédicos e imagens DICOM
- Filtragem digital, detecção de eventos e análise espectral
- Modelagem e simulação de circuitos analógicos
- Polarização com espelhos de corrente e estágios de AmpOp
- Dimensionamento geométrico para layout de CI
- Esquemático, footprint e PCB
- Montagem, soldagem e medição em bancada
- Modelagem mecânica e exportação STEP
- Organização de pipeline reprodutível em Python, com testes automatizados no projeto ECGsim

## Ferramentas e tecnologias

| Categoria | Itens identificados nos arquivos |
|---|---|
| Linguagens | Python, MATLAB |
| Bibliotecas Python | NumPy, Pandas, SciPy, Matplotlib, Streamlit, Plotly, pydicom, scikit-image, PyVista |
| Simulação | LTspice, Simulink, Simscape Electrical |
| Layout e PCB | KLayout, KiCad 9 |
| CAD | Fusion 360, STEP |
| Instrumentação | multímetro Minipa/Politerm, osciloscópios Tektronix TBS1000C e TDS2002B, gerador Politerm POL-40 |
| Formatos de dados | CSV, MAT, DICOM, GDS, `.asc`, `.kicad_pcb`, `.slx` |

## Licença

A licença MIT ainda não foi aplicada neste repositório. O nome do titular e a confirmação formal de autoria estão pendentes.

Materiais de terceiros permanecem com seus próprios direitos e não fazem parte desta publicação enquanto a origem e a permissão não forem confirmadas: rotinas e malhas do ECGsim, exemplos Simscape da MathWorks, figuras de TC/COVID-19, imagens ilustrativas de origem não confirmada e o roteiro fotografado da disciplina. As ferramentas LTspice, KiCad, KLayout, MATLAB e Fusion 360 também permanecem com as licenças dos respectivos fabricantes.

## Contato

Os arquivos deste repositório não registram e-mail, telefone ou perfil profissional. Esses dados precisam ser acrescentados pelo autor antes da publicação.

## Observação sobre a pasta 09

A pasta correspondente aos ensaios de laboratório está nomeada `09-microeletronica`. O conteúdo é de microeletrônica experimental, não um conjunto genérico de relatórios de laboratório.
