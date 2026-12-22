%Prática 4
% Nome do modelo Simulink
model = 'Pratica4__Subtrator';  % troque pelo nome do seu modelo .slx

% Intervalo de valores de resistência (em ohms)
R = 900; % valor inicial do resistor
R_values = 900:1:1100;

% Estrutura para guardar resultados
results = struct();

% Loop para simular cada valor de R
for k = 1:length(R_values)
    R = R_values(k);   % atualiza valor da resistência
    
    % Roda a simulação (tempo de simulação definido no modelo)
    simOut = sim(model, ...
        'ReturnWorkspaceOutputs', 'on');  
    
    % Salva resultado em uma struct
    results(k).R = R;
    results(k).simData = simOut;
    
    fprintf("Simulação concluída para R = %d ohms\n", R);
end

% Exemplo: acessar saída de uma corrente medida
% (supondo que você tenha um bloco "To Workspace" chamado 'corrente')
for k = 1:length(results)
    plot(results(k).simData.get('corrente').time, ...
         results(k).simData.get('corrente').signals.values);
    hold on;
end
legend(string(R_values))
xlabel('Tempo (s)')
ylabel('Corrente (A)')
title('Corrente para diferentes valores de R')
