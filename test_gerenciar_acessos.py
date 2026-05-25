import app
import database

# Testar a rota gerenciar_acessos
print('=== TESTE COMPLETO DA ROTA ===')

# Obter perfis da função
try:
    conn = database.get_connection()
    cursor = conn.cursor()
    
    # Obter todos os perfis
    cursor.execute('SELECT DISTINCT slug, nome FROM profiles ORDER BY slug')
    perfis_completos = cursor.fetchall()
    
    print(f'Total de perfis no banco: {len(perfis_completos)}')
    print('\nPerfis disponíveis:')
    for slug, nome in perfis_completos:
        print(f'  - {slug} -> {nome}')
    
    # Verificar se os perfis que o usuário quer estão lá
    perfis_desejados = [
        'gest-o-de-turma-claro-sp',
        'gest-o-de-turma-claro-rs', 
        'gest-o-de-turma-vivo',
        'gest-o-de-turmas-icomon'
    ]
    
    print('\n=== VERIFICAÇÃO DOS PERFIS DESEJADOS ===')
    for perfil_desejado in perfis_desejados:
        encontrado = any(p[0] == perfil_desejado for p in perfis_completos)
        if encontrado:
            slug, nome = next(p for p in perfis_completos if p[0] == perfil_desejado)
            print(f'✅ {perfil_desejado} -> {nome}')
        else:
            print(f'❌ {perfil_desejado} - NÃO ENCONTRADO')
    
    conn.close()
    
except Exception as e:
    print(f'Erro: {e}')
    import traceback
    traceback.print_exc()
