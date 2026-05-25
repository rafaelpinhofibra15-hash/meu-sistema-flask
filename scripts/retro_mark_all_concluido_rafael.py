import database

login = 'RAFAEL'
user = database.get_user_by_login(login)
if not user:
    print('Usuario nao encontrado:', login)
    raise SystemExit(1)

usuario_id = user['id']

conn = database.get_connection()
cur = conn.cursor()

# buscar conteudos com respondeu mas sem concluiu
cur.execute('''
    SELECT DISTINCT r.conteudo_id FROM conteudo_interacoes r
    WHERE r.usuario_id = ? AND r.tipo_acao = 'respondeu'
    AND r.conteudo_id NOT IN (
        SELECT conteudo_id FROM conteudo_interacoes WHERE usuario_id = ? AND tipo_acao = 'concluiu'
    )
''', (usuario_id, usuario_id))

rows = cur.fetchall()
conteudos = [r['conteudo_id'] for r in rows]
if not conteudos:
    print('Nenhum conteudo pendente para', login)
    conn.close()
    raise SystemExit(0)

inserted = 0
for cid in conteudos:
    # pegar ultimo respondeu
    cur.execute('''
        SELECT pergunta_id, opcao_id, resposta_dada FROM conteudo_interacoes
        WHERE usuario_id = ? AND conteudo_id = ? AND tipo_acao = 'respondeu'
        ORDER BY data_hora DESC LIMIT 1
    ''', (usuario_id, cid))
    r = cur.fetchone()
    pergunta_id = r['pergunta_id'] if r else None
    opcao_id = r['opcao_id'] if r else None
    resposta = r['resposta_dada'] if r else None

    database.registrar_interacao(
        usuario_id=usuario_id,
        conteudo_id=cid,
        pergunta_id=pergunta_id,
        tipo_acao='concluiu',
        resposta_dada=resposta,
        opcao_id=opcao_id
    )
    inserted += 1

conn.close()
print('Marcados como concluido:', inserted)
