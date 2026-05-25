import re

# HTML de teste
html_content = """<!DOCTYPE html>
<html lang="pt-BR">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>Análise de Risco</title>
<style>
body{
    font-family:Arial,Helvetica,sans-serif;
    background:#f4f6f9;
    margin:0;
    padding:10px;
    font-size:14px;
}
.container{
    max-width:650px;
    margin:0 auto;
    background:#fff;
    padding:16px 20px;
    border-radius:6px;
    box-shadow:0 2px 8px rgba(0,0,0,0.08);
}
</style>
</head>
<body>
<div class="container">
    <h1>Análise de Risco - Segurança no Trabalho</h1>
    
    <div class="scenario">
        Você está instalando um equipamento elétrico em uma área onde há movimentação de veículos próximos. O local está sinalizado, mas você percebe que um caminhão está se aproximando da área de trabalho.
    </div>

    <div class="question">
        Qual a melhor ação a tomar nesta situação?
    </div>

    <div class="options">
        As opções de resposta serão exibidas abaixo...
    </div>
</div>
</body>
</html>"""

# Extrair body
if '<body>' in html_content:
    body_content = html_content.split('<body>')[1].split('</body>')[0]
    
    # Remover tags style e conteúdo
    body_content = re.sub(r'<style[^>]*>.*?</style>', '', body_content, flags=re.DOTALL)
    
    print("Conteúdo limpo:")
    print(body_content)
else:
    print("Não encontrou body")
