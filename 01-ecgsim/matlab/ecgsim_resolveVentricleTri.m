function p = ecgsim_resolveVentricleTri(modeldir)
%ECGSIM_RESOLVEVENTRICLETRI Caminho para malha ventricular .tri (ECGsim 3.x).
%   modeldir — pasta do modelo (ex.: fullfile(caseDir,'model') ou '...\model\').
%   Ordem: ventricle.tri; depois nomes em ECGSIM_VENTRICLE_TRI_FALLBACK (vírgulas;
%   omissão: heart.tri).
p = '';
if nargin < 1 || isempty(modeldir)
    return;
end
root = strtrim(char(modeldir));
while ~isempty(root) && (root(end) == filesep || root(end) == '/')
    root = root(1:end-1);
end
if isempty(root)
    return;
end
names = {'ventricle.tri'};
fb = getenv('ECGSIM_VENTRICLE_TRI_FALLBACK');
if isempty(strtrim(fb))
    fb = 'heart.tri';
end
parts = strsplit(fb, ',');
for k = 1:numel(parts)
    t = strtrim(parts{k});
    if isempty(t)
        continue;
    end
    if ~any(strcmpi(names, t))
        names{end+1} = t; %#ok<AGROW>
    end
end
for k = 1:numel(names)
    cand = fullfile(root, names{k});
    if exist(cand, 'file') == 2
        p = cand;
        return;
    end
end
end
