import sqlite3

def check_and_update_profile():
    try:
        # Conectar ao banco de dados
        conn = sqlite3.connect('database.db')
        cursor = conn.cursor()
        
        # 1. Verificar perfis existentes
        print("\n=== PERFIS EXISTENTES ===")
        cursor.execute('SELECT id, nome, slug FROM profiles')
        profiles = cursor.fetchall()
        for profile in profiles:
            print(f"ID: {profile[0]}, Nome: {profile[1]}, Slug: {profile[2]}")
        
        # 2. Verificar links com perfil contendo 'Vivo' ou similar
        print("\n=== LINKS COM PERFIL CONTENDO 'VIVO' ===")
        cursor.execute("""
            SELECT DISTINCT perfil, COUNT(*) as total 
            FROM links 
            WHERE perfil LIKE '%Vivo%' OR perfil LIKE '%vivo%' OR perfil LIKE '%VIVO%'
            GROUP BY perfil
        """)
        links = cursor.fetchall()
        
        if not links:
            print("Nenhum link encontrado com perfil contendo 'Vivo'.")
            return
            
        for link in links:
            print(f"Perfil: {link[0]}, Total de links: {link[1]}")
        
        # 3. Perguntar ao usuário qual perfil atualizar
        old_name = input("\nDigite o nome exato do perfil que deseja atualizar: ")
        new_name = input(f"Digite o novo nome para o perfil '{old_name}': ")
        
        if not old_name or not new_name:
            print("Operação cancelada: Nomes inválidos.")
            return
            
        # 4. Confirmar a operação
        confirm = input(f"\nDeseja realmente atualizar todos os links de '{old_name}' para '{new_name}'? (s/n): ")
        
        if confirm.lower() != 's':
            print("Operação cancelada pelo usuário.")
            return
            
        # 5. Atualizar os registros
        cursor.execute('UPDATE links SET perfil = ? WHERE perfil = ?', (new_name, old_name))
        conn.commit()
        
        print(f"\n✅ {cursor.rowcount} links atualizados de '{old_name}' para '{new_name}'")
        
        # 6. Verificar a atualização
        cursor.execute('SELECT COUNT(*) FROM links WHERE perfil = ?', (new_name,))
        count = cursor.fetchone()[0]
        print(f"Total de links com o perfil '{new_name}': {count}")
        
    except Exception as e:
        print(f"\n❌ Ocorreu um erro: {str(e)}")
        if 'conn' in locals():
            conn.rollback()
    finally:
        if 'conn' in locals():
            conn.close()

if __name__ == "__main__":
    print("=== ATUALIZAÇÃO DE NOME DE PERFIL ===")
    print("Este script irá ajudar a atualizar o nome de um perfil em todos os links.")
    check_and_update_profile()
    input("\nPressione Enter para sair...")
