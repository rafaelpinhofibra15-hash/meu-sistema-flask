import sqlite3, os
from datetime import datetime
DB='database.db'
if not os.path.exists(DB):
    print('database.db not found')
    raise SystemExit(1)

conn=sqlite3.connect(DB)
conn.row_factory = sqlite3.Row
cur=conn.cursor()

login='RAFAEL'
cur.execute('SELECT * FROM users WHERE lower(login)=?', (login.lower(),))
user=cur.fetchone()
if not user:
    print('Usuario RAFAEL nao encontrado')
    conn.close()
    raise SystemExit(1)

uid=user['id']

cur.execute('''
    SELECT DISTINCT r.conteudo_id FROM conteudo_interacoes r
    WHERE r.usuario_id = ? AND r.tipo_acao = 'respondeu'
    AND r.conteudo_id NOT IN (
        SELECT conteudo_id FROM conteudo_interacoes WHERE usuario_id = ? AND tipo_acao = 'concluiu'
    )
''', (uid, uid))
rows = cur.fetchall()
conteudos = [r['conteudo_id'] for r in rows]
if not conteudos:
    print('Nenhum conteudo pendente para', login)
    conn.close()
    raise SystemExit(0)

inserted = 0
for cid in conteudos:
    cur.execute('''
        SELECT pergunta_id, opcao_id, resposta_dada FROM conteudo_interacoes
        WHERE usuario_id = ? AND conteudo_id = ? AND tipo_acao = 'respondeu'
        ORDER BY data_hora DESC LIMIT 1
    ''', (uid, cid))
    r = cur.fetchone()
    pergunta_id = r['pergunta_id'] if r else None
    opcao_id = r['opcao_id'] if r else None
    resposta = r['resposta_dada'] if r else None

    data_hora = datetime.now().isoformat()
    cur.execute('''
        INSERT INTO conteudo_interacoes (usuario_id, conteudo_id, tela_id, pergunta_id, tipo_acao, resposta_dada, opcao_id, data_hora)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
    ''', (uid, cid, None, pergunta_id, 'concluiu', resposta, opcao_id, data_hora))
    inserted += 1

conn.commit()
conn.close()
print('Marcados como concluido:', inserted)
