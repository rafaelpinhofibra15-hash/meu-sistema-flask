import database

# Buscar a pergunta do quiz TESTE
conteudos = database.get_conteudos()
for c in conteudos:
    if c['titulo'] == 'TESTE':
        perguntas = database.get_quiz_perguntas(c['id'])
        if perguntas:
            pergunta = perguntas[0]
            html_original = pergunta['pergunta']
            
            print('HTML ORIGINAL COMPLETO:')
            print('=' * 80)
            print(repr(html_original))
            print('=' * 80)
            print()
            
            # Simular processamento do template
            if html_original.startswith('[HTML]'):
                html_content = html_original[6:]
                print('APÓS REMOVER [HTML]:')
                print('=' * 80)
                print(repr(html_content))
                print('=' * 80)
                print()
                
                # Verificar se tem body
                if '<body>' in html_content:
                    body_content = html_content.split('<body>')[1].split('</body>')[0]
                    print('CONTEÚDO DO BODY:')
                    print('=' * 80)
                    print(repr(body_content))
                    print('=' * 80)
                    print()
                else:
                    print('NÃO TEM BODY - USANDO HTML COMPLETO')
                    print('=' * 80)
                    print(repr(html_content))
                    print('=' * 80)
                    print()
                    
                    # Simular limpeza do template
                    clean_content = html_content.replace('<style>', '')
                    clean_content = clean_content.replace('</style>', '')
                    clean_content = clean_content.replace('<style type="text/css">', '')
                    clean_content = clean_content.replace('</style>', '')
                    clean_content = clean_content.replace('<style type=text/css>', '')
                    clean_content = clean_content.replace('</style>', '')
                    
                    print('APÓS LIMPEZA DO TEMPLATE:')
                    print('=' * 80)
                    print(repr(clean_content))
                    print('=' * 80)
                    print()
                    
                    # Verificar se ainda tem CSS
                    if '<style' in clean_content or '{' in clean_content:
                        print('⚠️  AINDA TEM CSS NO CONTEÚDO!')
                        print('Posições do <style>:', [i for i, char in enumerate(clean_content) if clean_content[i:i+6] == '<style'])
                        print('Posições de {:', [i for i, char in enumerate(clean_content) if char == '{'])
                    else:
                        print('✅ CSS REMOVIDO COM SUCESSO!')
        break
