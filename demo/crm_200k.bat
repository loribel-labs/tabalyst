@echo off
setlocal
set "DEMO_DIR=D:\WORKSPACES-DEMO\tabalyst.demo\DEMO"
for %%I in ("%~dp0..") do set "REPO=%%~fI"
set "PY=%REPO%\.venv\Scripts\python.exe"
set "PYTHONPATH=%REPO%\src"
set "PYTHONUTF8=1"
set "TABALYST_HOME=%DEMO_DIR%\.tabalyst"

echo === CRM 200k ===
echo 1. generate
echo 2. report
echo 3. insights
echo 4. all (generate + report + insights)
choice /c 1234 /n /m "Action [1-4] : "
if "%ERRORLEVEL%"=="1" set "DO_GEN=1"
if "%ERRORLEVEL%"=="2" set "DO_REP=1"
if "%ERRORLEVEL%"=="3" set "DO_INS=1"
if "%ERRORLEVEL%"=="4" (set "DO_GEN=1" & set "DO_REP=1" & set "DO_INS=1")

if defined DO_GEN (
  echo.
  echo == generate
  "%PY%" -m tabalyst generate --example crm --rows 200000 --seed 42 -d "%DEMO_DIR%\crm-200k" --force
  "%PY%" -m tabalyst generate --example crm --rows 200000 --seed 42 --anomaly-profile dirty_realistic -d "%DEMO_DIR%\crm-200k.dr" --force
  del "%DEMO_DIR%\crm-200k.dr\crm-contacts.csv"
)

if defined DO_REP (
  echo.
  echo == report
  "%PY%" -m tabalyst report "%DEMO_DIR%\crm-200k\crm-contacts.csv" -d "%DEMO_DIR%\crm-200k\report" --force --no-progress
  "%PY%" -m tabalyst report "%DEMO_DIR%\crm-200k\crm-contacts.csv" -d "%DEMO_DIR%\crm-200k\report-details" --details --yes --force --no-progress
  "%PY%" -m tabalyst report "%DEMO_DIR%\crm-200k.dr\crm-contacts.dirty_realistic.csv" -d "%DEMO_DIR%\crm-200k.dr\report" --force --no-progress
  "%PY%" -m tabalyst report "%DEMO_DIR%\crm-200k.dr\crm-contacts.dirty_realistic.csv" -d "%DEMO_DIR%\crm-200k.dr\report-details" --details --yes --force --no-progress
)

if defined DO_INS (
  echo.
  echo == insights
  "%PY%" -m tabalyst insights "%DEMO_DIR%\crm-200k\crm-contacts.csv" -d "%DEMO_DIR%\crm-200k\insights" --yes --force --no-progress
  "%PY%" -m tabalyst insights "%DEMO_DIR%\crm-200k.dr\crm-contacts.dirty_realistic.csv" -d "%DEMO_DIR%\crm-200k.dr\insights" --yes --force --no-progress
)

pause
