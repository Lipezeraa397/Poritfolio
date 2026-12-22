function export_lead_for_python(caseDir, leadIndex, varargin)
%EXPORT_LEAD_FOR_PYTHON Ponte ECGsim -> data_raw/*.csv para o pipeline Python (main.py).
%
%   export_lead_for_python('pasta_exportada\meu_caso', 12)   % ex.: coluna 12 -> data_raw\ecgsim_lead12.csv
%
% Coloca loadmat.m e export_ecg_lead_csv.m no path (pasta matlab + raiz do projeto).

root = fileparts(fileparts(mfilename('fullpath')));
ml = fileparts(mfilename('fullpath'));
addpath(ml, '-begin');
addpath(root, '-begin');

outCsv = fullfile(root, 'data_raw', sprintf('ecgsim_lead%d.csv', leadIndex));
export_ecg_lead_csv(caseDir, outCsv, leadIndex, varargin{:});
fprintf('Pode executar: python run.py main (ficheiro em data_raw)\n');
end
