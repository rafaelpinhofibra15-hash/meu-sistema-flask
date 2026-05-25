import database

# Buscar usuário RafaelPinho
user = database.get_user_by_login('RafaelPinho')
if user:
    print('Usuário encontrado:')
    print(f'ID: {user["id"]}')
    print(f'Login: {user["login"]}')
    print(f'Perfil: {user["perfil"]}')
    print(f'Turma: {user["turma"]}')
    
    # Verificar conteúdos pendentes
    conteudos = database.get_conteudos_para_exibir(user['id'])
    print(f'\nConteúdos pendentes: {len(conteudos)}')
    for c in conteudos:
        print(f'- {c["titulo"]} (Tipo: {c["tipo"]})')
        
    # Verificar todos os conteúdos disponíveis
    print(f'\nTodos os conteúdos no banco:')
    all_conteudos = database.get_conteudos()
    for c in all_conteudos:
        print(f'- {c["titulo"]} (Tipo: {c["tipo"]}, ID: {c["id"]})')
        
else:
    print('Usuário não encontrado')
