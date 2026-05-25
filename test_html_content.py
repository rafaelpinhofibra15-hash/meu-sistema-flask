from flask import Flask, render_template_string

app = Flask(__name__)

# Template de teste
template = '''
{% if pergunta.startswith('[HTML]') %}
    {% set html_content = pergunta[6:] %}
    {% if '<body>' in html_content %}
        {% set body_content = html_content.split('<body>')[1].split('</body>')[0] %}
        {{ body_content|safe }}
    {% else %}
        {{ html_content|safe }}
    {% endif %}
{% else %}
    {{ pergunta }}
{% endif %}
'''

# HTML com conteúdo real
html_com_conteudo = '[HTML]<!DOCTYPE html><html lang="pt-BR"><head><meta charset="UTF-8"><title>Teste</title><style>body{font-family:Arial,sans-serif;background:#f4f6f9;padding:20px;}.container{max-width:650px;margin:0 auto;background:#fff;padding:20px;border-radius:6px;box-shadow:0 2px 8px rgba(0,0,0,0.08);}h1{color:#1f3c88;font-size:18px;margin:0 0 12px 0;border-bottom:2px solid #1f3c88;padding-bottom:6px;}.scenario{background:#fff8e6;border-left:3px solid #f2b705;padding:8px 12px;margin-bottom:12px;border-radius:3px;font-size:13px;line-height:1.4;}.question{font-size:15px;font-weight:600;margin:12px 0 8px 0;color:#1f3c88;}</style></head><body><div class="container"><h1>Análise de Risco - Segurança no Trabalho</h1><div class="scenario">Você está instalando um equipamento elétrico em uma área onde há movimentação de veículos próximos. O local está sinalizado, mas você percebe que um caminhão está se aproximando da área de trabalho.</div><div class="question">Qual a melhor ação a tomar nesta situação?</div><div class="options">As opções serão exibidas abaixo...</div><div class="footer">Esta é uma pergunta sobre segurança no trabalho.</div></div></body></html>'

with app.app_context():
    resultado = render_template_string(template, pergunta=html_com_conteudo)
    print('Resultado renderizado:')
    print(resultado)
    print()
    print('Deveria mostrar conteúdo formatado com título, cenário e pergunta!')
