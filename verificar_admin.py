import sys
sys.path.append('c:/Users/ICOMON/Documents/LINKS IMPORTANTES')
import database

# Verificar se RAFAELLA é admin
try:
    conn = database.get_connection()
    cursor = conn.cursor()
    
    cursor.execute('SELECT login, perfil FROM users WHERE login = ?', ('RAFAELLA',))
    user = cursor.fetchone()
    
    if user:
        login, perfil = user
        print(f'Usuário: {login}')
        print(f'Perfil: {perfil}')
        print(f'É admin? {perfil == "admin"}')
        
        if perfil != 'admin':
            print('\n⚠️  Você não está como admin!')
            print('Para acessar /admin/listar-links, você precisa:')
            print('1. Estar logado como usuário admin')
            print('2. Ou ter o perfil "admin" no banco')
            
            # Verificar quem é admin
            cursor.execute('SELECT login FROM users WHERE perfil = ?', ('admin',))
            admins = [row[0] for row in cursor.fetchall()]
            print(f'\nUsuários admin: {admins}')
    else:
        print('Usuário RAFAELLA não encontrado!')
    
    conn.close()
    
except Exception as e:
    print(f'Erro: {e}')
    import traceback
    traceback.print_exc()
