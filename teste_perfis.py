from flask import Flask, render_template
import database

app = Flask(__name__)

@app.route('/teste-perfis')
def teste_perfis():
    perfis = database.get_all_profiles()
    print("Perfis retornados:", perfis)
    
    # Simulando o que o dashboard faz
    perfil_visualizacao = 'admin'
    
    return render_template('teste_perfis.html', 
                         perfis_disponiveis=perfis,
                         perfil_visualizacao=perfil_visualizacao)

if __name__ == '__main__':
    app.run(debug=True, port=8001)
