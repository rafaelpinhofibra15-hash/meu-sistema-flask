import sys
sys.path.append('c:/Users/ICOMON/Documents/LINKS IMPORTANTES')
import database

# Testar acesso do usuário RAFAELLA à rota /instrutor
try:
    # Verificar se o usuário existe
    conn = database.get_connection()
    cursor = conn.cursor()
    
    cursor.execute('SELECT id, login, perfil FROM users WHERE login = ?', ('RAFAELLA',))
    user = cursor.fetchone()
    
    if user:
        user_id, login, perfil = user
        print(f'Usuário encontrado: {login} (ID: {user_id}) - Perfil: "{perfil}"')
        
        # Verificar se tem permissão de instrutor
        allowed_profiles = ('instrutor', 'INSTRUTORES TÉCNICOS', 'admin')
        has_permission = perfil in allowed_profiles
        print(f'Tem permissão de instrutor? {has_permission}')
        print(f'Perfis permitidos: {allowed_profiles}')
        
        # Testar funções do painel instrutor
        print('\nTestando funções do painel instrutor:')
        
        turmas = database.get_turmas()
        print(f'- Turmas encontradas: {len(turmas)} - {turmas[:3]}...' if len(turmas) > 3 else f'- Turmas encontradas: {turmas}')
        
        links = database.get_all_links()
        print(f'- Links encontrados: {len(links)}')
        
        visibility = database.get_all_turma_link_visibility()
        print(f'- Visibilidade de links: {len(visibility)} turmas com configuração')
        
        if turmas:
            selected_turma = turmas[0]
            allowed_profiles = database.get_profiles_for_turma(selected_turma)
            print(f'- Perfis permitidos para turma "{selected_turma}": {allowed_profiles}')
        
    else:
        print('Usuário RAFAELLA não encontrado!')
    
    conn.close()
    
except Exception as e:
    print(f'Erro: {e}')
    import traceback
    traceback.print_exc()
