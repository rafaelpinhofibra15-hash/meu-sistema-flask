import sqlite3

# Conectar ao banco
conn = sqlite3.connect('database.db')
cursor = conn.cursor()

# HTML com conteúdo real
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
h1{
    color:#1f3c88;
    font-size:18px;
    margin:0 0 12px 0;
    border-bottom:2px solid #1f3c88;
    padding-bottom:6px;
}
.scenario{
    background:#fff8e6;
    border-left:3px solid #f2b705;
    padding:8px 12px;
    margin-bottom:12px;
    border-radius:3px;
    font-size:13px;
    line-height:1.4;
}
.question{
    font-size:15px;
    font-weight:600;
    margin:12px 0 8px 0;
    color:#1f3c88;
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

# Adicionar [HTML] no início
pergunta_com_html = '[HTML]' + html_content

# Atualizar no banco
cursor.execute('UPDATE quiz_perguntas SET pergunta = ? WHERE id = 4', (pergunta_com_html,))
conn.commit()

print('Pergunta atualizada com [HTML] no banco!')
print('Agora o HTML deverá aparecer corretamente na visualização!')
conn.close()
