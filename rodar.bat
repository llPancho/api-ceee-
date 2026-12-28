@echo off
setlocal
cd /d "%~dp0"
title Monitoramento CEEE - Teste Local

echo ================================================================
echo             MONITORAMENTO CEEE - AMBIENTE DE TESTE
echo ================================================================
echo.

if not exist ".env" if not exist "..\.env" (
    echo [AVISO] Arquivo .env nao encontrado no diretorio atual!
    echo Copie o arquivo .env.example para .env e preencha o GITHUB_TOKEN.
    echo.
    pause
    exit /b 1
)

if not exist ".venv\Scripts\python.exe" (
    echo [INFO] Ambiente virtual .venv nao encontrado. Configurando automaticamente...
    where uv >nul 2>&1
    if errorlevel 1 (
        echo [INFO] Criando venv com python...
        py -m venv .venv
        .venv\Scripts\python.exe -m pip install -r requirements.txt
    ) else (
        echo [INFO] Criando venv com uv...
        uv venv .venv
        uv pip install -r requirements.txt
    )
    if errorlevel 1 (
        echo [ERRO] Falha ao instalar as dependencias.
        pause
        exit /b 1
    )
    echo [INFO] Instalando navegador Chromium do Playwright...
    .venv\Scripts\playwright.exe install chromium
    echo [OK] Ambiente pronto!
    echo.
)

:MENU
echo Escolha o modo de execucao:
echo.
echo   [1] Teste rapido de 1 ciclo (Captura agora, salva no GitHub e encerra)
echo   [2] Monitoramento continuo (Executa agora e a cada 15 minutos)
echo   [3] Atualizar dependencias e Playwright
echo   [4] Sair
echo.
choice /c 1234 /n /m "Digite a opcao desejada [1-4]: "

if errorlevel 4 goto SAIR
if errorlevel 3 goto ATUALIZAR
if errorlevel 2 goto CONTINUO
if errorlevel 1 goto TESTE_UNICO

:TESTE_UNICO
cls
echo ================================================================
echo   Iniciando Teste de 1 Ciclo...
echo ================================================================
echo.
set TEST_ONCE=true
".venv\Scripts\python.exe" main.py
echo.
pause
cls
goto MENU

:CONTINUO
cls
echo ================================================================
echo   Iniciando Monitoramento Continuo (Pressione Ctrl+C para parar)...
echo ================================================================
echo.
set TEST_ONCE=false
".venv\Scripts\python.exe" main.py
echo.
pause
cls
goto MENU

:ATUALIZAR
cls
echo [INFO] Atualizando dependencias...
where uv >nul 2>&1
if %errorlevel% equ 0 (
    uv pip install -r requirements.txt
) else (
    ".venv\Scripts\python.exe" -m pip install -r requirements.txt
)
".venv\Scripts\playwright.exe" install chromium
echo.
echo [OK] Dependencias atualizadas!
echo.
pause
cls
goto MENU

:SAIR
exit /b 0