%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%
%   GERADOR DE DIMENSÕES DE TRANSISTORES PARA LAYOUT EM SILÍCIO
%   BC547B e BC557B – Versão MOS Customizada
%   Cálculo de W/L, área e criação de diagrama de layout
%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%

clear; clc; close all;

%% ===================== PARÂMETROS DO PROCESSO ==========================
Cox = 7e-3;            % F/m^2  – Cox real aproximado de processo discreto OBS: ajuste se necessário
mu_n = 350e-4;         % mobilidade n (m^2/Vs)
mu_p = 150e-4;         % mobilidade p (m^2/Vs)
Vth_n = 0.65;          % threshold NMOS modelo para transistor discreto equivalente
Vth_p = -0.75;         % threshold PMOS equivalente

Lmin = 0.6e-6;         % comprimento mínimo (m)
Wmin = 0.8e-6;         % largura mínima (m)

MetalOver = 0.4e-6;    % sobra de metal ao redor do desenho

%% ===================== LISTA DE TRANSISTORES ============================
% Nome, Tipo, Corrente desejada (A), Vov (V)
TransList = {
    'Q1', 'p', 2e-3, 0.12;   % BC557B equivalente (PMOS)
    'Q2', 'n', 1e-3, 0.10;   % BC547B equivalente (NMOS)
    'Q3', 'n', 1e-3, 0.10;
    'Q4', 'n', 2e-3, 0.12;
    'Q5', 'n', 2e-3, 0.10;
    'Q6', 'n', 1e-3, 0.10;
    'Q7', 'n', 1e-3, 0.10;
    'Q8', 'n', 3e-3, 0.15;
    'Q9', 'n', 3e-3, 0.15;
    'Q10','p', 2e-3, 0.12;
    'Q11','p', 2e-3, 0.12;
    'Q12','n', 1e-3, 0.10;
    'Q13','n', 1e-3, 0.10;
    'Q14','p', 3e-3, 0.15
};

%% ===================== INICIALIZAÇÃO DE RESULTADOS ======================
TransResults = {};

figure; hold on; axis equal; axis off;
title('Dimensões Físicas dos Transistores');

xpos = 0; ypos = 0;

%% ===================== LOOP DE CÁLCULO =================================
for k = 1:size(TransList,1)

    name = TransList{k,1};
    type = TransList{k,2};
    Id   = TransList{k,3};
    Vov  = TransList{k,4};

    if type == 'n'
        muCox = mu_n * Cox;
        Vth = Vth_n;
    else
        muCox = mu_p * Cox;
        Vth = Vth_p;
    end

    %% Cálculo W/L
    % eq: Id = 1/2 * μ*Cox * (W/L) * Vov^2
    WL = (2*Id) / (muCox * Vov^2);

    %% Determinação de W e L usando mínimo
    L = Lmin;
    W = WL * L;

    if W < Wmin
        W = Wmin;
        L = W / WL; % recalcula para manter WL
    end

    %% Número de fingers para compactação
    FingerW = 4e-6; % largura de cada finger
    Nf = ceil(W / FingerW);
    Wfinger = W / Nf;

    Area = W * L;

    %% Caixa de layout
    wbox = W + 2*MetalOver;
    lbox = L + 2*MetalOver;

    rectangle('Position',[xpos ypos wbox lbox],...
        'FaceColor',[0.5 0.8 1],'EdgeColor','k');
    text(xpos, ypos-2*MetalOver, ...
         sprintf('%s  W=%.2fum  L=%.2fum  NF=%d',name,W*1e6,L*1e6,Nf),...
         'FontSize',9);

    %% Guarda resultado
    TransResults(end+1,:) = {name type Id Vov muCox WL W L Nf Area [xpos ypos wbox lbox]};

    xpos = xpos + wbox + 2e-6;
end

drawnow;

%% ===================== TABELA FINAL E EXPORTAÇÃO ========================
Ttrans = cell2table(TransResults, ...
    'VariableNames',{'Name','Type','Id_A','Vov_V','muCox','WoverL','W_m','L_m','NF','Area_m2','BBox'});

writetable(Ttrans,'transistors_dimensions.csv');
disp('Tabela de dimensões salva em transistors_dimensions.csv');
