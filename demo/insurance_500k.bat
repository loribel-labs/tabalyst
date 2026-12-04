@echo off
setlocal
set "DEMO_DIR=D:\WORKSPACES-DEMO\tabalyst.demo\DEMO"
for %%I in ("%~dp0..") do set "REPO=%%~fI"
set "PY=%REPO%\.venv\Scripts\python.exe"
set "PYTHONPATH=%REPO%\src"
set "PYTHONUTF8=1"
set "TABALYST_HOME=%DEMO_DIR%\.tabalyst"

echo === Insurance 500k ===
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
  "%PY%" -m tabalyst generate --example insurance --rows 500000 --seed 42 --locales en -d "%DEMO_DIR%\insurance-500k.en" --force
  "%PY%" -m tabalyst generate --example insurance --rows 500000 --seed 42 --locales en --anomaly-profile dirty_realistic -d "%DEMO_DIR%\insurance-500k.en.dr" --force
  for %%F in ("%DEMO_DIR%\insurance-500k.en.dr\insurance-*.csv") do echo %%~nxF | findstr /c:"dirty_realistic" >nul || del "%%F"

  "%PY%" -m tabalyst generate --example insurance --rows 500000 --seed 42 --locales fr -d "%DEMO_DIR%\insurance-500k.fr" --force
  "%PY%" -m tabalyst generate --example insurance --rows 500000 --seed 42 --locales fr --anomaly-profile dirty_realistic -d "%DEMO_DIR%\insurance-500k.fr.dr" --force
  for %%F in ("%DEMO_DIR%\insurance-500k.fr.dr\insurance-*.csv") do echo %%~nxF | findstr /c:"dirty_realistic" >nul || del "%%F"

  "%PY%" -m tabalyst generate --example insurance --rows 500000 --seed 42 --locales en,fr -d "%DEMO_DIR%\insurance-500k.en-fr" --force
  "%PY%" -m tabalyst generate --example insurance --rows 500000 --seed 42 --locales en,fr --anomaly-profile dirty_realistic -d "%DEMO_DIR%\insurance-500k.en-fr.dr" --force
  for %%F in ("%DEMO_DIR%\insurance-500k.en-fr.dr\insurance-*.csv") do echo %%~nxF | findstr /c:"dirty_realistic" >nul || del "%%F"

  "%PY%" -m tabalyst generate --example insurance --rows 500000 --seed 42 --locales en --output-profile extended -d "%DEMO_DIR%\insurance-500k.extended.en" --force
  "%PY%" -m tabalyst generate --example insurance --rows 500000 --seed 42 --locales en --output-profile extended --anomaly-profile dirty_realistic -d "%DEMO_DIR%\insurance-500k.extended.en.dr" --force
  for %%F in ("%DEMO_DIR%\insurance-500k.extended.en.dr\insurance-*.csv") do echo %%~nxF | findstr /c:"dirty_realistic" >nul || del "%%F"

  "%PY%" -m tabalyst generate --example insurance --rows 500000 --seed 42 --locales fr --output-profile extended -d "%DEMO_DIR%\insurance-500k.extended.fr" --force
  "%PY%" -m tabalyst generate --example insurance --rows 500000 --seed 42 --locales fr --output-profile extended --anomaly-profile dirty_realistic -d "%DEMO_DIR%\insurance-500k.extended.fr.dr" --force
  for %%F in ("%DEMO_DIR%\insurance-500k.extended.fr.dr\insurance-*.csv") do echo %%~nxF | findstr /c:"dirty_realistic" >nul || del "%%F"

  "%PY%" -m tabalyst generate --example insurance --rows 500000 --seed 42 --locales en,fr --output-profile extended -d "%DEMO_DIR%\insurance-500k.extended.en-fr" --force
  "%PY%" -m tabalyst generate --example insurance --rows 500000 --seed 42 --locales en,fr --output-profile extended --anomaly-profile dirty_realistic -d "%DEMO_DIR%\insurance-500k.extended.en-fr.dr" --force
  for %%F in ("%DEMO_DIR%\insurance-500k.extended.en-fr.dr\insurance-*.csv") do echo %%~nxF | findstr /c:"dirty_realistic" >nul || del "%%F"
)

if defined DO_REP (
  echo.
  echo == report
  "%PY%" -m tabalyst report "%DEMO_DIR%\insurance-500k.en\insurance-combined.csv" -d "%DEMO_DIR%\insurance-500k.en\report" --force --no-progress
  "%PY%" -m tabalyst report "%DEMO_DIR%\insurance-500k.en\insurance-combined.csv" -d "%DEMO_DIR%\insurance-500k.en\report-details" --details --yes --force --no-progress
  "%PY%" -m tabalyst report "%DEMO_DIR%\insurance-500k.en.dr\insurance-combined.dirty_realistic.csv" -d "%DEMO_DIR%\insurance-500k.en.dr\report" --force --no-progress
  "%PY%" -m tabalyst report "%DEMO_DIR%\insurance-500k.en.dr\insurance-combined.dirty_realistic.csv" -d "%DEMO_DIR%\insurance-500k.en.dr\report-details" --details --yes --force --no-progress

  "%PY%" -m tabalyst report "%DEMO_DIR%\insurance-500k.fr\insurance-combined.csv" -d "%DEMO_DIR%\insurance-500k.fr\report" --force --no-progress
  "%PY%" -m tabalyst report "%DEMO_DIR%\insurance-500k.fr\insurance-combined.csv" -d "%DEMO_DIR%\insurance-500k.fr\report-details" --details --yes --force --no-progress
  "%PY%" -m tabalyst report "%DEMO_DIR%\insurance-500k.fr.dr\insurance-combined.dirty_realistic.csv" -d "%DEMO_DIR%\insurance-500k.fr.dr\report" --force --no-progress
  "%PY%" -m tabalyst report "%DEMO_DIR%\insurance-500k.fr.dr\insurance-combined.dirty_realistic.csv" -d "%DEMO_DIR%\insurance-500k.fr.dr\report-details" --details --yes --force --no-progress

  "%PY%" -m tabalyst report "%DEMO_DIR%\insurance-500k.en-fr\insurance-combined-en.csv" "%DEMO_DIR%\insurance-500k.en-fr\insurance-combined-fr.csv" -d "%DEMO_DIR%\insurance-500k.en-fr\report" --force --no-progress
  "%PY%" -m tabalyst report "%DEMO_DIR%\insurance-500k.en-fr\insurance-combined-en.csv" "%DEMO_DIR%\insurance-500k.en-fr\insurance-combined-fr.csv" -d "%DEMO_DIR%\insurance-500k.en-fr\report-details" --details --yes --force --no-progress
  "%PY%" -m tabalyst report "%DEMO_DIR%\insurance-500k.en-fr.dr\insurance-combined-en.dirty_realistic.csv" "%DEMO_DIR%\insurance-500k.en-fr.dr\insurance-combined-fr.dirty_realistic.csv" -d "%DEMO_DIR%\insurance-500k.en-fr.dr\report" --force --no-progress
  "%PY%" -m tabalyst report "%DEMO_DIR%\insurance-500k.en-fr.dr\insurance-combined-en.dirty_realistic.csv" "%DEMO_DIR%\insurance-500k.en-fr.dr\insurance-combined-fr.dirty_realistic.csv" -d "%DEMO_DIR%\insurance-500k.en-fr.dr\report-details" --details --yes --force --no-progress

  "%PY%" -m tabalyst report "%DEMO_DIR%\insurance-500k.extended.en\insurance-combined.csv" -d "%DEMO_DIR%\insurance-500k.extended.en\report" --force --no-progress
  "%PY%" -m tabalyst report "%DEMO_DIR%\insurance-500k.extended.en\insurance-combined.csv" -d "%DEMO_DIR%\insurance-500k.extended.en\report-details" --details --yes --force --no-progress
  "%PY%" -m tabalyst report "%DEMO_DIR%\insurance-500k.extended.en.dr\insurance-combined.dirty_realistic.csv" -d "%DEMO_DIR%\insurance-500k.extended.en.dr\report" --force --no-progress
  "%PY%" -m tabalyst report "%DEMO_DIR%\insurance-500k.extended.en.dr\insurance-combined.dirty_realistic.csv" -d "%DEMO_DIR%\insurance-500k.extended.en.dr\report-details" --details --yes --force --no-progress

  "%PY%" -m tabalyst report "%DEMO_DIR%\insurance-500k.extended.fr\insurance-combined.csv" -d "%DEMO_DIR%\insurance-500k.extended.fr\report" --force --no-progress
  "%PY%" -m tabalyst report "%DEMO_DIR%\insurance-500k.extended.fr\insurance-combined.csv" -d "%DEMO_DIR%\insurance-500k.extended.fr\report-details" --details --yes --force --no-progress
  "%PY%" -m tabalyst report "%DEMO_DIR%\insurance-500k.extended.fr.dr\insurance-combined.dirty_realistic.csv" -d "%DEMO_DIR%\insurance-500k.extended.fr.dr\report" --force --no-progress
  "%PY%" -m tabalyst report "%DEMO_DIR%\insurance-500k.extended.fr.dr\insurance-combined.dirty_realistic.csv" -d "%DEMO_DIR%\insurance-500k.extended.fr.dr\report-details" --details --yes --force --no-progress

  "%PY%" -m tabalyst report "%DEMO_DIR%\insurance-500k.extended.en-fr\insurance-combined-en.csv" "%DEMO_DIR%\insurance-500k.extended.en-fr\insurance-combined-fr.csv" -d "%DEMO_DIR%\insurance-500k.extended.en-fr\report" --force --no-progress
  "%PY%" -m tabalyst report "%DEMO_DIR%\insurance-500k.extended.en-fr\insurance-combined-en.csv" "%DEMO_DIR%\insurance-500k.extended.en-fr\insurance-combined-fr.csv" -d "%DEMO_DIR%\insurance-500k.extended.en-fr\report-details" --details --yes --force --no-progress
  "%PY%" -m tabalyst report "%DEMO_DIR%\insurance-500k.extended.en-fr.dr\insurance-combined-en.dirty_realistic.csv" "%DEMO_DIR%\insurance-500k.extended.en-fr.dr\insurance-combined-fr.dirty_realistic.csv" -d "%DEMO_DIR%\insurance-500k.extended.en-fr.dr\report" --force --no-progress
  "%PY%" -m tabalyst report "%DEMO_DIR%\insurance-500k.extended.en-fr.dr\insurance-combined-en.dirty_realistic.csv" "%DEMO_DIR%\insurance-500k.extended.en-fr.dr\insurance-combined-fr.dirty_realistic.csv" -d "%DEMO_DIR%\insurance-500k.extended.en-fr.dr\report-details" --details --yes --force --no-progress
)

if defined DO_INS (
  echo.
  echo == insights
  "%PY%" -m tabalyst insights "%DEMO_DIR%\insurance-500k.en\insurance-combined.csv" -d "%DEMO_DIR%\insurance-500k.en\insights" --yes --force --no-progress
  "%PY%" -m tabalyst insights "%DEMO_DIR%\insurance-500k.en.dr\insurance-combined.dirty_realistic.csv" -d "%DEMO_DIR%\insurance-500k.en.dr\insights" --yes --force --no-progress

  "%PY%" -m tabalyst insights "%DEMO_DIR%\insurance-500k.fr\insurance-combined.csv" -d "%DEMO_DIR%\insurance-500k.fr\insights" --yes --force --no-progress
  "%PY%" -m tabalyst insights "%DEMO_DIR%\insurance-500k.fr.dr\insurance-combined.dirty_realistic.csv" -d "%DEMO_DIR%\insurance-500k.fr.dr\insights" --yes --force --no-progress

  "%PY%" -m tabalyst insights "%DEMO_DIR%\insurance-500k.en-fr\insurance-combined-en.csv" "%DEMO_DIR%\insurance-500k.en-fr\insurance-combined-fr.csv" -d "%DEMO_DIR%\insurance-500k.en-fr\insights" --yes --force --no-progress
  "%PY%" -m tabalyst insights "%DEMO_DIR%\insurance-500k.en-fr.dr\insurance-combined-en.dirty_realistic.csv" "%DEMO_DIR%\insurance-500k.en-fr.dr\insurance-combined-fr.dirty_realistic.csv" -d "%DEMO_DIR%\insurance-500k.en-fr.dr\insights" --yes --force --no-progress

  "%PY%" -m tabalyst insights "%DEMO_DIR%\insurance-500k.extended.en\insurance-combined.csv" -d "%DEMO_DIR%\insurance-500k.extended.en\insights" --yes --force --no-progress
  "%PY%" -m tabalyst insights "%DEMO_DIR%\insurance-500k.extended.en.dr\insurance-combined.dirty_realistic.csv" -d "%DEMO_DIR%\insurance-500k.extended.en.dr\insights" --yes --force --no-progress

  "%PY%" -m tabalyst insights "%DEMO_DIR%\insurance-500k.extended.fr\insurance-combined.csv" -d "%DEMO_DIR%\insurance-500k.extended.fr\insights" --yes --force --no-progress
  "%PY%" -m tabalyst insights "%DEMO_DIR%\insurance-500k.extended.fr.dr\insurance-combined.dirty_realistic.csv" -d "%DEMO_DIR%\insurance-500k.extended.fr.dr\insights" --yes --force --no-progress

  "%PY%" -m tabalyst insights "%DEMO_DIR%\insurance-500k.extended.en-fr\insurance-combined-en.csv" "%DEMO_DIR%\insurance-500k.extended.en-fr\insurance-combined-fr.csv" -d "%DEMO_DIR%\insurance-500k.extended.en-fr\insights" --yes --force --no-progress
  "%PY%" -m tabalyst insights "%DEMO_DIR%\insurance-500k.extended.en-fr.dr\insurance-combined-en.dirty_realistic.csv" "%DEMO_DIR%\insurance-500k.extended.en-fr.dr\insurance-combined-fr.dirty_realistic.csv" -d "%DEMO_DIR%\insurance-500k.extended.en-fr.dr\insights" --yes --force --no-progress
)

pause
