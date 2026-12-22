% compare_current_mirrors.m
% Calcula especificações aproximadas para espelhos de corrente:
% - simple mirror (NPN)
% - Wilson mirror
% - Cascode mirror
%
% Usa aproximações analíticas (úteis para projeto inicial e comparação).
% Não substitui simulação SPICE/medição prática.
%
% Usage examples at the bottom.

function results = compare_current_mirrors(params)
% params: struct with fields (defaults provided below if missing)
%   Iref      - desired reference current [A]
%   Vcc       - supply voltage [V]
%   beta      - transistor beta (can be scalar or struct with fields simple,wilson,cascode)
%   ro        - transistor output resistance r_o [Ohm] (approx) (scalar or struct)
%   Vbe       - approx Vbe [V] (default 0.7)
%   Vcesat    - approx VCE(sat) [V] (default 0.1)
%   objective - string: 'accuracy','compliance','ro','balanced'
%   weights   - struct with fields w_accuracy, w_compliance, w_ro (used if objective=='balanced')
%
% Returns struct results containing per-topology metrics and recommendation.

%% Defaults
if nargin < 1, params = struct(); end
if ~isfield(params,'Iref'), params.Iref = 1e-3; end       % 1 mA
if ~isfield(params,'Vcc'), params.Vcc = 12; end          % +12 V
if ~isfield(params,'beta'), params.beta = 100; end       % default beta
if ~isfield(params,'ro'), params.ro = 100e3; end         % transistor r_o ~100k Ohm (example)
if ~isfield(params,'Vbe'), params.Vbe = 0.7; end
if ~isfield(params,'Vcesat'), params.Vcesat = 0.1; end
if ~isfield(params,'objective'), params.objective = 'balanced'; end
if ~isfield(params,'weights')
    params.weights = struct('w_accuracy',0.5,'w_compliance',0.25,'w_ro',0.25);
end

% Allow beta/ro per topology
if isstruct(params.beta)
    beta_simple  = params.beta.simple;
    beta_wilson  = params.beta.wilson;
    beta_cascode = params.beta.cascode;
else
    beta_simple  = params.beta;
    beta_wilson  = params.beta;
    beta_cascode = params.beta;
end
if isstruct(params.ro)
    ro_simple  = params.ro.simple;
    ro_wilson  = params.ro.wilson;
    ro_cascode = params.ro.cascode;
else
    ro_simple  = params.ro;
    ro_wilson  = params.ro;
    ro_cascode = params.ro;
end

Iref = params.Iref;
Vcc  = params.Vcc;
Vbe  = params.Vbe;
Vcesat = params.Vcesat;

%% Approximations used (documented)
% 1) simple mirror: Iout ≈ Iref * beta/(beta+1)  (accounts for base current loading);
%    Vmin_simple ≈ Vcesat or ~0.1..0.5 V depending whether saturation allowed; we use conservative 0.5V for good region
%    Rout_simple ≈ beta * ro  (approx; ro is transistor small-signal output resistance)
%
% 2) Wilson mirror: much reduced base-current error; approximate factor ~ beta/(beta+2) (empirical/approx).
%    Rout_wilson ≈ beta^2 * ro (approx, much larger than simple).
%    Vmin_wilson ≈ somewhat larger than simple due to extra device headroom; use ~0.5..0.7V.
%
% 3) Cascode mirror: very high output resistance (approx beta * ro * (gm * ro) ) but requires larger compliance.
%    Rout_cascode approx = (beta * ro) * (gm * ro) ~ beta * (ro^2) * gm
%    For simplicity, assume Rout_cascode ≈ beta * ro * (beta) = beta^2 * ro (conservative).
%    Vmin_cascode ≈ Vce_cascode_headroom (approx 1.5 V or more) - use 1.5V as baseline.

%% Compute per-topology specs
% SIMPLE MIRROR
Iout_simple = Iref * (beta_simple / (beta_simple + 1));
err_simple = (Iout_simple - Iref) / Iref;   % relative error (negative if undershoots)
Vmin_simple = max(0.5, Vcesat);             % conservative estimate [V]
Rout_simple = beta_simple * ro_simple;      % approximate output resistance

% WILSON MIRROR (approx)
% Use approximation that Wilson reduces base-current error strongly. Approx Iout ≈ Iref * (beta/(beta+2))
Iout_wilson = Iref * (beta_wilson / (beta_wilson + 2));
err_wilson = (Iout_wilson - Iref) / Iref;
Vmin_wilson = 0.6;                          % conservative estimate, needs slight extra headroom
Rout_wilson = beta_wilson^2 * ro_wilson;    % rough approximation (much larger than simple)

% CASCODE MIRROR (approx)
% Iout ~ Iref * (beta/(beta+1)) approximately (base currents still exist),
% but main benefit is very large output resistance at cost of headroom.
Iout_cascode = Iref * (beta_cascode / (beta_cascode + 1));
err_cascode = (Iout_cascode - Iref) / Iref;
Vmin_cascode = 1.5;                         % typical cascode headroom (conservative)
Rout_cascode = beta_cascode^2 * ro_cascode; % conservative approx for high Rout

%% Pack results
topologies = {'simple', 'wilson', 'cascode'};
metrics = struct();

metrics.simple.Iout = Iout_simple;
metrics.simple.err = err_simple;
metrics.simple.Vmin = Vmin_simple;
metrics.simple.Rout = Rout_simple;

metrics.wilson.Iout = Iout_wilson;
metrics.wilson.err = err_wilson;
metrics.wilson.Vmin = Vmin_wilson;
metrics.wilson.Rout = Rout_wilson;

metrics.cascode.Iout = Iout_cascode;
metrics.cascode.err = err_cascode;
metrics.cascode.Vmin = Vmin_cascode;
metrics.cascode.Rout = Rout_cascode;

results.params = params;
results.metrics = metrics;

%% Scoring / selection based on objective
% Lower error is better, lower Vmin is better, higher Rout is better.
% For scoring, normalize each metric across topologies and compute composite score.

% Prepare arrays
errs = [abs(metrics.simple.err), abs(metrics.wilson.err), abs(metrics.cascode.err)]; % lower better
Vmins = [metrics.simple.Vmin, metrics.wilson.Vmin, metrics.cascode.Vmin]; % lower better
Routs = [metrics.simple.Rout, metrics.wilson.Rout, metrics.cascode.Rout]; % higher better

% Normalize: convert to 0..1 where higher is better for all:
% For error and Vmin invert so smaller -> larger score.
eps_small = 1e-12;
score_err = 1 - (errs - min(errs)) ./ (max(errs)-min(errs) + eps_small); % higher better
score_vmin = 1 - (Vmins - min(Vmins)) ./ (max(Vmins)-min(Vmins) + eps_small);
score_rout = (Routs - min(Routs)) ./ (max(Routs)-min(Routs) + eps_small); % higher is better

% If objective specified, choose weights
switch lower(params.objective)
    case 'accuracy'
        w_acc = 0.8; w_vmin=0.1; w_ro=0.1;
    case 'compliance'
        w_acc = 0.1; w_vmin=0.8; w_ro=0.1;
    case 'ro'
        w_acc = 0.1; w_vmin=0.1; w_ro=0.8;
    otherwise % 'balanced' or custom
        w_acc = params.weights.w_accuracy;
        w_vmin = params.weights.w_compliance;
        w_ro = params.weights.w_ro;
end

composite_score = w_acc*score_err + w_vmin*score_vmin + w_ro*score_rout;

% Attach scores
results.score = struct('simple',composite_score(1), 'wilson',composite_score(2), 'cascode',composite_score(3));
results.ranking = sortrows([ (1:3)' composite_score' ], -2); % sort descending by score

% best index
best_idx = results.ranking(1,1);
results.best = topologies{best_idx};

%% Display summary
fprintf('\n--- Current mirror comparison summary ---\n');
fprintf('Parameters: Iref = %.6g A, Vcc = %.2f V, betas ~ [simple %.1f, wilson %.1f, cascode %.1f], ro ~ [%.0f, %.0f, %.0f] Ohm\n',...
    Iref, Vcc, beta_simple, beta_wilson, beta_cascode, ro_simple, ro_wilson, ro_cascode);

fprintf('\nTopology      Iout(A)        err(%%)       Vmin(V)     Rout(Ohm)      score\n');
fprintf('simple    :  %10.6g    %8.3f    %8.3f   %12.3g   %6.3f\n', metrics.simple.Iout, metrics.simple.err*100, metrics.simple.Vmin, metrics.simple.Rout, results.score.simple);
fprintf('wilson    :  %10.6g    %8.3f    %8.3f   %12.3g   %6.3f\n', metrics.wilson.Iout, metrics.wilson.err*100, metrics.wilson.Vmin, metrics.wilson.Rout, results.score.wilson);
fprintf('cascode   :  %10.6g    %8.3f    %8.3f   %12.3g   %6.3f\n', metrics.cascode.Iout, metrics.cascode.err*100, metrics.cascode.Vmin, metrics.cascode.Rout, results.score.cascode);

fprintf('\nRecommended topology (objective = %s): %s\n', params.objective, results.best);
fprintf('Ranking (best->worst): %s, %s, %s\n', topologies{results.ranking(1,1)}, topologies{results.ranking(2,1)}, topologies{results.ranking(3,1)});
fprintf('Note: results are approximate. Run SPICE for accurate behavior (error vs beta, temp, compliance, output impedance).\n\n');

end

%% --------------------
%% Example usage (uncomment to run directly)
%{
% Example 1: default 1 mA, beta=100, ro=100k
params = struct();
params.Iref = 1e-3;
params.Vcc = 12;
params.beta = 100;
params.ro = 100e3;
params.objective = 'accuracy'; % try 'accuracy','compliance','ro' or 'balanced'
results = compare_current_mirrors(params);

% Example 2: different betas and ro per topology, balanced weighting
params2 = struct();
params2.Iref = 1e-3;
params2.Vcc = 12;
params2.beta = struct('simple',80,'wilson',80,'cascode',100);
params2.ro   = struct('simple',80e3,'wilson',80e3,'cascode',200e3);
params2.objective = 'balanced';
params2.weights = struct('w_accuracy',0.5,'w_compliance',0.2,'w_ro',0.3);
results2 = compare_current_mirrors(params2);
%}
