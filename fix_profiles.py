import sqlite3

def fix_profiles():
    print("=== CORREÇÃO DE PERFIS E LINKS ===")
    
    try:
        # Conectar ao banco de dados
        conn = sqlite3.connect('database.db')
        cursor = conn.cursor()
        
        # 1. Atualizar os slugs dos perfis para maiúsculo
        cursor.execute("UPDATE profiles SET slug = 'VIVO1' WHERE id = 7")
        cursor.execute("UPDATE profiles SET slug = 'VIVO2' WHERE id = 6")
        
        # 2. Atualizar os perfis dos usuários
        cursor.execute("UPDATE users SET perfil = 'VIVO1' WHERE perfil = 'vivo-chamilo'")
        cursor.execute("UPDATE users SET perfil = 'VIVO2' WHERE perfil = 'vivo-isa'")
        
        # 3. Atualizar os links para usar maiúsculo
        cursor.execute("UPDATE links SET perfil = 'VIVO1' WHERE perfil = 'vivo-chamilo'")
        cursor.execute("UPDATE links SET perfil = 'VIVO2' WHERE perfil = 'vivo-isa'")
        
        # 4. Verificar se há links com perfil em minúsculo
        cursor.execute("SELECT id, perfil, titulo FROM links WHERE perfil != UPPER(perfil)")
        links_desatualizados = cursor.fetchall()
        
        if links_desatualizados:
            print("\n=== LINKS ATUALIZADOS ===")
            for link in links_desatualizados:
                print(f"ID: {link[0]}, Perfil: {link[1]}, Título: {link[2]}")
        
        # 5. Verificar usuários afetados
        cursor.execute("SELECT id, login, perfil, nome_completo FROM users WHERE perfil IN ('VIVO1', 'VIVO2')")
        usuarios_afetados = cursor.fetchall()
        
        print("\n=== USUÁRIOS ATUALIZADOS ===")
        for usuario in usuarios_afetados:
            print(f"ID: {usuario[0]}, Login: {usuario[1]}, Perfil: {usuario[2]}, Nome: {usuario[3]}")
        
        # 6. Verificar links por perfil
        print("\n=== LINKS POR PERFIL ===")
        for perfil in ['VIVO1', 'VIVO2']:
            cursor.execute("SELECT COUNT(*) FROM links WHERE perfil = ?", (perfil,))
            count = cursor.fetchone()[0]
            print(f"Perfil {perfil}: {count} links")
        
        # Confirmar as alterações
        conn.commit()
        print("\n✅ Todas as alterações foram salvas com sucesso!")
        
    except Exception as e:
        print(f"\n❌ Ocorreu um erro: {str(e)}")
        if 'conn' in locals():
            conn.rollback()
    finally:
        if 'conn' in locals():
            conn.close()
        input("\nPressione Enter para sair...")

if __name__ == "__main__":
    fix_profiles()
