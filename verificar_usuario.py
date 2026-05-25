import sys
sys.path.append('c:/Users/ICOMON/Documents/LINKS IMPORTANTES')
import database

# Verificar usuários com perfil similar a "Instrutores Técnicos"
try:
    with database.get_db_connection() as conn:
        cursor = conn.cursor()
        
        # Buscar usuário RAFAELLA
        cursor.execute('SELECT login, perfil FROM users WHERE login LIKE "%RAFAELLA%"')
        usuarios = cursor.fetchall()
        
        print('Usuários encontrados com "RAFAELLA":')
        for login, perfil in usuarios:
            print(f'  - Login: "{login}" | Perfil: "{perfil}"')
        
        # Buscar todos os perfis que contêm "Instrutor"
        cursor.execute('SELECT DISTINCT perfil FROM users WHERE perfil LIKE "%Instrutor%" ORDER BY perfil')
        perfis_instrutor = cursor.fetchall()
        
        print('\nPerfis que contêm "Instrutor":')
        for perfil, in perfis_instrutor:
            print(f'  - "{perfil}"')
        
        # Buscar todos os perfis únicos
        cursor.execute('SELECT DISTINCT perfil FROM users ORDER BY perfil')
        todos_perfis = cursor.fetchall()
        
        print(f'\nTodos os perfis ({len(todos_perfis)}):')
        for perfil, in todos_perfis:
            print(f'  - "{perfil}"')
            
except Exception as e:
    print(f'Erro: {e}')
    import traceback
    traceback.print_exc()
