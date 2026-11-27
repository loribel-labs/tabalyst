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
echo == Generate clean (ecommerce-250k)
"%PY%" -m tabalyst generate --example ecommerce --rows %ROWS% --seed %SEED% -d "%CLEAN%" --force || goto fail
echo.
echo == Generate dirty_realistic (ecommerce-250k.dr)
"%PY%" -m tabalyst generate --example ecommerce --rows %ROWS% --seed %SEED% --anomaly-profile dirty_realistic -d "%DIRTY%" --force || goto fail
rem The dirty run rewrites the clean CSV too: drop it so each folder holds its own data.
del "%DIRTY%\ecommerce-orders.csv"

echo.
echo Done. Output: %OUT%
goto end
:fail
echo.
echo FAILED (see above).
:end
popd
pause
