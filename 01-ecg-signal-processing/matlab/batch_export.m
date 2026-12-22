%% BATCH_EXPORT Driver para run.py / pipeline: exporta ecgsim_aligned.mat a partir do export do ECGsim.
%
% Variaveis de ambiente (definidas no .bat antes de chamar o MATLAB):
%   ECGSIM_PROJECT_ROOT - pasta raiz deste repositorio (sem barra final)
%   ECGSIM_CASE_DIR    - pasta raiz do caso exportado pelo ECGsim (contem model\, ecgs\, ...)
%
% Em modo -batch o processo deve falhar explicitamente (exit != 0) se o export
% nao for concluido ou se o .mat gerado for invalido.

% Evita janelas de figuras e reduz pedidos interativos em ambiente batch.
set(0, 'DefaultFigureVisible', 'off');

proj = getenv('ECGSIM_PROJECT_ROOT');
if isempty(strtrim(proj))
    error('ECGSIM_PROJECT_ROOT nao definido. O run.py (ou ambiente) deve definir esta variavel.');
end
proj = strtrim(proj);
sep = filesep;
while numel(proj) > 1 && (proj(end) == sep || proj(end) == '/')
    proj = proj(1:end-1);
end
if ~isfolder(proj)
    error('ECGSIM_PROJECT_ROOT nao e uma pasta valida: %s', proj);
end

try
    cd(proj);
catch ME
    error('Nao foi possivel cd para ECGSIM_PROJECT_ROOT (%s): %s', proj, ME.message);
end
% Pasta matlab primeiro: readECGsim, loadmat, loadtri e export (fonte única).
addpath(fullfile(proj, 'matlab'), '-begin');
addpath(proj, '-begin');

caseDir = getenv('ECGSIM_CASE_DIR');
if isempty(strtrim(caseDir))
    error(['ECGSIM_CASE_DIR nao definido. Defina a pasta exportada pelo ECGsim, por exemplo (CMD):' char(10) ...
        '  set "ECGSIM_CASE_DIR=pasta_exportada\export_ECGsim"' char(10) ...
        'A pasta deve conter as subpastas model\\ e ecgs\\ (layout oficial do ECGsim).']);
end
caseDir = strtrim(caseDir);
if ~isfolder(caseDir)
    error('ECGSIM_CASE_DIR nao e uma pasta valida: %s', caseDir);
end
modelDir = fullfile(caseDir, 'model');
ecgDir = fullfile(caseDir, 'ecgs');
if ~isfolder(modelDir) || ~isfolder(ecgDir)
    error(['ECGSIM_CASE_DIR nao parece um export ECGsim (falta model\\ ou ecgs\\):' char(10) '  %s'], caseDir);
end

outDir = fullfile(proj, 'analysis_export');
if ~isfolder(outDir)
    mkdir(outDir);
end

export_ecgsim_aligned(caseDir, outDir);

outMat = fullfile(outDir, 'ecgsim_aligned.mat');
if ~isfile(outMat)
    error('Export concluido mas ficheiro em falta: %s', outMat);
end
info = dir(outMat);
if isempty(info) || info.bytes < 1024
    error('Ficheiro .mat invalido ou demasiado pequeno (%s).', outMat);
end

fprintf('[MATLAB] Export ECGsim concluido: %s (%d bytes)\n', outMat, info.bytes);

% Marcador para o Python (main.py) confirmar que o .mat corresponde a este export.
markerPath = fullfile(outDir, 'ecgsim_aligned_case.txt');
fid = fopen(markerPath, 'w');
if fid < 0
    error('Nao foi possivel gravar o marcador de caso: %s', markerPath);
end
fprintf(fid, '%s', caseDir);
fclose(fid);
fprintf('[MATLAB] Marcador de caso gravado: %s\n', markerPath);
