import sqlite3
import os
DB='database.db'
if not os.path.exists(DB):
    print('database.db not found')
    raise SystemExit(1)

conn=sqlite3.connect(DB)
conn.row_factory=sqlite3.Row
cur=conn.cursor()

login='RAFAEL'
cur.execute("SELECT * FROM users WHERE lower(login)=?", (login.lower(),))
user=cur.fetchone()
if not user:
    print('Usuario RAFAEL nao encontrado')
    raise SystemExit(0)

uid=user['id']
print(f"Usuario: {user['nome_completo']} (id={uid}, login={user['login']}, perfil={user['perfil']})")

print('\nQuizzes cadastrados (ativos):')
cur.execute("SELECT id,titulo,regra_exibicao,intervalo_acessos,intervalo_dias FROM conteudos WHERE tipo='quiz' AND ativo=1 ORDER BY id")
for r in cur.fetchall():
    print(f" - id={r['id']} titulo={r['titulo']!r} regra={r['regra_exibicao']} intervalo_acessos={r['intervalo_acessos']} intervalo_dias={r['intervalo_dias']}")

print('\nInteracoes do usuario (ultimas 50):')
cur.execute('''SELECT ci.*, c.titulo as conteudo_titulo FROM conteudo_interacoes ci JOIN conteudos c ON ci.conteudo_id=c.id WHERE ci.usuario_id=? ORDER BY ci.data_hora DESC LIMIT 50''',(uid,))
rows=cur.fetchall()
if not rows:
    print(' Nenhuma interacao encontrada para o usuario')
else:
    for r in rows:
        print(f" - [{r['data_hora']}] conteudo_id={r['conteudo_id']} ({r['conteudo_titulo']}) tipo_acao={r['tipo_acao']} pergunta_id={r['pergunta_id']} opcao_id={r['opcao_id']} resposta={r['resposta_dada']}")

# Mostrar se existe registro de usuario_conteudo_acesso (usuario_acessos)
cur.execute('SELECT COUNT(*) as c FROM usuario_acessos WHERE usuario_id=?',(uid,))
print(f"\nTotal de acessos registrados: {cur.fetchone()['c']}")

conn.close()
print('\nFim do debug')
