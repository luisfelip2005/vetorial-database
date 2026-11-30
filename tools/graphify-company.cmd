@echo off
rem graphify-company.cmd - Graphify com guarda corporativa.
rem Delega para graphify_company.py: forca --code-only/--no-viz e GRAPHIFY_BACKEND=none.
setlocal
where py >nul 2>nul
if errorlevel 1 (
  python "%~dp0graphify_company.py" %*
) else (
  py -3 "%~dp0graphify_company.py" %*
)
exit /b %ERRORLEVEL%
