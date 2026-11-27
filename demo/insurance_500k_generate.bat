@echo off
rem Uses the Tabalyst of this checkout (its src folder), not an installed version.
rem Output goes outside the checkout (see AGENTS.md). Edit ROWS, SEED or OUT below.
rem 12 variants: output profile (normal, extended) x locales (en, fr, en-fr = "en,fr")
rem x data (clean, dirty_realistic). Folders: insurance-500k[.extended].<locales>[.dr]
setlocal enabledelayedexpansion
set "ROWS=500000"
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
for %%P in (normal extended) do (
  for %%V in (en fr en-fr) do (
    for %%K in (clean dr) do (
      set "P=%%P"
      set "V=%%V"
      set "K=%%K"
      set "LOC=!V:-=,!"
      set "NAME=insurance-500k"
      set "PROFARG="
      if "!P!"=="extended" (
        set "NAME=insurance-500k.extended"
        set "PROFARG=--output-profile extended"
      )
      set "D=%OUT%\!NAME!.!V!"
      set "S="
      if "!K!"=="dr" (
        set "D=!D!.dr"
        set "S=.dirty_realistic"
      )
      if "!V!"=="en-fr" (
        set INPUTS="!D!\insurance-combined-en!S!.csv" "!D!\insurance-combined-fr!S!.csv"
      ) else (
        set INPUTS="!D!\insurance-combined!S!.csv"
      )
      echo.
      echo == Generate !P! !V! !K!
      if "!K!"=="clean" (
        "%PY%" -m tabalyst generate --example insurance --rows %ROWS% --seed %SEED% --locales "!LOC!" !PROFARG! -d "!D!" --force
      ) else (
        "%PY%" -m tabalyst generate --example insurance --rows %ROWS% --seed %SEED% --locales "!LOC!" !PROFARG! --anomaly-profile dirty_realistic -d "!D!" --force
      )
      if errorlevel 1 goto fail
      if "!K!"=="dr" (
        rem The dirty run rewrites the clean CSVs too: drop them so the folder holds dirty data only.
        for %%F in ("!D!\insurance-*.csv") do (
          echo %%~nxF | findstr /c:"dirty_realistic" >nul || del "%%F"
        )
      )
    )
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
