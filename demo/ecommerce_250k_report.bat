@echo off
rem Uses the Tabalyst of this checkout (its src folder), not an installed version.
rem Output goes outside the checkout (see AGENTS.md). Edit ROWS, SEED or OUT below.
setlocal
set "ROWS=250000"
set "SEED=42"
set "OUT=D:\GIT.test\tabalyst\demo"
pushd "%~dp0.."
set "REPO=%CD%"
set "PY=%REPO%\.venv\Scripts\python.exe"
set "PYTHONPATH=%REPO%\src"
set "PYTHONUTF8=1"
rem Own Tabalyst workspace: the default one has a lock shared by every Tabalyst process of the machine.
set "TABALYST_HOME=%OUT%\.tabalyst"
set "CLEAN=%OUT%\ecommerce-250k"
set "DIRTY=%OUT%\ecommerce-250k.dr"
set "CLEANCSV=%CLEAN%\ecommerce-orders.csv"
set "DIRTYCSV=%DIRTY%\ecommerce-orders.dirty_realistic.csv"
echo Checkout: %REPO%
"%PY%" --version || goto fail
"%PY%" -m tabalyst --version || goto fail
echo.
echo == report (clean)
"%PY%" -m tabalyst report "%CLEANCSV%" -d "%CLEAN%\report" --force --no-progress || goto fail
echo.
echo == report --details (clean)
"%PY%" -m tabalyst report "%CLEANCSV%" -d "%CLEAN%\report-details" --details --yes --force --no-progress || goto fail
echo.
echo == report (dirty_realistic)
"%PY%" -m tabalyst report "%DIRTYCSV%" -d "%DIRTY%\report" --force --no-progress || goto fail
echo.
echo == report --details (dirty_realistic)
"%PY%" -m tabalyst report "%DIRTYCSV%" -d "%DIRTY%\report-details" --details --yes --force --no-progress || goto fail

echo.
echo Done. Output: %OUT%
goto end
:fail
echo.
echo FAILED (see above).
:end
popd
pause
