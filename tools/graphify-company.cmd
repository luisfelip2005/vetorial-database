@echo off
rem graphify-company.cmd - Graphify com extracao semantica desligada.
rem Uso: bin\graphify-company.cmd . --no-viz --code-only
setlocal
set "GRAPHIFY_BACKEND=none"
set "GRAPHIFY_QUERY_LOG_DISABLE=1"
where graphify >nul 2>nul
if errorlevel 1 (
  echo graphify nao encontrado no PATH. Instale com: uv tool install "graphifyy==0.9.123" 1>&2
  exit /b 2
)
graphify %*
exit /b %ERRORLEVEL%
