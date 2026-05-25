import sqlite3
import os

def verificar_versao(pasta_versao):
    db_path = f'c:/Users/ICOMON/Documents/Backup/LINKS IMPORTANTES/LINKS IMPORTANTES {pasta_versao}/database.db'
    print(f'\n=== Verificando {pasta_versao.upper()} ===')
    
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
                    
                    if tarefas_count > 0:
                        cursor.execute('SELECT id, titulo, tipo, ordem FROM cronograma_tarefas ORDER BY ordem')
                        tarefas = cursor.fetchall()
                        for t in tarefas:
                            print(f'    Tarefa ID: {t[0]}, Título: {t[1]}, Tipo: {t[2]}, Ordem: {t[3]}')
                    
                    # Verificar permissões
                    cursor.execute('SELECT COUNT(*) FROM cronograma_permissoes')
                    perm_count = cursor.fetchone()[0]
                    print(f'Total de permissões: {perm_count}')
                    
                    if perm_count > 0:
                        cursor.execute('SELECT perfil, permissao FROM cronograma_permissoes')
                        perms = cursor.fetchall()
                        for p in perms:
                            print(f'    Permissão: {p[0]} ({p[1]})')
                else:
                    print('Nenhum cronograma encontrado')
            else:
                print('Tabela cronogramas não encontrada')
            
            conn.close()
        except Exception as e:
            print(f'Erro ao verificar: {e}')
    else:
        print('Banco de dados não encontrado')

# Verificar versões mais recentes
for versao in ['v55', 'v53', 'v52', 'v51']:
    verificar_versao(versao)

print('\n=== COMPARAÇÃO COM VERSÃO ATUAL ===')
# Verificar versão atual
try:
    conn = sqlite3.connect('c:/Users/ICOMON/Documents/LINKS IMPORTANTES/database.db')
    cursor = conn.cursor()
    cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='cronogramas'")
    if cursor.fetchone():
        cursor.execute('SELECT COUNT(*) FROM cronogramas')
        count = cursor.fetchone()[0]
        print(f'Versão atual - Cronogramas: {count}')
        
        if count > 0:
            cursor.execute('SELECT id, titulo, data_inicio, duracao_total FROM cronogramas')
            for c in cursor.fetchall():
                print(f'  ID: {c[0]}, Título: {c[1]}, Início: {c[2]}, Duração: {c[3]}')
    conn.close()
except Exception as e:
    print(f'Erro na versão atual: {e}')
