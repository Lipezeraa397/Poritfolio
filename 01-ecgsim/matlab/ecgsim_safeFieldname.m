function s = ecgsim_safeFieldname(raw)
%ECGSIM_SAFEFIELDNAME Identificador MATLAB válido a partir do nome de ficheiro ECGsim.
if nargin < 1 || isempty(raw)
    s = 'x';
    return;
end
t = strrep(strrep(strrep(char(raw), '(', ''), ')', ''), ' ', '_');
if isempty(t)
    s = 'x';
    return;
end
if isvarname(t)
    s = t;
else
    s = matlab.lang.makeValidName(t);
end
end
