import sqlite3

def migrate():
    try:
        conn = sqlite3.connect('database.db')
        cursor = conn.cursor()
        
        # Verificar se a coluna imagem_url já existe
        cursor.execute("PRAGMA table_info(links)")
        columns = [column[1] for column in cursor.fetchall()]
        
        if 'imagem_url' not in columns:
            # Adicionar a coluna imagem_url
            cursor.execute('''
                ALTER TABLE links
                ADD COLUMN imagem_url TEXT
            ''')
            conn.commit()
            print("[SUCESSO] Coluna 'imagem_url' adicionada com sucesso a tabela 'links'")
        else:
            print("[INFO] A coluna 'imagem_url' ja existe na tabela 'links'")
            
    except Exception as e:
        print(f"[ERRO] Ocorreu um erro: {str(e)}")
        if 'conn' in locals():
            conn.rollback()
    finally:
        if 'conn' in locals():
            conn.close()

if __name__ == "__main__":
    migrate()
