import sqlite3

# Conectar ao banco
conn = sqlite3.connect('database.db')
cursor = conn.cursor()

# Buscar a pergunta mais recente
cursor.execute('SELECT id, pergunta FROM quiz_perguntas ORDER BY id DESC LIMIT 1')
result = cursor.fetchone()

if result:
    pergunta_id, pergunta = result
    print(f'ID da pergunta: {pergunta_id}')
    print(f'Começa com [HTML]: {pergunta.startswith("[HTML]")}')
    print()
    print('Primeiros 100 caracteres:')
    print(repr(pergunta[:100]))
    print()
    if pergunta.startswith('[HTML]'):
        html_content = pergunta[6:]
        print('Conteúdo HTML (primeiros 100 caracteres):')
        print(repr(html_content[:100]))
        print()
        if '<body>' in html_content:
            body_content = html_content.split('<body>')[1].split('</body>')[0]
            print('Conteúdo do body (primeiros 100 caracteres):')
            print(repr(body_content[:100]))
            print()
            print('Conteúdo do body completo:')
            print(body_content)
        else:
            print('Não encontrou <body> no HTML')
else:
    print('Nenhuma pergunta encontrada')

conn.close()
