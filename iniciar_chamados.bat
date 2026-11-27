@echo off
chcp 65001 >nul
title Chamados de TI
cd /d "%~dp0"

set PY=
where py >nul 2>nul && set PY=py
if not defined PY where python >nul 2>nul && set PY=python
if not defined PY goto sempython

%PY% -c "import flask, PIL, reportlab" >nul 2>nul
if errorlevel 1 goto instalar
goto rodar

:instalar
echo Instalando as dependencias. Isso so acontece na primeira vez e precisa de internet...
%PY% -m pip install -r requirements.txt
if errorlevel 1 goto falhapip
goto rodar

:rodar
echo.
echo Chamados de TI rodando em http://127.0.0.1:5000
echo Deixe esta janela aberta. Para encerrar, feche-a ou pressione Ctrl+C.
echo.
start "" cmd /c "timeout /t 2 >nul & start http://127.0.0.1:5000"
%PY% run.py
pause
exit /b 0

:sempython
echo Python nao encontrado.
echo Instale em https://www.python.org/downloads/ marcando a opcao "Add Python to PATH".
pause
exit /b 1

:falhapip
echo Nao foi possivel instalar as dependencias. Verifique a conexao com a internet.
pause
exit /b 1
