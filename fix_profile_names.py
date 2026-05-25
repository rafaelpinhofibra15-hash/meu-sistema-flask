import sqlite3

def update_profile_names():
    try:
        print("=== ATUALIZAÇÃO DE NOMES DE PERFIL ===")
        print("Este script irá ajudar a atualizar os nomes dos perfis nos links.")
        
        # Conectar ao banco de dados
        conn = sqlite3.connect('database.db')
        cursor = conn.cursor()
        
        # 1. Listar todos os perfis
        cursor.execute('SELECT id, nome, slug FROM profiles')
        profiles = cursor.fetchall()
        
        print("\n=== PERFIS CADASTRADOS ===")
        for profile in profiles:
            print(f"ID: {profile[0]}, Nome: {profile[1]}, Slug: {profile[2]}")
        
        # 2. Verificar links com perfis que não existem ou estão desatualizados
        cursor.execute("""
            SELECT DISTINCT l.perfil, COUNT(*) as total
            FROM links l
            LEFT JOIN profiles p ON l.perfil = p.slug
            WHERE p.id IS NULL
            GROUP BY l.perfil
            ORDER BY total DESC
        """)
        
        orphaned_links = cursor.fetchall()
        
        if not orphaned_links:
            print("\n✅ Todos os links estão com perfis válidos!")
            return
            
        print("\n=== PERFIS QUE PRECISAM SER ATUALIZADOS ===")
        for link in orphaned_links:
            print(f"Perfil: {link[0]}, Total de links: {link[1]}")
        
        # 3. Atualizar automaticamente os perfis que podem ser mapeados
        updates = [
            ('vivo-isa', 'VIVO1'),
            ('vivo-chamilo', 'VIVO2')
        ]
        
        print("\n=== ATUALIZANDO PERFIS ===")
        for old_slug, new_name in updates:
            # Verificar se o novo nome de perfil existe
            cursor.execute('SELECT id FROM profiles WHERE nome = ?', (new_name,))
            profile = cursor.fetchone()
            
            if not profile:
                print(f"❌ Perfil de destino '{new_name}' não encontrado!")
                continue
                
            # Atualizar os links
            cursor.execute("""
                UPDATE links 
                SET perfil = ? 
                WHERE LOWER(perfil) = LOWER(?)
            """, (new_name, old_slug))
            
            if cursor.rowcount > 0:
                print(f"✅ {cursor.rowcount} links atualizados de '{old_slug}' para '{new_name}'")
                conn.commit()
        
        # 4. Verificar se ainda existem perfis desatualizados
        cursor.execute("""
            SELECT DISTINCT l.perfil, COUNT(*) as total
            FROM links l
            LEFT JOIN profiles p ON l.perfil = p.slug
            WHERE p.id IS NULL
            GROUP BY l.perfil
        """)
        
        remaining_issues = cursor.fetchall()
        
        if remaining_issues:
            print("\n⚠️  Ainda existem perfis que precisam ser corrigidos manualmente:")
            for issue in remaining_issues:
                print(f"- {issue[0]} ({issue[1]} links)")
            
            print("\nSugestão de comando SQL para corrigir manualmente:")
            for issue in remaining_issues:
                print(f"-- Para corrigir '{issue[0]}', execute:")
                print(f"-- UPDATE links SET perfil = 'NOVO_PERFIL' WHERE perfil = '{issue[0]}';\n")
        else:
            print("\n✅ Todos os perfis foram atualizados com sucesso!")
            
    except Exception as e:
        print(f"\n[ERRO] Ocorreu um erro: {str(e)}")
        if 'conn' in locals():
            conn.rollback()
    finally:
        if 'conn' in locals():
            conn.close()
        input("\nPressione Enter para sair...")

if __name__ == "__main__":
    update_profile_names()
