clear; close all; clc;

%% ===================== PARÂMETROS DO PROCESSO (substitua pelos valores reais) =====================
% Valores de exemplo: substitua pelos valores reais do seu processo/foundry
Cox = 4e-3;            % F/m^2 (ex.: 4 fF/µm^2 = 4e-3 F/m^2). Substitua pelo valor real.
Rsq_n = 80;            % ohm/sq para n-diff (exemplo)
Rsq_p = 120;           % ohm/sq para p-diff (exemplo)
Wmin_n = 1.2e-6;       % largura mínima n-diff (m)
Wmin_p = 1.2e-6;       % largura mínima p-diff (m)
Lmax = 200e-6;         % comprimento máximo para um segmento antes de serpentear (m)
spacing = 0.5e-6;      % espaçamento entre segmentos (m) para layout compacto
metal_overhead = 2e-6; % margem para vias / pads ao redor (m)

outfolder = './ic_layout_outputs';
if ~exist(outfolder,'dir'), mkdir(outfolder); end

%% ===================== LISTA DE ELEMENTOS DO PROJETO =====================
% Defina os resistores: cada linha = [valor_ohm, tipo] com tipo 'n' ou 'p'
% Exemplo: { 1000, 'n', 'R1' } -> 1k ohm n-diff resistor named R1
ResList = {
    100, 'p', 'R1'; %R44 - resistor do emissor do emissor comum
    360, 'p', 'R2'; %R44 - resistor do emissor do emissor comum
    10000, 'p', 'R3'; %R45 - resistor de coletor do emissor comum
    20000,'p', 'Rbias'; %Rbias - R41 resistor da corrente de Bias

};

% Defina capacitores: each row = [C_F, type, name]
% type can be 'poly', 'metal' or 'mos' (script treats as parallel-plate using Cox)
CapList = {
    5e-12, 'poly', 'Cdom2';
};

%% ===================== FUNÇÕES AUXILIARES (internas) =====================
% função: escolher Rsq e Wmin de acordo com tipo
get_process_params = @(type) deal( ...
    strcmp(type,'n')*Rsq_n + strcmp(type,'p')*Rsq_p, ...
    strcmp(type,'n')*Wmin_n + strcmp(type,'p')*Wmin_p ...
);

% arredonda para múltiplos de quantização mínima (1 nm -> ajustar se precisar)
quantize = @(x,q) round(x/q)*q;

%% ===================== PROCESSA RESISTORES =====================
ResResults = cell(size(ResList,1),10); % name, R, type, Rsq, Nsq, W, L_segment, nseg, format, bbox [x y w h]
cursor_x = 0; cursor_y = 0; vgap = 20e-6; hgap = 20e-6; % pos para plot empacotado

figure('Units','pixels','Position',[100 100 1400 900]);
ax = axes; hold on; axis equal; box on;
title('Layouts de resistores e capacitores (escala real)');
xlabel('x (m)'); ylabel('y (m)');
colormap = lines(10);
color_idx = 1;

for k=1:size(ResList,1)
    Rval = ResList{k,1};
    rtype = ResList{k,2};
    rname = ResList{k,3};
    
    [Rsq, Wmin] = get_process_params(rtype);
    % proteção para caso Rsq=0
    if Rsq<=0, error('Rsq inválido para o tipo %s', rtype); end
    
    Nsq = Rval / Rsq; % número de quadrados
    if Nsq < 1e-6, Nsq = 1e-6; end
    Ltot = Nsq * Wmin; % comprimento total (m)
    
    % decide serpentina: se Ltot > Lmax então serpentear
    if Ltot <= Lmax
        nseg = 1;
        Lseg = Ltot;
        W = Wmin;
        formato = 'Retangular';
        % bounding box
        w_box = Lseg + 2*metal_overhead;
        h_box = W + 2*metal_overhead;
        % pos
        x0 = cursor_x + metal_overhead;
        y0 = cursor_y + metal_overhead;
        % desenha retângulo representando resistor
        rectangle('Position',[x0,y0,Lseg,W],'FaceColor',0.9*[1 1 1],'EdgeColor','k');
    else
        % serpentina compacta automática
        nseg = ceil(Ltot / Lmax);
        % tentaremos colocar nseg segmentos de comprimento Lseg <= Lmax
        Lseg = Ltot / nseg;
        % para design compacto, tente maximizar W multiplicando Wmin por um factor até que
        % a largura total do bloco fique razoável (heurística)
        % compute number columns (numCols) to pack serpentina into nearly square box
        area_needed = Ltot * Wmin;
        approx_side = sqrt(area_needed);
        numCols = max(1, round(approx_side / (Lseg + spacing)));
        if numCols < 1, numCols = 1; end
        % recompute rows and final width
        rows = ceil(nseg / numCols);
        W = max(Wmin, (area_needed / (rows*Lseg)));
        formato = sprintf('Serpentina %d seg (%d x %d)', nseg, rows, numCols);
        % bounding box
        w_box = numCols*(Lseg + spacing) + 2*metal_overhead;
        h_box = rows*(W + spacing) + 2*metal_overhead;
        % pos top-left
        x0 = cursor_x + metal_overhead;
        y0 = cursor_y + metal_overhead;
        % desenha serpentina: grid fill
        seg = 0;
        for col=1:numCols
            for row=1:rows
                seg = seg + 1;
                if seg > nseg, break; end
                px = x0 + (col-1)*(Lseg+spacing);
                py = y0 + (row-1)*(W+spacing);
                rectangle('Position',[px, py, Lseg, W],'FaceColor',0.9*[1 1 1],'EdgeColor','k');
            end
        end
    end
    
    % escreve label
    text(x0, y0 - 1.5*metal_overhead, sprintf('%s: %.3g \\Omega (%s)', rname, Rval, formato),'FontSize',8);
    
    % store results
    ResResults{k,1} = rname;
    ResResults{k,2} = Rval;
    ResResults{k,3} = rtype;
    ResResults{k,4} = Rsq;
    ResResults{k,5} = Nsq;
    ResResults{k,6} = W;
    ResResults{k,7} = Lseg;
    ResResults{k,8} = nseg;
    ResResults{k,9} = formato;
    ResResults{k,10} = [x0 y0 w_box h_box];
    
    % advance cursor
    cursor_x = cursor_x + w_box + hgap;
    if cursor_x > 1.0e-3 % wrap row heuristic (1 mm)
        cursor_x = 0;
        cursor_y = cursor_y - (h_box + vgap + 2*metal_overhead);
    end
end

%% ===================== PROCESSA CAPACITORES =====================
CapResults = cell(size(CapList,1),7); % name, C, area, L, W, bbox, type
for k=1:size(CapList,1)
    Cval = CapList{k,1};
    ctype = CapList{k,2};
    cname = CapList{k,3};
    
    % área necessária (Cox em F/m^2)
    Area = Cval / Cox;
    % proporção quadrada inicial
    L = sqrt(Area);
    W = L;
    % garantir mínimos
    if L < 2e-6
        L = 2e-6;
        W = Area / L;
    end
    if W < 2e-6
        W = 2e-6;
        L = Area / W;
    end
    
    % posição para plot (append after resistors)
    x0 = cursor_x + metal_overhead;
    y0 = cursor_y + metal_overhead;
    rectangle('Position',[x0, y0, L, W],'FaceColor',0.7*[1 1 1],'EdgeColor','b');
    text(x0, y0 - 1.5*metal_overhead, sprintf('%s: %.1f pF (%.1f µm^2)', cname, Cval*1e12, Area*1e12),'FontSize',8,'Color','b');
    
    % store
    CapResults{k,1} = cname;
    CapResults{k,2} = Cval;
    CapResults{k,3} = Area;
    CapResults{k,4} = L;
    CapResults{k,5} = W;
    CapResults{k,6} = [x0 y0 L+2*metal_overhead W+2*metal_overhead];
    CapResults{k,7} = ctype;
    
    cursor_x = cursor_x + L + hgap;
    if cursor_x > 1.0e-3
        cursor_x = 0;
        cursor_y = cursor_y - (W + vgap + 2*metal_overhead);
    end
end

%% ===================== FINALIZAÇÃO: TABELAS E EXPORTS =====================
% cria tabelas
Tres = cell2table(ResResults, 'VariableNames', {'Name','R_Ohms','Type','Rsq','Nsq','W_m','Lseg_m','Nseg','Format','BBox'});
Tcap = cell2table(CapResults, 'VariableNames', {'Name','C_F','Area_m2','L_m','W_m','BBox','Type'});

% salva CSV
writetable(Tres, fullfile(outfolder,'resistors_dimensions.csv'));
writetable(Tcap, fullfile(outfolder,'capacitors_dimensions.csv'));

% salva PNG da figura
frame = getframe(gcf);
im = frame2im(frame);
imwrite(im, fullfile(outfolder,'layout_snapshot.png'));

% exporta SVG (simples) para cada resistor e capacitor
% NOTA: SVG export simples via matlab: usa print -> -dsvg toda figura; aqui geramos arquivos SVG individuais desenhando elementos pequenos.
for k=1:height(Tres)
    name = Tres.Name{k};
    bbox = Tres.BBox{k};
    % cria figura minúscula para o elemento
    f = figure('Visible','off','Units','pixels','Position',[100 100 400 200]);
    ax2 = axes('Parent',f); hold on; axis equal; axis off;
    rectangle('Position',[0 0 bbox(3)-2*metal_overhead bbox(4)-2*metal_overhead],'FaceColor',0.9*[1 1 1],'EdgeColor','k');
    text(0, -0.5*metal_overhead, sprintf('%s: %.3g \\Omega', name, Tres.R_Ohms(k)),'FontSize',10);
    svgpath = fullfile(outfolder, sprintf('%s.svg', name));
    print(f, svgpath, '-dsvg');
    close(f);
end

for k=1:height(Tcap)
    name = Tcap.Name{k};
    bbox = Tcap.BBox{k};
    f = figure('Visible','off','Units','pixels','Position',[100 100 400 200]);
    ax2 = axes('Parent',f); hold on; axis equal; axis off;
    rectangle('Position',[0 0 Tcap.L_m(k) Tcap.W_m(k)],'FaceColor',0.7*[1 1 1],'EdgeColor','b');
    text(0, -0.5*metal_overhead, sprintf('%s: %.1f pF', name, Tcap.C_F(k)*1e12),'FontSize',10);
    svgpath = fullfile(outfolder, sprintf('%s.svg', name));
    print(f, svgpath, '-dsvg');
    close(f);
end

% mostra resultados
disp('=== Resistores calculados ===');
disp(Tres);
disp('=== Capacitores calculados ===');
disp(Tcap);

fprintf('\nArquivos gerados em: %s\n', fullfile(pwd,outfolder));
fprintf(' - resistors_dimensions.csv\n - capacitors_dimensions.csv\n - layout_snapshot.png\n - svg individuais por elemento\n\n');

