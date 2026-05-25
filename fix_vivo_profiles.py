import sqlite3

def fix_vivo_profiles():
    print("=== CORREÇÃO DE PERFIS VIVO ===")
    print("Atualizando perfis 'vivo-isa' e 'vivo-chamilo'...")
    
    try:
        # Conectar ao banco de dados
        conn = sqlite3.connect('database.db')
        cursor = conn.cursor()
        
        # 1. Atualizar 'vivo-isa' para 'VIVO1'
        cursor.execute("""
            UPDATE links 
            SET perfil = 'VIVO1' 
            WHERE LOWER(perfil) = 'vivo-isa'
        """)
        updated_isa = cursor.rowcount
        
        # 2. Atualizar 'vivo-chamilo' para 'VIVO2'
        cursor.execute("""
            UPDATE links 
            SET perfil = 'VIVO2' 
            WHERE LOWER(perfil) = 'vivo-chamilo'
        """)
        updated_chamilo = cursor.rowcount
        
        # Confirmar as alterações
        conn.commit()
        
        # Verificar os resultados
        cursor.execute("SELECT perfil, COUNT(*) as total FROM links GROUP BY perfil")
        results = cursor.fetchall()
        
        print("\n=== RESUMO DAS ALTERAÇÕES ===")
        print(f"- Atualizados {updated_isa} links de 'vivo-isa' para 'VIVO1'")
        print(f"- Atualizados {updated_chamilo} links de 'vivo-chamilo' para 'VIVO2'")
        
        print("\n=== TOTAL DE LINKS POR PERFIL ===")
        for row in results:
            print(f"- {row[0]}: {row[1]} links")
        
        print("\nProcesso concluído com sucesso!")
        
    except Exception as e:
        print(f"\n[ERRO] Ocorreu um erro: {str(e)}")
        if 'conn' in locals():
            conn.rollback()
    finally:
        if 'conn' in locals():
            conn.close()
        input("\nPressione Enter para sair...")

if __name__ == "__main__":
    fix_vivo_profiles()
