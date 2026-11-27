@echo off
rem Uses the Tabalyst of this checkout (its src folder), not an installed version.
rem Output goes outside the checkout (see AGENTS.md). Edit ROWS, SEED or OUT below.
rem Variants: locales en, fr, "en,fr" (en-fr), each clean (computers-100k.V)
rem and dirty_realistic (computers-100k.V.dr).
setlocal enabledelayedexpansion
set "ROWS=100000"
set "SEED=42"
set "OUT=D:\GIT.test\tabalyst\demo"
pushd "%~dp0.."
set "REPO=%CD%"
set "PY=%REPO%\.venv\Scripts\python.exe"
set "PYTHONPATH=%REPO%\src"
set "PYTHONUTF8=1"
rem Own Tabalyst workspace: the default one has a lock shared by every Tabalyst process of the machine.
set "TABALYST_HOME=%OUT%\.tabalyst"
echo Checkout: %REPO%
"%PY%" --version || goto fail
"%PY%" -m tabalyst --version || goto fail
for %%V in (en fr en-fr) do (
  set "V=%%V"
  set "LOC=!V:-=,!"
  echo.
  echo == Generate clean !V!
  "%PY%" -m tabalyst generate --example computer --rows %ROWS% --seed %SEED% --locales "!LOC!" -d "%OUT%\computers-100k.!V!" --force
  if errorlevel 1 goto fail
  echo.
  echo == Generate dirty_realistic !V!
  "%PY%" -m tabalyst generate --example computer --rows %ROWS% --seed %SEED% --locales "!LOC!" --anomaly-profile dirty_realistic -d "%OUT%\computers-100k.!V!.dr" --force
  if errorlevel 1 goto fail
  rem The dirty run rewrites the clean CSVs too: drop them so each folder holds its own data.
  del "%OUT%\computers-100k.!V!.dr\computers-??.csv"
)

echo.
echo Done. Output: %OUT%
goto end
:fail
echo.
echo FAILED (see above).
:end
popd
pause
