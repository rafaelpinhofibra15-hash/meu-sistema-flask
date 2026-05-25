@echo off
cd "C:\Users\ICOMON\Documents\LINKS IMPORTANTES"

echo ========================================
echo Inicializando Sistema de Links
echo ========================================
echo.

REM --- Verifica se o Python esta instalado ---
python --version >nul 2>&1
if errorlevel 1 (
    echo [ERRO] Python nao encontrado! Instale o Python primeiro.
    pause
    exit /b 1
)

REM --- Instala dependencias se necessario ---
echo [1/4] Verificando dependencias...
pip install -r requirements.txt

REM --- Inicializa o banco de dados ---
echo.
echo [2/4] Inicializando banco de dados...
python -c "import database; database.init_db(); print('Banco de dados inicializado com sucesso!')"

if errorlevel 1 (
    echo [ERRO] Falha ao inicializar o banco de dados!
    pause
    exit /b 1
)

REM --- Abre o Flask em uma janela PowerShell ---
echo.
echo [3/4] Iniciando servidor Flask...
start "FLASK - Sistema de Links" powershell -NoExit -Command "python app.py"

REM --- Pequena espera para garantir que o Flask iniciou ---
timeout /t 5 > nul

REM --- Abre o navegador automaticamente ---
echo.
echo [4/4] Abrindo navegador...
start http://localhost:8000

REM --- Abre o Cloudflared em outra janela PowerShell (opcional) ---
echo.
echo Deseja abrir o Cloudflared para acesso externo? (S/N)
set /p choice=
if /i "%choice%"=="S" (
    echo Iniciando Cloudflared...
    start "CLOUDFLARE" powershell -NoExit -Command "cloudflared tunnel --url http://localhost:8000"
)

echo.
echo ========================================
echo Sistema iniciado com sucesso!
echo ========================================
echo Usuario: RafaelPinho
echo Senha: @21314100
echo ========================================
echo.
echo Pressione qualquer tecla para sair...
pause >nul
