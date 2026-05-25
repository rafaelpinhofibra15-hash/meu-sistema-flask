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
    print(f'Pergunta começa com [HTML]: {pergunta.startswith("[HTML]")}')
    
    # Simular a lógica do template
    pergunta_texto = pergunta[6:] if pergunta.startswith('[HTML]') else pergunta
    is_html = pergunta.startswith('[HTML]')
    
    print(f'is_html (deveria ser True): {is_html}')
    print(f'pergunta_texto (primeiros 50 chars): {pergunta_texto[:50]}...')
    print()
    print('HTML do checkbox (deveria ter checked):')
    print(f'<input class="form-check-input" type="checkbox" name="pergunta_html[]" value="1" id="pergunta_html_0" {"checked" if is_html else ""}>')
else:
    print('Nenhuma pergunta encontrada')

conn.close()
