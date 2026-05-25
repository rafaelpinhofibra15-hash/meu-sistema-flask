import database

# Buscar a pergunta do quiz TESTE
conteudos = database.get_conteudos()
for c in conteudos:
    if c['titulo'] == 'TESTE':
        perguntas = database.get_quiz_perguntas(c['id'])
        if perguntas:
            pergunta = perguntas[0]
            print('HTML original no banco:')
            print('=' * 50)
            print(pergunta['pergunta'])
            print('=' * 50)
            
            # Verificar se começa com [HTML]
            if pergunta['pergunta'].startswith('[HTML]'):
                html_content = pergunta['pergunta'][6:]
                print('\nHTML após remover [HTML]:')
                print('=' * 50)
                print(html_content)
                print('=' * 50)
                
                # Verificar se tem body
                if '<body>' in html_content:
                    body_content = html_content.split('<body>')[1].split('</body>')[0]
                    print('\nConteúdo do BODY:')
                    print('=' * 50)
                    print(body_content)
                    print('=' * 50)
        break
