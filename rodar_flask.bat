@echo off
cd "C:\Users\ICOMON\Documents\LINKS IMPORTANTES"

echo Inicializando banco de dados...
python -c "import database; database.init_db(); print('Banco OK!')"

echo.
echo Iniciando Flask na porta 8000...
echo Acesse: http://localhost:8000
echo.
echo Usuario: RafaelPinho
echo Senha: @21314100
echo.

python app.py
