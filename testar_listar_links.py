import sys
sys.path.append('c:/Users/ICOMON/Documents/LINKS IMPORTANTES')
import database

# Testar se a rota listar-links funciona
try:
    print("Testando dados para a rota /admin/listar-links...")
    
    # Testar conexão e dados
    conn = database.get_connection()
    cursor = conn.cursor()
    
    # Testar query principal
    cursor.execute('''
        SELECT DISTINCT id, perfil, titulo, url, classificacao, imagem_url 
        FROM links 
        ORDER BY perfil, titulo
    ''')
    links = cursor.fetchall()
    print(f'Links encontrados: {len(links)}')
    
    if links:
        print('Exemplo de link:')
        print(f'  ID: {links[0][0]}')
        print(f'  Perfil: {links[0][1]}')
        print(f'  Título: {links[0][2]}')
        print(f'  URL: {links[0][3]}')
    
    # Testar query de perfis
    cursor.execute('SELECT DISTINCT perfil FROM users ORDER BY perfil')
    todos_perfis = [row[0] for row in cursor.fetchall()]
    print(f'Perfis encontrados: {len(todos_perfis)}')
    print(f'Perfis: {todos_perfis[:5]}...' if len(todos_perfis) > 5 else f'Perfis: {todos_perfis}')
    
    conn.close()
    print('✅ Teste concluído com sucesso!')
    
except Exception as e:
    print(f'❌ Erro: {e}')
    import traceback
    traceback.print_exc()
