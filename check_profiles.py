import database

conn = database.get_connection()
cursor = conn.cursor()

# Verificar se tabela existe
cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='profiles'")
result = cursor.fetchone()
print('Tabela profiles existe:', result is not None)

if result:
    # Verificar estrutura da tabela
    cursor.execute("PRAGMA table_info(profiles)")
    columns = cursor.fetchall()
    print('Estrutura da tabela profiles:')
    for col in columns:
        print(f'  - {col[1]} ({col[2]})')
    
    # Verificar quantidade
    cursor.execute('SELECT COUNT(*) FROM profiles')
    count = cursor.fetchone()[0]
    print('Quantidade de perfis:', count)
    
    # Listar perfis
    cursor.execute('SELECT slug, nome FROM profiles')
    perfis = cursor.fetchall()
    print('Perfis existentes:')
    for slug, nome in perfis:
        print(f'  - {slug}: {nome}')

conn.close()
