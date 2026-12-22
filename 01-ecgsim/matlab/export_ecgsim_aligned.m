function export_ecgsim_aligned(caseDir, outDir, varargin)
%EXPORT_ECGSIM_ALIGNED Exporta séries alinhadas (TMP ventricular + ECG) para análise em Python.
% Sem model/ventricle.tri, readECGsim deixa GEOM.ventr vazio e endoVER no .mat fica zeros (1xNv).
%
%   export_ecgsim_aligned(caseDir, outDir)
%
% caseDir  - pasta raiz exportada pelo ECGsim (contém model\, ecgs\, ventricular_beats\)
% outDir   - pasta de saída (criada se não existir); escreve ecgsim_aligned.mat
%
% O ficheiro .mat contém:
%   time    - (Nt,1) tempo em segundos
%   TMP     - (Nt x Nv) TMP ventricular (tempo x vértice)
%   ECG     - (Nt x Nleads) eletrograma
%   dt_s    - passo temporal usado (s)
%   endoVER - (1 x Nv) máscara endocárdio (0/1/2), se disponível em DATA.GEOM.ventr
%   leadNames - cellstr com nomes dos leads (heurística para 12 derivações)
%
% Requer readECGsim.m, loadmat.m, loadtri.m no path (pasta matlab do projeto).

p = inputParser;
addParameter(p, 'dt_s', 1e-3, @isnumeric);
parse(p, varargin{:});
dt_s = p.Results.dt_s;

if nargin < 2 || isempty(outDir)
    outDir = fullfile(caseDir, 'python_export');
end

if ~exist('readECGsim', 'file')
    error('readECGsim não está no path. Adicione a pasta do projeto ao MATLAB.');
end

DATA = readECGsim(caseDir);

if ~isfield(DATA, 'VBEAT') || ~isfield(DATA.VBEAT, 'source')
    error(['TMP ventricular não encontrado (DATA.VBEAT.source). ' ...
        'Exporte o caso no ECGsim com user.source (manual: TMP waveforms).']);
end

src = double(DATA.VBEAT.source);
if isempty(src)
    error('DATA.VBEAT.source está vazio.');
end
% ECGsim: L vértices x T instantes
[L, T] = size(src);
Nv = L;
Nt = T;
TMP = src.';  % Nt x Nv

time = ((0:Nt-1).').* dt_s;

% Primeiro campo numérico grande em DATA.ECG (exclui *elec)
fn = fieldnames(DATA.ECG);
ECG = [];
for i = 1:numel(fn)
    f = fn{i};
    if contains(lower(f), 'elec')
        continue;
    end
    v = DATA.ECG.(f);
    if isnumeric(v) && ismatrix(v) && numel(v) > 10
        ECG = double(v);
        break;
    end
end
if isempty(ECG)
    error('Não foi encontrada matriz numérica de ECG em DATA.ECG.');
end

if size(ECG, 1) == Nt
    % ok
elseif size(ECG, 2) == Nt
    ECG = ECG.';
else
    error(['Dimensões ECG (%d x %d) incompatíveis com Nt=%d do TMP. ' ...
        'Ajuste dt_s ou reexporte o caso.'], size(ECG,1), size(ECG,2), Nt);
end

endoVER = zeros(1, Nv);
if isfield(DATA, 'GEOM') && isfield(DATA.GEOM, 'ventr') && isfield(DATA.GEOM.ventr, 'endoVER')
    ev = double(DATA.GEOM.ventr.endoVER(:).');
    n = min(numel(ev), Nv);
    endoVER(1:n) = ev(1:n);
end

nL = size(ECG, 2);
leadNames = cell(nL, 1);
for k = 1:nL
    leadNames{k} = sprintf('col%d', k);
end
if nL >= 12
    std12 = {'I','II','III','aVR','aVL','aVF','V1','V2','V3','V4','V5','V6'};
    for k = 1:min(12, nL)
        leadNames{k} = std12{k};
    end
end

if ~exist(outDir, 'dir')
    mkdir(outDir);
end
outMat = fullfile(outDir, 'ecgsim_aligned.mat');
save(outMat, 'time', 'TMP', 'ECG', 'dt_s', 'endoVER', 'leadNames', '-v7');

fprintf('Escrito: %s (Nt=%d, Nv=%d, Nleads=%d)\n', outMat, Nt, Nv, nL);
end
