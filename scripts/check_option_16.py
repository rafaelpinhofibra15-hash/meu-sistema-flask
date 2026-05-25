import sqlite3, os
DB='database.db'
if not os.path.exists(DB):
    print('database.db not found')
    raise SystemExit(1)
conn=sqlite3.connect(DB)
conn.row_factory=sqlite3.Row
cur=conn.cursor()
opt_id=16
cur.execute('SELECT * FROM quiz_opcoes WHERE id=?',(opt_id,))
o=cur.fetchone()
if not o:
    print('Opcao nao encontrada id=',opt_id)
else:
    print(dict(o))
conn.close()
