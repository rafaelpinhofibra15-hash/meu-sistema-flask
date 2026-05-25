import sqlite3
import os

base_path = 'c:/Users/ICOMON/Documents/Backup/LINKS IMPORTANTES'
versoes = ['LINKS IMPORTANTES v49', 'LINKS IMPORTANTES v48', 'LINKS IMPORTANTES v47', 'LINKS IMPORTANTES v46']

for versao in versoes:
    db_path = f'{base_path}/{versao}/database.db'
    print(f'\n=== {versao.upper()} ===')
    
    if os.path.exists(db_path):
        try:
            conn = sqlite3.connect(db_path)
            cursor = conn.cursor()
            
            # Verificar se tabela cronogramas existe
            cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='cronogramas'")
            table_exists = cursor.fetchone()
            
            if table_exists:
                cursor.execute('SELECT COUNT(*) FROM cronogramas')
                count = cursor.fetchone()[0]
                print(f'Cronogramas encontrados: {count}')
                
                if count > 0:
                    cursor.execute('SELECT id, titulo, data_inicio, duracao_total, criado_em FROM cronogramas ORDER BY criado_em DESC')
                    cronogramas = cursor.fetchall()
                    for c in cronogramas:
                        print(f'  ID: {c[0]}, Título: {c[1]}, Início: {c[2]}, Duração: {c[3]}, Criado: {c[4]}')
                    
                    # Verificar tarefas
                    cursor.execute('SELECT COUNT(*) FROM cronograma_tarefas')
                    tarefas_count = cursor.fetchone()[0]
                    print(f'Total de tarefas: {tarefas_count}')
                    
                    # Verificar permissões
                    cursor.execute('SELECT COUNT(*) FROM cronograma_permissoes')
                    perm_count = cursor.fetchone()[0]
                    print(f'Total de permissões: {perm_count}')
            else:
                print('Tabela cronogramas não encontrada')
            
            conn.close()
        except Exception as e:
            print(f'Erro ao verificar: {e}')
    else:
        print('Banco de dados não encontrado')

print('\n=== VERIFICANDO VERSÃO ATUAL ===')
try:
    conn = sqlite3.connect('c:/Users/ICOMON/Documents/LINKS IMPORTANTES/database.db')
    cursor = conn.cursor()
    cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='cronogramas'")
    if cursor.fetchone():
        cursor.execute('SELECT COUNT(*) FROM cronogramas')
        count = cursor.fetchone()[0]
        print(f'Versão atual - Cronogramas: {count}')
        
        if count > 0:
            cursor.execute('SELECT id, titulo, data_inicio, duracao_total, criado_em FROM cronogramas ORDER BY criado_em DESC')
            cronogramas = cursor.fetchall()
            for c in cronogramas:
                print(f'  ID: {c[0]}, Título: {c[1]}, Início: {c[2]}, Duração: {c[3]}, Criado: {c[4]}')
                
            # Verificar tarefas
            cursor.execute('SELECT COUNT(*) FROM cronograma_tarefas')
            tarefas_count = cursor.fetchone()[0]
            print(f'Total de tarefas: {tarefas_count}')
            
            # Verificar permissões
            cursor.execute('SELECT COUNT(*) FROM cronograma_permissoes')
            perm_count = cursor.fetchone()[0]
            print(f'Total de permissões: {perm_count}')
    conn.close()
except Exception as e:
    print(f'Erro na versão atual: {e}')
