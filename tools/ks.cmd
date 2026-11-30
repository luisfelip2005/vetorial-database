@echo off
rem ks.cmd - atalho Windows para a memoria vetorial do Knowledge Stack.
rem Requer Python 3 no PATH (ou o launcher "py"). Usa o venv do projeto.
setlocal
if "%KS_ROOT%"=="" set "KS_ROOT=%USERPROFILE%\knowledge"
where py >nul 2>nul
if %ERRORLEVEL%==0 (
  py -3 "%~dp0ks.py" %*
) else (
  python "%~dp0ks.py" %*
)
exit /b %ERRORLEVEL%
