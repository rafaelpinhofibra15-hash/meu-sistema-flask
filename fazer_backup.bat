@echo off
title Executando Backup Diário - LINKS IMPORTANTES
echo Iniciando Backup Automatico...
python "C:\Users\ICOMON\Documents\LINKS IMPORTANTES\backup.py"
if %errorlevel% neq 0 (
    echo Ocorreu um erro no backup!
    pause
) else (
    echo Backup finalizado com sucesso!
    timeout /t 5
)
