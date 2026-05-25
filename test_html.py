from flask import Flask, render_template_string

app = Flask(__name__)

# Template de teste
template = '''
{% if pergunta.startswith('[HTML]') %}
    {{ pergunta[6:]|safe }}
{% else %}
    {{ pergunta }}
{% endif %}
'''

# Testar com a pergunta do banco
pergunta = '[HTML]<!DOCTYPE html><html><head><title>Teste</title></head><body><h1 style="color: red;">Título em HTML</h1></body></html>'

with app.app_context():
    resultado = render_template_string(template, pergunta=pergunta)
    print('Resultado renderizado:')
    print(resultado)
    print()
    print('Deveria mostrar HTML em vermelho:')
