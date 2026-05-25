"""
Migration script to add imagem_url column to links table
"""
import sqlite3
import os

def migrate():
    db_path = os.path.join(os.path.dirname(__file__), '..', 'database.db')
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    
    try:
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
            print("✅ Coluna 'imagem_url' adicionada com sucesso à tabela 'links'")
        else:
            print("ℹ️ A coluna 'imagem_url' já existe na tabela 'links'")
            
    except Exception as e:
        print(f"❌ Erro durante a migração: {str(e)}")
        conn.rollback()
    finally:
        conn.close()

if __name__ == "__main__":
    migrate()
