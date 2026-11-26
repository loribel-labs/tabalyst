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
  for %%K in (clean dr) do (
    if "%%K"=="clean" (
      set "D=%OUT%\computers-100k.!V!"
      set "CSV=!D!\computers-??.csv"
    ) else (
      set "D=%OUT%\computers-100k.!V!.dr"
      set "CSV=!D!\computers-??.dirty_realistic.csv"
    )
    echo.
    echo == report / report --details !V! %%K
    "%PY%" -m tabalyst report "!CSV!" -d "!D!\report" --force --no-progress
    if errorlevel 1 goto fail
    "%PY%" -m tabalyst report "!CSV!" -d "!D!\report-details" --details --yes --force --no-progress
    if errorlevel 1 goto fail
  )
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
