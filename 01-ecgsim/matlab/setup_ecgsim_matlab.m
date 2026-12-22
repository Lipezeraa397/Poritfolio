function setup_ecgsim_matlab
%SETUP_ECGSIM_MATLAB Adiciona esta pasta (matlab/) ao path MATLAB.
%   Execute na pasta matlab ou: addpath(genpath('matlab'))
p = fileparts(mfilename('fullpath'));
addpath(p, '-begin');
end
