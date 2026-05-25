import sys
sys.path.append('c:/Users/ICOMON/Documents/LINKS IMPORTANTES')
import database

# Testar diretamente a função
try:
    perfis = database.get_all_profiles()
    print('Todos os perfis:', perfis)
    
    perfis_disponiveis = [p for p in perfis if p != 'admin']
    print('Perfis disponíveis:', perfis_disponiveis)
    print('Quantidade:', len(perfis_disponiveis))
    
    # Verificar se há perfis com caracteres especiais
    for perfil in perfis_disponiveis:
        if any(c in perfil for c in ['ç', 'ã', 'õ', 'é', 'í', 'ó', 'ú', ' ']):
            print(f'  Perfil com especial: "{perfil}"')
        
except Exception as e:
    print(f'Erro: {e}')
    import traceback
    traceback.print_exc()
