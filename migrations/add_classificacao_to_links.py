"""
Migration script to add classificacao column to links table
"""
import sqlite3
import os

def migrate():
    db_path = os.path.join(os.path.dirname(__file__), '..', 'instance', 'links.db')
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    
    try:
        # Check if classificacao column already exists
        cursor.execute("PRAGMA table_info(links)")
        columns = [column[1] for column in cursor.fetchall()]
        
        if 'classificacao' not in columns:
            # Add the classificacao column
            cursor.execute('''
                ALTER TABLE links
                ADD COLUMN classificacao TEXT
            ''')
            conn.commit()
            print("✅ Successfully added 'classificacao' column to 'links' table")
        else:
            print("ℹ️ 'classificacao' column already exists in 'links' table")
            
    except Exception as e:
        print(f"❌ Error during migration: {str(e)}")
        conn.rollback()
    finally:
        conn.close()

if __name__ == "__main__":
    migrate()
