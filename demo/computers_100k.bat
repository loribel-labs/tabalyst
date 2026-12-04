@echo off
setlocal
set "DEMO_DIR=D:\WORKSPACES-DEMO\tabalyst.demo\DEMO"
for %%I in ("%~dp0..") do set "REPO=%%~fI"
set "PY=%REPO%\.venv\Scripts\python.exe"
set "PYTHONPATH=%REPO%\src"
set "PYTHONUTF8=1"
set "TABALYST_HOME=%DEMO_DIR%\.tabalyst"

echo === Computers 100k ===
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
  echo == generate en
  "%PY%" -m tabalyst generate --example computer --rows 100000 --seed 42 --locales en -d "%DEMO_DIR%\computers-100k.en" --force
  "%PY%" -m tabalyst generate --example computer --rows 100000 --seed 42 --locales en --anomaly-profile dirty_realistic -d "%DEMO_DIR%\computers-100k.en.dr" --force
  del "%DEMO_DIR%\computers-100k.en.dr\computers-en.csv"

  echo.
  echo == generate fr
  "%PY%" -m tabalyst generate --example computer --rows 100000 --seed 42 --locales fr -d "%DEMO_DIR%\computers-100k.fr" --force
  "%PY%" -m tabalyst generate --example computer --rows 100000 --seed 42 --locales fr --anomaly-profile dirty_realistic -d "%DEMO_DIR%\computers-100k.fr.dr" --force
  del "%DEMO_DIR%\computers-100k.fr.dr\computers-fr.csv"
)

if defined DO_REP (
  echo.
  echo == report en
  "%PY%" -m tabalyst report "%DEMO_DIR%\computers-100k.en\computers-en.csv" -d "%DEMO_DIR%\computers-100k.en\report" --force --no-progress
  "%PY%" -m tabalyst report "%DEMO_DIR%\computers-100k.en\computers-en.csv" -d "%DEMO_DIR%\computers-100k.en\report-details" --details --yes --force --no-progress
  "%PY%" -m tabalyst report "%DEMO_DIR%\computers-100k.en.dr\computers-en.dirty_realistic.csv" -d "%DEMO_DIR%\computers-100k.en.dr\report" --force --no-progress
  "%PY%" -m tabalyst report "%DEMO_DIR%\computers-100k.en.dr\computers-en.dirty_realistic.csv" -d "%DEMO_DIR%\computers-100k.en.dr\report-details" --details --yes --force --no-progress

  echo.
  echo == report fr
  "%PY%" -m tabalyst report "%DEMO_DIR%\computers-100k.fr\computers-fr.csv" -d "%DEMO_DIR%\computers-100k.fr\report" --force --no-progress
  "%PY%" -m tabalyst report "%DEMO_DIR%\computers-100k.fr\computers-fr.csv" -d "%DEMO_DIR%\computers-100k.fr\report-details" --details --yes --force --no-progress
  "%PY%" -m tabalyst report "%DEMO_DIR%\computers-100k.fr.dr\computers-fr.dirty_realistic.csv" -d "%DEMO_DIR%\computers-100k.fr.dr\report" --force --no-progress
  "%PY%" -m tabalyst report "%DEMO_DIR%\computers-100k.fr.dr\computers-fr.dirty_realistic.csv" -d "%DEMO_DIR%\computers-100k.fr.dr\report-details" --details --yes --force --no-progress
)

if defined DO_INS (
  echo.
  echo == insights en
  "%PY%" -m tabalyst insights "%DEMO_DIR%\computers-100k.en\computers-en.csv" -d "%DEMO_DIR%\computers-100k.en\insights" --yes --force --no-progress
  "%PY%" -m tabalyst insights "%DEMO_DIR%\computers-100k.en.dr\computers-en.dirty_realistic.csv" -d "%DEMO_DIR%\computers-100k.en.dr\insights" --yes --force --no-progress

  echo.
  echo == insights fr
  "%PY%" -m tabalyst insights "%DEMO_DIR%\computers-100k.fr\computers-fr.csv" -d "%DEMO_DIR%\computers-100k.fr\insights" --yes --force --no-progress
  "%PY%" -m tabalyst insights "%DEMO_DIR%\computers-100k.fr.dr\computers-fr.dirty_realistic.csv" -d "%DEMO_DIR%\computers-100k.fr.dr\insights" --yes --force --no-progress
)

pause
