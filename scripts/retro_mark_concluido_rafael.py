import database

login = 'RAFAEL'
conteudo_id = 27

user = database.get_user_by_login(login)
if not user:
    print('Usuario não encontrado:', login)
    raise SystemExit(1)

usuario_id = user['id']

if database.usuario_viu_conteudo(usuario_id, conteudo_id):
    print('Usuario ja possui registro de conclusao para conteudo', conteudo_id)
    raise SystemExit(0)

# Buscar a ultima resposta dada para preencher pergunta/opcao/resposta na conclusao
conn = database.get_connection()
cur = conn.cursor()
cur.execute('''
    SELECT pergunta_id, opcao_id, resposta_dada FROM conteudo_interacoes
    WHERE usuario_id = ? AND conteudo_id = ? AND tipo_acao = 'respondeu'
    ORDER BY data_hora DESC LIMIT 1
''', (usuario_id, conteudo_id))
row = cur.fetchone()
conn.close()

pergunta_id = row['pergunta_id'] if row else None
opcao_id = row['opcao_id'] if row else None
resposta = row['resposta_dada'] if row else None

interacao_id = database.registrar_interacao(
    usuario_id=usuario_id,
    conteudo_id=conteudo_id,
    pergunta_id=pergunta_id,
    tipo_acao='concluiu',
    resposta_dada=resposta,
    opcao_id=opcao_id
)

print('Inserido concluiu id=', interacao_id)
