function export_ecg_lead_csv(caseDir, outCsv, leadIndex, varargin)
%EXPORT_ECG_LEAD_CSV Exporta um lead do ECGsim para CSV tempo,sinal (pipeline Python / data_raw).
%
%   export_ecg_lead_csv(caseDir, 'data_raw\V6_from_case.csv', 12)
%
% caseDir    - raiz do export ECGsim
% outCsv     - caminho do ficheiro CSV (cabeçalho: tempo,sinal)
% leadIndex  - índice da coluna no ficheiro .refECG (1-based), ex. 12 para V6 se 12 colunas
%
% Opcional: 'dt_s', 1e-3 — passo temporal em segundos (default 1 ms)

p = inputParser;
addParameter(p, 'dt_s', 1e-3, @isnumeric);
parse(p, varargin{:});
dt = p.Results.dt_s;

ecgdir = fullfile(caseDir, 'ecgs');
d = dir(fullfile(ecgdir, '*.refECG'));
if isempty(d)
    error('Nenhum .refECG em %s', ecgdir);
end
M = loadmat(fullfile(ecgdir, d(1).name));
if isempty(M)
    error('loadmat falhou em %s', d(1).name);
end
M = double(M);
if leadIndex < 1 || (leadIndex > size(M, 2) && leadIndex > size(M, 1))
    error('leadIndex fora do intervalo para matriz %dx%d', size(M,1), size(M,2));
end
% coluna = lead comum
if size(M, 2) >= leadIndex
    s = M(:, leadIndex);
    Nt = size(M, 1);
else
    s = M(leadIndex, :).';
    Nt = numel(s);
end
t = (0:Nt-1).' * dt;

fid = fopen(outCsv, 'w');
if fid < 0
    error('Não foi possível abrir %s para escrita', outCsv);
end
fprintf(fid, 'tempo,sinal\n');
for i = 1:Nt
    fprintf(fid, '%.17g,%.17g\n', t(i), s(i));
end
fclose(fid);
fprintf('CSV escrito: %s (%d amostras)\n', outCsv, Nt);
end
