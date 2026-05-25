import sys
sys.path.append('c:/Users/ICOMON/Documents/LINKS IMPORTANTES')
import database

# Verificar diretamente no banco
try:
    with database.get_db_connection() as conn:
        cursor = conn.cursor()
        
        # Buscar todos os usuários para verificação
        cursor.execute('SELECT nome_completo, perfil, turma FROM users LIMIT 20')
        usuarios = cursor.fetchall()
        
        print('Primeiros 20 usuários (nome, perfil, turma):')
        for nome, perfil, turma in usuarios:
            print(f'  - {nome} | {perfil} | {turma}')
        
        # Buscar usuários que possam ter "CSR" no nome ou turma
        cursor.execute('''
            SELECT nome_completo, perfil, turma 
            FROM users 
            WHERE turma LIKE '%CSR%' OR 
                  nome_completo LIKE '%CSR%' OR
                  perfil LIKE '%CSR%'
        ''')
        
        usuarios_csr = cursor.fetchall()
        print(f'\nUsuários com CSR (encontrados: {len(usuarios_csr)}):')
        for nome, perfil, turma in usuarios_csr:
            print(f'  - {nome} | {perfil} | {turma}')
    
except Exception as e:
    print(f'Erro: {e}')
    import traceback
    traceback.print_exc()
