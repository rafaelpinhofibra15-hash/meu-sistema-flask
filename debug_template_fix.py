import database

# Buscar a pergunta do quiz TESTE
conteudos = database.get_conteudos()
for c in conteudos:
    if c['titulo'] == 'TESTE':
        perguntas = database.get_quiz_perguntas(c['id'])
        if perguntas:
            pergunta = perguntas[0]
            html_content = pergunta['pergunta'][6:]  # Remove [HTML]
            
            print('HTML original (primeiros 200 chars):')
            print(repr(html_content[:200]))
            print()
            
            # Simular exatamente o que o template faz
            if '<body>' in html_content:
                print('Usando BODY')
                body_content = html_content.split('<body>')[1].split('</body>')[0]
                clean_content = body_content.replace('<style>', '').replace('</style>', '')
                clean_content = clean_content.replace('<style type="text/css">', '').replace('</style>', '')
                clean_content = clean_content.replace('<style type=text/css>', '').replace('</style>', '')
                clean_content = clean_content.replace('<style', '').replace('</style>', '')
            else:
                print('Sem BODY - usando HTML completo')
                clean_content = html_content.replace('<style>', '').replace('</style>', '')
                clean_content = clean_content.replace('<style type="text/css">', '').replace('</style>', '')
                clean_content = clean_content.replace('<style type=text/css>', '').replace('</style>', '')
                clean_content = clean_content.replace('<style', '').replace('</style>', '')
            
            print('Resultado após limpeza (primeiros 200 chars):')
            print(repr(clean_content[:200]))
            print()
            
            # Verificar se ainda tem CSS
            if '{' in clean_content:
                print('⚠️  AINDA TEM CSS!')
                # Encontrar primeira ocorrência de CSS
                first_brace = clean_content.find('{')
                if first_brace > 0:
                    start_context = max(0, first_brace - 50)
                    end_context = min(len(clean_content), first_brace + 100)
                    print('Contexto da primeira chave:')
                    print(repr(clean_content[start_context:end_context]))
            else:
                print('✅ CSS REMOVIDO!')
        break
