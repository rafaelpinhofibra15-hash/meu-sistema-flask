import database

# Buscar informações do quiz TESTE
conteudos = database.get_conteudos()
for c in conteudos:
    if c['titulo'] == 'TESTE':
        print(f'Quiz TESTE encontrado (ID: {c["id"]}):')
        print(f'- Tipo: {c["tipo"]}')
        print(f'- Ativo: {c["ativo"]}')
        print(f'- Regra de exibição: {c["regra_exibicao"]}')
        print(f'- Intervalo acessos: {c.get("intervalo_acessos", 1)}')
        print(f'- Intervalo dias: {c.get("intervalo_dias", 1)}')
        print(f'- Dia X após login: {c.get("dia_x_apos_login", 1)}')
        
        # Verificar permissões do quiz
        conn = database.get_connection()
        cursor = conn.cursor()
        cursor.execute('SELECT * FROM conteudo_permissoes WHERE conteudo_id = ?', (c['id'],))
        permissoes = cursor.fetchall()
        print(f'- Permissões: {len(permissoes)}')
        for p in permissoes:
            print(f'  * {p["perfil"]} ({p["permissao"]})')
        conn.close()
        
        # Verificar se usuário RafaelPinho já viu o quiz
        user_id = 5  # ID do RafaelPinho
        viu = database.usuario_viu_conteudo(user_id, c['id'])
        print(f'- RafaelPinho já viu: {viu}')
        
        # Contar acessos do usuário
        total_acessos = database.contar_acessos_usuario(user_id)
        print(f'- Total de acessos: {total_acessos}')
        
        break
else:
    print('Quiz TESTE não encontrado')
