@echo off
setlocal

REM Relanca em nova janela para nao prender o terminal atual.
if /i not "%~1"=="--inner" (
  start "ECGsim Pipeline" cmd /k ""%~f0" --inner"
  exit /b 0
)

REM Garante execução na pasta deste .bat (raiz do projeto)
cd /d "%~dp0"

echo =============================================================
echo  ECGsim pipeline launcher
echo  Projeto: %CD%
echo =============================================================
echo.

where python >nul 2>nul
if errorlevel 1 (
  echo [ERRO] Python nao encontrado no PATH.
  echo        Instale Python e tente novamente.
  pause
  exit /b 1
)

REM Mantem possibilidade de configurar variaveis antes de chamar o .bat:
REM   set ECGSIM_CASE_DIR=pasta_do_caso\normal_male
REM   set ECGSIM_SKIP_DASHBOARD_SETUP=1
REM   set ECGSIM_NO_PAUSE=1
REM
REM O pipeline (run.py full / main.py) garante ecgsim_aligned.mat para o caso atual
REM (MATLAB no PATH, batch_export.m) e limpa data_raw/data_processed para CSVs do caso
REM (ecgsim_aligned_lead_*.csv e refecg_*.csv).

python run.py full
set "RC=%ERRORLEVEL%"

if not "%RC%"=="0" (
  echo.
  echo [ERRO] Pipeline terminou com codigo %RC%.
  pause
  exit /b %RC%
)

echo.
echo [OK] Pipeline concluido com sucesso.
pause
exit /b 0
