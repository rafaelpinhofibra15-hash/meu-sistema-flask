from flask import Flask, render_template, request, redirect, session, url_for, flash, send_file, send_from_directory, jsonify
from functools import wraps
from datetime import datetime
from io import BytesIO
from openpyxl import Workbook, load_workbook
import database
import os
from werkzeug.utils import secure_filename

# Pasta base para uploads de PDF
PDF_UPLOAD_ROOT = os.path.join(os.path.dirname(__file__), 'uploads', 'files')
os.makedirs(PDF_UPLOAD_ROOT, exist_ok=True)

# Pasta base para uploads de imagens
UPLOAD_ROOT = os.path.join(os.path.dirname(__file__), 'static', 'uploads')
os.makedirs(UPLOAD_ROOT, exist_ok=True)

# extensões permitidas para upload
ALLOWED_UPLOAD_EXTS = {'.pdf', '.txt', '.docx', '.pptx', '.xlsx', '.xls', '.zip', '.war', '.html'}
ALLOWED_IMAGE_EXTS = {'.png', '.jpg', '.jpeg', '.gif', '.webp'}
ALLOWED_VIDEO_EXTS = {'.mp4', '.avi', '.mov', '.wmv', '.flv', '.webm'}

import logging

app = Flask(__name__)
app.secret_key = 'sua_chave_secreta_aqui_2024'

# Registrar filtros de formatação de data/hora brasileira
app.jinja_env.filters['format_date_br'] = database.format_date_br
app.jinja_env.filters['format_datetime_br'] = database.format_datetime_br

# Registrar filtro para converter quebras de linha em <br>
def nl2br(text):
    """Converte quebras de linha em tags <br>."""
    if text is None:
        return ''
    import re
    from markupsafe import Markup
    # Escapa o texto primeiro para segurança e depois substitui as quebras de linha
    escaped_text = Markup.escape(text)
    return Markup(re.sub(r'\r?\n', '<br>', escaped_text))

app.jinja_env.filters['nl2br'] = nl2br

# Garantir que os logs de nível INFO sejam exibidos no console durante o desenvolvimento
logging.basicConfig(level=logging.INFO)
app.logger.setLevel(logging.INFO)

# Inicializar banco de dados
database.init_db()


def parse_link_dates(form_data):
    """Extrai os campos de data individuais dos links enviados pelo formulário."""
    link_dates = {}
    for key, value in form_data.items():
        if not key.startswith('link_date_'):
            continue
        try:
            link_id = int(key.split('_')[-1])
        except ValueError:
            continue

        value = (value or '').strip()
        if value:
            link_dates[link_id] = value
    return link_dates

# ===== DECORADORES =====

def login_required(f):
    """Decorador para verificar se o usuário está logado."""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session:
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated_function

def instrutor_required(f):
    """Decorador para verificar se o usuário é instrutor ou instrutor técnico."""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session:
            return redirect(url_for('login'))
        user = database.get_user_by_id(session['user_id'])
        if not user or user['perfil'] not in ('instrutor', 'INSTRUTORES TÉCNICOS', 'admin'):
            return redirect(url_for('dashboard'))
        return f(*args, **kwargs)
    return decorated_function

def admin_required(f):
    """Decorador para verificar se o usuário é admin."""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session:
            return redirect(url_for('login'))
        user = database.get_user_by_id(session['user_id'])
        if not user or user['perfil'] != 'admin':
            return redirect(url_for('dashboard'))
        return f(*args, **kwargs)
    return decorated_function

# ===== ROTAS DE AUTENTICAÇÃO =====

@app.route('/')
def index():
    """Redireciona para login ou dashboard."""
    if 'user_id' in session:
        return redirect(url_for('dashboard'))
    return redirect(url_for('login'))

@app.route('/login', methods=['GET', 'POST'])
def login():
    """Tela de login."""
    if request.method == 'POST':
        login_input = request.form.get('login')
        senha_input = request.form.get('senha')
        
        # Buscar usuário
        user = database.get_user_by_login(login_input)
        
        if user and database.verify_password(senha_input, user['senha']):
            # Login bem-sucedido
            session['user_id'] = user['id']
            session['nome_completo'] = user['nome_completo']
            session['perfil'] = user['perfil']
            
            # Verificar se há conteúdos pendentes para exibir
            conteudos_pendentes = database.get_conteudos_para_exibir(user['id'])
            if conteudos_pendentes:
                # Registrar o acesso e redirecionar para exibição de conteúdos
                database.registrar_acesso_usuario(user['id'])
                return redirect(url_for('exibir_conteudos'))
            
            return redirect(url_for('dashboard'))
        else:
            error = 'Login ou senha incorretos!'
            # Buscar link com título 'SISTEMA DE CONSULTA' para atalho
            sistema_link = None
            try:
                sistema = database.get_link_by_title('SISTEMA DE CONSULTA')
                if sistema:
                    sistema_link = sistema.get('url')
            except Exception:
                sistema_link = None

            return render_template('login.html', error=error, sistema_consulta_url=sistema_link)
    # Ao renderizar a tela de login por GET também incluímos o URL do sistema de consulta
    sistema_link = None
    try:
        sistema = database.get_link_by_title('SISTEMA DE CONSULTA')
        if sistema:
            sistema_link = sistema.get('url')
    except Exception:
        sistema_link = None

    return render_template('login.html', sistema_consulta_url=sistema_link)

@app.route('/logout')
def logout():
    """Faz logout do usuário."""
    session.clear()
    return redirect(url_for('login'))

# ===== ROTAS PRINCIPAIS =====

@app.route('/update_profile', methods=['POST'])
@login_required
def update_profile():
    """Atualiza o perfil de visualização do usuário."""
    try:
        print(f"DEBUG - /update_profile chamado")
        print(f"DEBUG - Session user_id: {session.get('user_id')}")
        
        user = database.get_user_by_id(session['user_id'])
        if not user:
            print("DEBUG - Usuário não encontrado")
            return jsonify({'success': False, 'message': 'Usuário não encontrado'}), 404

        print(f"DEBUG - Usuário encontrado: {user['login']}, perfil: {user['perfil']}")

        # Apenas instrutores, instrutores técnicos ou admins podem mudar o perfil de visualização
        if user['perfil'] not in ('instrutor', 'INSTRUTORES TÉCNICOS', 'admin'):
            print(f"DEBUG - Usuário não tem permissão: {user['perfil']}")
            return jsonify({
                'success': False,
                'message': 'Apenas instrutores, instrutores técnicos ou administradores podem alterar o perfil de visualização'
            }), 403

        novo_perfil = request.form.get('perfil')
        print(f"DEBUG - Form data: {dict(request.form)}")
        print(f"DEBUG - Novo perfil: '{novo_perfil}'")
        
        if not novo_perfil:
            print("DEBUG - Perfil não informado")
            return jsonify({'success': False, 'message': 'Perfil não informado'}), 400

        # Verifica se o perfil existe (agora permite admin também)
        perfis_disponiveis = database.get_all_profiles()
        print(f"DEBUG - Perfis disponíveis: {perfis_disponiveis}")
        perfis_slugs = [p['slug'] for p in perfis_disponiveis]
        if novo_perfil not in perfis_slugs:
            print(f"DEBUG - Perfil inválido: '{novo_perfil}' não está em {perfis_slugs}")
            return jsonify({'success': False, 'message': 'Perfil inválido'}), 400
            
        # Atualiza apenas o perfil de visualização na sessão
        session['perfil_visualizacao'] = novo_perfil
        app.logger.info(f"perfil_visualizacao definido em sessão: {session.get('perfil_visualizacao')}")

        return jsonify({
            'success': True, 
            'message': 'Perfil de visualização atualizado com sucesso',
            'novo_perfil': novo_perfil
        })
        
    except Exception as e:
        import traceback
        app.logger.error(f'Erro ao atualizar perfil: {str(e)}\n{traceback.format_exc()}')
        return jsonify({
            'success': False, 
            'message': f'Erro interno ao atualizar perfil: {str(e)}',
            'error_type': str(type(e).__name__)
        }), 500

@app.route('/dashboard')
@login_required
def dashboard():
    """Dashboard do usuário logado."""
    user = database.get_user_by_id(session['user_id'])
    if not user:
        session.clear()
        return redirect(url_for('login'))

    print(f"DEBUG - Dashboard user: {user['login']}, perfil: '{user['perfil']}'")
    print(f"DEBUG - Perfil está na lista de permitidos: {user['perfil'] in ('instrutor', 'INSTRUTORES TÉCNICOS', 'admin')}")

    # Se for um instrutor, instrutor técnico ou admin, permite visualizar como outros perfis
    if user['perfil'] in ('instrutor', 'INSTRUTORES TÉCNICOS', 'admin'):
        # Se não tiver um perfil de visualização definido, usa o perfil real
        perfil_visualizacao = session.get('perfil_visualizacao')
        if not perfil_visualizacao:
            perfil_visualizacao = user['perfil']
            session['perfil_visualizacao'] = perfil_visualizacao
    else:
        # Usuários não-instrutores sempre usam seu perfil real
        perfil_visualizacao = user['perfil']
        session.pop('perfil_visualizacao', None)  # Remove perfil de visualização se existir

    # Obter todos os perfis disponíveis para o seletor (incluindo instrutor e admin)
    perfis_disponiveis = [p for p in database.get_all_profiles()]
    print(f"DEBUG - Perfis disponíveis: {perfis_disponiveis[:2]}... (total: {len(perfis_disponiveis)})")
    print(f"DEBUG - Perfil de visualização: {perfil_visualizacao}")
    
    # Usa o perfil de visualização para buscar os links, mas mantém o perfil real para lógica de negócio
    links = database.get_links_by_perfil(perfil_visualizacao)
    links_disponiveis = True
    
    print(f"DEBUG - Links carregados para perfil '{perfil_visualizacao}': {len(links)} links")

    links_futuros = []
    if links_disponiveis:
        disponibilidade_links = database.get_user_link_availability(user['id'])
        links_filtrados = []
        # Não aplicar o filtro de visibilidade por turma para usuários admin,
        # para que administradores vejam todos os links independentemente do
        # controle de visibilidade configurado para cada turma.
        if user['perfil'] == 'admin':
            turma_visibility = {}
        else:
            turma_visibility = database.get_turma_link_visibility(user['turma']) if user['turma'] else {}

        for link in links:
            ativo_para_turma = turma_visibility.get(link['id'])
            if ativo_para_turma is not None and not ativo_para_turma:
                continue
            data_link = disponibilidade_links.get(link['id'])
            if data_link:
                try:
                    data_link_obj = datetime.strptime(data_link, '%Y-%m-%d').date()
                    if data_link_obj > datetime.now().date():
                        links_futuros.append({
                            'titulo': link['titulo'],
                            'url': link['url'],
                            'data_formatada': data_link_obj.strftime('%d/%m/%Y')
                        })
                        continue
                except ValueError:
                    # Se inválido, trata como disponível
                    pass
            links_filtrados.append(link)

        links = links_filtrados
        if not links:
            links_disponiveis = False

    # Adiciona o perfil_visualizacao ao contexto do template
    # Buscar link com título 'SISTEMA DE CONSULTA' para atalho no cabeçalho
    sistema_link = None
    try:
        sistema = database.get_link_by_title('SISTEMA DE CONSULTA')
        if sistema:
            sistema_link = sistema.get('url')
    except Exception:
        sistema_link = None

    # Contar dúvidas/reclamações não respondidas
    duvidas_nao_respondidas = database.count_duvidas_nao_respondidas()

    # Obter informações SAP do usuário
    user_sap = database.get_user_sap_info(user['id'])

    # Contar quizzes disponíveis e pendentes para o usuário
    try:
        todos_quizzes = database.get_conteudos(ativo=1, tipo='quiz')
        quizzes_available = 0
        quizzes_pending = 0
        for c in todos_quizzes:
            if database.check_conteudo_permissao(c['id'], user['perfil'], user.get('turma')):
                quizzes_available += 1
                if not database.usuario_viu_conteudo(user['id'], c['id']):
                    quizzes_pending += 1
    except Exception:
        quizzes_available = 0
        quizzes_pending = 0

    return render_template('dashboard.html', 
                         user=user, 
                         links=links,
                         perfis_disponiveis=perfis_disponiveis,
                         links_disponiveis=links_disponiveis,
                         links_futuros=links_futuros,
                         perfil_visualizacao=perfil_visualizacao,
                         sistema_consulta_url=sistema_link,
                         duvidas_nao_respondidas=duvidas_nao_respondidas,
                         user_sap=user_sap,
                         quizzes_available_count=quizzes_available,
                         quizzes_pending_count=quizzes_pending)

# ===== ROTAS ADMINISTRATIVAS =====

@app.route('/admin')
@admin_required
def admin():
    """Página de administração."""
    users = database.get_all_users()
    links = database.get_all_links()
    turmas = database.get_turmas()
    links_por_perfil = database.get_links_grouped_by_perfil()
    user_link_availability = database.get_all_user_link_availability()
    profiles = database.get_all_profiles()
    # Criar mapa de display names para perfis (agora já temos os nomes)
    profiles_map = {}
    for profile_obj in profiles:
        profiles_map[profile_obj['slug']] = profile_obj['nome']
    
    # listar pastas de PDFs para preencher o seletor de arquivos no formulário de criação de links
    pdf_folders = []
    for name in sorted(os.listdir(PDF_UPLOAD_ROOT)):
        path = os.path.join(PDF_UPLOAD_ROOT, name)
        if os.path.isdir(path):
            files = [f for f in sorted(os.listdir(path)) if os.path.splitext(f)[1].lower() in ALLOWED_UPLOAD_EXTS]
            pdf_folders.append({'name': name, 'files': files})

    # Contar dúvidas/reclamações não respondidas
    duvidas_nao_respondidas = database.count_duvidas_nao_respondidas()

    # Obter dados SAP para todos os usuários
    users_sap = {}
    for user in users:
        users_sap[user['id']] = database.get_user_sap_info(user['id'])

    return render_template('admin.html', users=users, links=links, turmas=turmas,
                           links_por_perfil=links_por_perfil,
                           user_link_availability=user_link_availability,
                           profiles=profiles,
                           profiles_map=profiles_map,
                           pdf_folders=pdf_folders,
                           duvidas_nao_respondidas=duvidas_nao_respondidas,
                           users_sap=users_sap)


@app.route('/admin/pdfs')
@admin_required
def admin_pdfs():
    """Lista pastas e arquivos PDF e fornece interface para upload/organização."""
    # listar pastas
    folders = []
    for name in sorted(os.listdir(PDF_UPLOAD_ROOT)):
        path = os.path.join(PDF_UPLOAD_ROOT, name)
        if os.path.isdir(path):
            files = [f for f in sorted(os.listdir(path)) if os.path.splitext(f)[1].lower() in ALLOWED_UPLOAD_EXTS]
            folders.append({'name': name, 'files': files})

    return render_template('admin_pdfs.html', folders=folders)


@app.route('/admin/pdfs/create_folder', methods=['POST'])
@admin_required
def create_pdf_folder():
    folder = (request.form.get('folder_name') or '').strip()
    if not folder:
        flash('❌ Informe o nome da pasta.', 'error')
        return redirect(url_for('admin_pdfs'))
    safe = secure_filename(folder)
    if not safe:
        flash('❌ Nome inválido para pasta.', 'error')
        return redirect(url_for('admin_pdfs'))
    path = os.path.join(PDF_UPLOAD_ROOT, safe)
    try:
        os.makedirs(path, exist_ok=True)
        flash(f'✅ Pasta "{safe}" criada.', 'success')
    except Exception as e:
        flash(f'❌ Erro ao criar pasta: {e}', 'error')
    return redirect(url_for('admin_pdfs'))


@app.route('/admin/pdfs/upload', methods=['POST'])
@admin_required
def upload_pdf():
    folder = (request.form.get('folder') or '').strip()
    file = request.files.get('pdf_file')
    if not folder:
        flash('❌ Selecione uma pasta.', 'error')
        return redirect(url_for('admin_pdfs'))
    if not file or not file.filename:
        flash('❌ Selecione um arquivo para upload.', 'error')
        return redirect(url_for('admin_pdfs'))

    filename = secure_filename(file.filename)
    ext = os.path.splitext(filename)[1].lower()
    if ext not in ALLOWED_UPLOAD_EXTS:
        flash(f'❌ Extensão não permitida. Tipos permitidos: {", ".join(sorted(ALLOWED_UPLOAD_EXTS))}', 'error')
        return redirect(url_for('admin_pdfs'))

    dest_folder = os.path.join(PDF_UPLOAD_ROOT, secure_filename(folder))
    os.makedirs(dest_folder, exist_ok=True)
    dest_path = os.path.join(dest_folder, filename)
    try:
        file.save(dest_path)
        flash(f'✅ Arquivo "{filename}" enviado para "{folder}".', 'success')
    except Exception as e:
        flash(f'❌ Erro ao salvar arquivo: {e}', 'error')
    return redirect(url_for('admin_pdfs'))


@app.route('/admin/pdfs/download/<folder>/<filename>')
@login_required
def download_pdf(folder, filename):
    folder_safe = secure_filename(folder)
    filename_safe = secure_filename(filename)
    dirpath = os.path.join(PDF_UPLOAD_ROOT, folder_safe)
    return send_from_directory(dirpath, filename_safe, as_attachment=True)


@app.route('/admin/pdfs/delete_file', methods=['POST'])
@admin_required
def delete_pdf_file():
    folder = (request.form.get('folder') or '').strip()
    filename = (request.form.get('filename') or '').strip()
    if not folder or not filename:
        flash('❌ Dados inválidos para exclusão.', 'error')
        return redirect(url_for('admin_pdfs'))
    path = os.path.join(PDF_UPLOAD_ROOT, secure_filename(folder), secure_filename(filename))
    try:
        if os.path.exists(path):
            os.remove(path)
            flash('✅ Arquivo removido.', 'success')
        else:
            flash('ℹ️ Arquivo não encontrado.', 'info')
    except Exception as e:
        flash(f'❌ Erro ao remover arquivo: {e}', 'error')
    return redirect(url_for('admin_pdfs'))


@app.route('/admin/pdfs/delete_folder', methods=['POST'])
@admin_required
def delete_pdf_folder():
    folder = (request.form.get('folder') or '').strip()
    if not folder:
        flash('❌ Informe a pasta para remover.', 'error')
        return redirect(url_for('admin_pdfs'))
    path = os.path.join(PDF_UPLOAD_ROOT, secure_filename(folder))
    try:
        if os.path.isdir(path):
            # only remove if empty
            if not os.listdir(path):
                os.rmdir(path)
                flash('✅ Pasta removida.', 'success')
            else:
                flash('❌ A pasta não está vazia. Remova os arquivos antes.', 'error')
        else:
            flash('ℹ️ Pasta não encontrada.', 'info')
    except Exception as e:
        flash(f'❌ Erro ao remover pasta: {e}', 'error')
    return redirect(url_for('admin_pdfs'))

@app.route('/admin/download_user_template')
@admin_required
def download_user_template():
    """Disponibiliza um modelo de planilha para importação de usuários."""
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = 'Usuários'
    sheet.append(['Nome Completo', 'Login', 'Senha', 'Perfil', 'Turma'])
    sheet.append(['Maria Souza', 'maria.souza', 'Senha123', 'tecnico', 'T1'])
    sheet.append(['João Lima', 'joao.lima', 'Senha456', 'instrutor', 'T2'])

    output = BytesIO()
    workbook.save(output)
    output.seek(0)
    return send_file(output,
                     as_attachment=True,
                     download_name='modelo_importacao_usuarios.xlsx',
                     mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')

@app.route('/admin/import_users', methods=['POST'])
@admin_required
def import_users_from_excel():
    """Importa usuários a partir de uma planilha Excel (.xlsx)."""
    file = request.files.get('excel_file')
    if not file or not file.filename:
        flash('❌ Selecione um arquivo .xlsx para importação.', 'error')
        return redirect(url_for('admin'))

    if not file.filename.lower().endswith('.xlsx'):
        flash('❌ Formato inválido. Utilize arquivos .xlsx.', 'error')
        return redirect(url_for('admin'))

    try:
        file.stream.seek(0)
        workbook = load_workbook(file, data_only=True)
        sheet = workbook.active
    except Exception as exc:
        flash(f'❌ Não foi possível ler a planilha: {exc}', 'error')
        return redirect(url_for('admin'))

    header_row = next(sheet.iter_rows(min_row=1, max_row=1, values_only=True), None)
    if not header_row:
        flash('❌ A planilha parece estar vazia ou sem cabeçalhos.', 'error')
        return redirect(url_for('admin'))

    expected_headers = ['nome completo', 'login', 'senha', 'perfil', 'turma']
    header_map = {}
    for idx, header in enumerate(header_row):
        if header is None:
            continue
        header_map[str(header).strip().lower()] = idx

    missing_headers = [h for h in expected_headers if h not in header_map]
    if missing_headers:
        flash('❌ Cabeçalhos obrigatórios ausentes: ' + ', '.join(missing_headers), 'error')
        return redirect(url_for('admin'))

    profiles = database.get_all_profiles()
    profile_lookup = {}
    # Como get_all_profiles agora retorna objetos, criar mapa com slug e nome
    for profile_obj in profiles:
        profile_lookup[profile_obj['slug'].strip().lower()] = profile_obj['slug']
        profile_lookup[profile_obj['nome'].strip().lower()] = profile_obj['slug']

    created_profiles = []

    def get_value(row, header_key):
        idx = header_map[header_key]
        if idx >= len(row):
            return ''
        value = row[idx]
        return str(value).strip() if value is not None else ''

    created = 0
    errors = []
    for row_index, row in enumerate(sheet.iter_rows(min_row=2, values_only=True), start=2):
        if not row or all((cell is None or str(cell).strip() == '') for cell in row):
            continue

        nome = get_value(row, 'nome completo')
        login = get_value(row, 'login')
        senha = get_value(row, 'senha')
        perfil_raw = get_value(row, 'perfil')
        turma = get_value(row, 'turma')

        if not all([nome, login, senha, perfil_raw, turma]):
            errors.append(f'L{row_index}: campos obrigatórios ausentes.')
            continue

        perfil_key = perfil_raw.lower()
        perfil_slug = profile_lookup.get(perfil_key)
        if not perfil_slug:
            errors.append(f'L{row_index}: Perfil "{perfil_raw}" não encontrado. Por favor, cadastre o perfil antes de importar usuários.')
            continue

        new_user_id = database.create_user(nome, login, senha, perfil_slug, turma, None)
        if not new_user_id:
            errors.append(f'L{row_index}: login "{login}" já existe.')
            continue

        created += 1

    if created:
        flash(f'✅ {created} usuário(s) importado(s) com sucesso!', 'success')

    if errors:
        preview = ' | '.join(errors[:5])
        if len(errors) > 5:
            preview += f' ... (+{len(errors) - 5} erro(s))'
        flash('⚠️ Alguns registros não foram importados: ' + preview, 'warning')
    elif not created:
        flash('ℹ️ Nenhum usuário válido foi encontrado na planilha.', 'info')

    return redirect(url_for('admin'))

@app.route('/admin/links/bulk-update', methods=['GET', 'POST'])
@admin_required
def bulk_update_links():
    """Tela dedicada para atualizar a URL de todos os links com o mesmo título."""
    search_term = (request.args.get('q') or '').strip()

    if request.method == 'POST':
        titulo = request.form.get('titulo')
        nova_url = request.form.get('nova_url')

        if not titulo or not nova_url:
            flash('❌ Informe o título e a nova URL.', 'error')
        else:
            updated = database.update_links_url_by_title(titulo, nova_url)
            if updated:
                flash(f'✅ {updated} link(s) com o título "{titulo}" foram atualizados.', 'success')
            else:
                flash('ℹ️ Nenhum link foi encontrado com o título informado.', 'info')
        return redirect(url_for('bulk_update_links', q=titulo))

    titles = database.get_link_titles_with_stats(search_term or None)
    return render_template('link_bulk_update.html', titles=titles, search_term=search_term)

@app.route('/instrutor')
@instrutor_required
def instrutor():
    """Painel do instrutor para ativar/desativar links por turma."""
    try:
        # Debug para verificar usuário
        user = database.get_user_by_id(session['user_id'])
        print(f"DEBUG - Instrutor route - User: {user['login']}, Perfil: '{user['perfil']}'")
        
        turmas = database.get_turmas()
        print(f"DEBUG - Turmas carregadas: {len(turmas)}")
        
        links = database.get_all_links()
        print(f"DEBUG - Links carregados: {len(links)}")
        
        visibility = database.get_all_turma_link_visibility()
        print(f"DEBUG - Visibility carregado: {len(visibility)}")
        
        selected_turma = request.args.get('turma') or (turmas[0] if turmas else None)
        print(f"DEBUG - Turma selecionada: {selected_turma}")
        
        turma_visibility = visibility.get(selected_turma, {}) if selected_turma else {}

        allowed_profiles = database.get_profiles_for_turma(selected_turma)
        filtered_links = []
        for link in links:
            if not selected_turma or not allowed_profiles or link['perfil'] in allowed_profiles:
                filtered_links.append(link)

        active_links = []
        if selected_turma:
            for link in filtered_links:
                is_active = turma_visibility.get(link['id'], 1)
                if is_active:
                    active_links.append(link)

        print(f"DEBUG - Renderizando template com {len(filtered_links)} links filtrados")
        return render_template('instrutor.html', turmas=turmas, links=filtered_links,
                               selected_turma=selected_turma,
                               turma_visibility=turma_visibility,
                               active_links=active_links)
    
    except Exception as e:
        print(f"DEBUG - Erro na rota instrutor: {e}")
        import traceback
        traceback.print_exc()
        flash(f'❌ Erro ao carregar painel do instrutor: {str(e)}', 'error')
        return redirect(url_for('dashboard'))

@app.route('/instrutor/update_visibility', methods=['POST'])
@instrutor_required
def update_turma_visibility():
    """Atualiza quais links estão ativos para uma turma."""
    try:
        user = database.get_user_by_id(session['user_id'])
        print(f"DEBUG - Update visibility - User: {user['login']}, Perfil: '{user['perfil']}'")
        
        turma = request.form.get('turma')
        print(f"DEBUG - Turma recebida: '{turma}'")
        print(f"DEBUG - Form data: {dict(request.form)}")
        
        if not turma:
            print("DEBUG - Turma não informada")
            flash('❌ Selecione uma turma!', 'error')
            return redirect(url_for('instrutor'))

        links = database.get_all_links()
        selected_ids = {int(link_id) for link_id in request.form.getlist('active_links') if link_id}
        print(f"DEBUG - Links selecionados: {selected_ids}")
        
        status_dict = {link['id']: (1 if link['id'] in selected_ids else 0) for link in links}
        print(f"DEBUG - Status dict: {status_dict}")

        database.set_turma_link_visibility(turma, status_dict)
        print("DEBUG - Visibilidade atualizada no banco")
        
        flash('✅ Visibilidade atualizada com sucesso!', 'success')
        return redirect(url_for('instrutor', turma=turma))
    
    except Exception as e:
        print(f"DEBUG - Erro em update_visibility: {e}")
        import traceback
        traceback.print_exc()
        flash(f'❌ Erro ao atualizar visibilidade: {str(e)}', 'error')
        return redirect(url_for('instrutor'))

@app.route('/admin/create_user', methods=['POST'])
@admin_required
def create_user():
    """Cria um novo usuário."""
    nome_completo = request.form.get('nome_completo')
    login = request.form.get('login')
    senha = request.form.get('senha')
    perfil = request.form.get('perfil')
    turma = request.form.get('turma')
    new_user_id = database.create_user(nome_completo, login, senha, perfil, turma, None)
    if new_user_id:
        link_dates = parse_link_dates(request.form)
        if link_dates:
            database.set_user_link_availability(new_user_id, link_dates)
        flash('✅ Usuário criado com sucesso!', 'success')
    else:
        flash('❌ Erro: Login já existe!', 'error')
    
    return redirect(url_for('admin'))

@app.route('/admin/create_profile', methods=['POST'])
@admin_required
def create_profile_route():
    try:
        nome = request.form.get('profile_nome')
        print(f"DEBUG - Nome do perfil recebido: '{nome}'")
        
        if not nome or nome.strip() == '':
            flash('❌ Informe o nome do perfil.', 'error')
            return redirect(url_for('admin'))
        
        nome = nome.strip()
        print(f"DEBUG - Nome do perfil após strip: '{nome}'")
        
        slug = database.create_profile(nome)
        print(f"DEBUG - Perfil criado com slug: '{slug}'")
        
        flash(f'✅ Perfil "{nome}" criado (slug: {slug}).', 'success')
        
    except Exception as e:
        print(f"DEBUG - Erro ao criar perfil: {e}")
        import traceback
        traceback.print_exc()
        flash(f'❌ Erro ao criar perfil: {str(e)}', 'error')
    
    return redirect(url_for('admin'))

@app.route('/admin/listar-links')
@admin_required
def listar_links():
    """Lista todos os links disponíveis com perfis que acessam cada link."""
    try:
        # Obter todos os links únicos com seus perfis
        conn = database.get_connection()
        cursor = conn.cursor()
        
        # Pegar todos os links únicos
        cursor.execute('''
            SELECT DISTINCT id, perfil, titulo, url, classificacao, imagem_url 
            FROM links 
            ORDER BY perfil, titulo
        ''')
        links = cursor.fetchall()
        
        # Para cada link, encontrar todos os perfis que o acessam
        links_formatados = []
        for link in links:
            link_id = link[0]
            
            # Encontrar todos os perfis que têm acesso a este link
            cursor.execute('''
                SELECT DISTINCT u.perfil 
                FROM users u
                WHERE u.perfil = ?
                UNION
                SELECT DISTINCT l.perfil 
                FROM links l
                WHERE l.id = ?
            ''', (link[1], link_id))
            
            perfis_acesso = [row[0] for row in cursor.fetchall()]
            
            links_formatados.append({
                'id': link_id,
                'perfil_original': link[1],  # perfil do link original
                'titulo': link[2],
                'url': link[3],
                'classificacao': link[4],
                'imagem_url': link[5],
                'perfis_acesso': perfis_acesso
            })
        
        # Obter todos os perfis únicos para as colunas
        cursor.execute('SELECT DISTINCT perfil FROM users ORDER BY perfil')
        todos_perfis = [row[0] for row in cursor.fetchall()]
        
        conn.close()
        
        return render_template('admin_listar_links.html', 
                           links=links_formatados, 
                           todos_perfis=todos_perfis)
        
    except Exception as e:
        print(f"DEBUG - Erro ao listar links: {e}")
        import traceback
        traceback.print_exc()
        flash(f'❌ Erro ao listar links: {str(e)}', 'error')
        return redirect(url_for('admin'))

@app.route('/admin/gerenciar-acessos')
@admin_required
def gerenciar_acessos():
    """Página para gerenciar quais perfis podem acessar cada URL."""
    try:
        conn = database.get_connection()
        cursor = conn.cursor()
        
        # Obter todas as URLs únicas com títulos
        cursor.execute('''
            SELECT DISTINCT url, titulo, COUNT(*) as count
            FROM links 
            GROUP BY url, titulo
            ORDER BY url
        ''')
        urls_unicas_brutas = cursor.fetchall()
        
        # Obter todos os perfis
        cursor.execute('SELECT DISTINCT slug FROM profiles ORDER BY slug')
        todos_perfis = [row[0] for row in cursor.fetchall()]
        
        # Para cada URL única, encontrar quais perfis têm acesso
        urls_unicas = []
        total_acessos = 0
        
        for url_info in urls_unicas_brutas:
            url, titulo, count = url_info
            
            # Encontrar todos os perfis que têm acesso a esta URL
            cursor.execute('''
                SELECT DISTINCT l.perfil 
                FROM links l
                WHERE l.url = ?
                UNION
                SELECT DISTINCT u.perfil 
                FROM users u
                WHERE EXISTS (
                    SELECT 1 FROM links l2 
                    WHERE l2.url = ? AND l2.perfil = u.perfil
                )
            ''', (url, url))
            
            perfis_com_acesso = [row[0] for row in cursor.fetchall()]
            total_acessos += len(perfis_com_acesso)
            
            urls_unicas.append({
                'url': url,
                'titulo': (titulo or '').strip() if titulo else '',
                'perfis_com_acesso': perfis_com_acesso,
                'tem_acesso': len(perfis_com_acesso) > 0
            })
        
        conn.close()
        
        # Criar mapa de display names para perfis
        profiles_map = {}
        for profile in todos_perfis:
            profiles_map[profile] = database.get_profile_display_name(profile)
        
        return render_template('admin_gerenciar_acessos.html', 
                           urls_unicas=urls_unicas,
                           todos_perfis=todos_perfis,
                           profiles_map=profiles_map,
                           total_acessos=total_acessos)
        
    except Exception as e:
        print(f"DEBUG - Erro ao carregar gerenciamento de acessos: {e}")
        import traceback
        traceback.print_exc()
        flash(f'❌ Erro ao carregar gerenciamento de acessos: {str(e)}', 'error')
        return redirect(url_for('admin'))

@app.route('/admin/gerenciar-acessos', methods=['POST'])
@admin_required
def salvar_acessos():
    """Salva as configurações de acesso por perfil."""
    try:
        acessos_data = request.form.to_dict()
        print(f"DEBUG - Dados recebidos do formulário: {list(acessos_data.keys())[:5]}... (total: {len(acessos_data)})")
        
        # Mostrar todos os campos relacionados à PASTA DO INSTRUTOR
        pasta_fields = {k: v for k, v in acessos_data.items() if 'PASTA DO INSTRUTOR' in k}
        print(f"DEBUG - Campos PASTA DO INSTRUTOR: {pasta_fields}")
        
        conn = database.get_connection()
        cursor = conn.cursor()
        
        # Obter todas as URLs únicas
        cursor.execute('SELECT DISTINCT url FROM links')
        todas_urls = [row[0] for row in cursor.fetchall()]
        print(f"DEBUG - URLs encontradas: {len(todas_urls)}")
        
        # Obter todos os perfis
        cursor.execute('SELECT DISTINCT slug FROM profiles')
        todos_perfis = [row[0] for row in cursor.fetchall()]
        print(f"DEBUG - Perfis encontrados: {todos_perfis}")
        
        atualizados = 0
        
        for url in todas_urls:
            for perfil in todos_perfis:
                # Verificar se este perfil deve ter acesso a esta URL
                field_name = f"acessos[{url}][{perfil}]"
                tem_acesso = field_name in acessos_data
                
                if url == "PASTA DO INSTRUTOR" and perfil == "gest-o-de-turmas-icomon":
                    print(f"DEBUG - Verificando URL: {url}, Perfil: {perfil}")
                    print(f"DEBUG - Field name: {field_name}")
                    print(f"DEBUG - Tem acesso: {tem_acesso}")
                    print(f"DEBUG - Todos os campos com PASTA DO INSTRUTOR: {[k for k in acessos_data.keys() if 'PASTA DO INSTRUTOR' in k]}")
                
                # Atualizar todos os links com esta URL para este perfil
                if tem_acesso:
                    # Garantir que exista um registro em `links` com este url+perfil;
                    # se não existir, criar copiando dados de uma entrada existente para
                    # manter título/classificação/imagem.
                    cursor.execute('SELECT COUNT(*) FROM links WHERE url = ? AND perfil = ?', (url, perfil))
                    exists_count = cursor.fetchone()[0]
                    if exists_count == 0:
                        # Tentar obter uma amostra para copiar título/classificação/imagem
                        cursor.execute('SELECT titulo, classificacao, imagem_url FROM links WHERE url = ? LIMIT 1', (url,))
                        sample = cursor.fetchone()
                        if sample:
                            try:
                                titulo_sample = sample['titulo']
                                classificacao_sample = sample['classificacao']
                                imagem_sample = sample['imagem_url']
                            except Exception:
                                titulo_sample = sample[0]
                                classificacao_sample = sample[1] if len(sample) > 1 else None
                                imagem_sample = sample[2] if len(sample) > 2 else None

                            cursor.execute('''
                                INSERT INTO links (perfil, titulo, url, classificacao, imagem_url)
                                VALUES (?, ?, ?, ?, ?)
                            ''', (perfil, titulo_sample, url, classificacao_sample, imagem_sample))
                        else:
                            # Não há entrada para esta URL — inserir registro mínimo
                            cursor.execute('INSERT INTO links (perfil, titulo, url) VALUES (?, ?, ?)', (perfil, '', url))

                        rows_affected = cursor.rowcount
                        atualizados += rows_affected

                        if url == "APLICATIVO - TOA (SIMULADOR)" and perfil == "alunos-claro-rs":
                            print(f"DEBUG - INSERT ADD - URL: {url}, Perfil: {perfil}")
                            print(f"DEBUG - Rows affected: {rows_affected}")
                    else:
                        # Já existe — nada a fazer
                        if url == "APLICATIVO - TOA (SIMULADOR)" and perfil == "alunos-claro-rs":
                            print(f"DEBUG - EXISTS - URL: {url}, Perfil: {perfil} (já existia)")
                else:
                    # Remover acesso (não deletar, apenas mudar perfil)
                    cursor.execute('''
                        UPDATE links 
                        SET perfil = 'REMOVIDO_' || ? 
                        WHERE url = ? AND perfil = ?
                    ''', (perfil, url, perfil))
                    rows_affected = cursor.rowcount
                    atualizados += rows_affected
                    
                    if url == "APLICATIVO - TOA (SIMULADOR)" and perfil == "alunos-claro-rs":
                        print(f"DEBUG - UPDATE REMOVE - URL: {url}, Perfil: {perfil}")
                        print(f"DEBUG - SQL: UPDATE links SET perfil = 'REMOVIDO_{perfil}' WHERE url = '{url}' AND perfil = '{perfil}'")
                        print(f"DEBUG - Rows affected: {rows_affected}")
        
        conn.commit()
        conn.close()
        
        print(f"DEBUG - Salvamento concluído! {atualizados} registros atualizados.")
        flash(f'✅ Configurações salvas com sucesso! {atualizados} registros atualizados.', 'success')
        return redirect(url_for('gerenciar_acessos'))
        
    except Exception as e:
        print(f"DEBUG - Erro ao salvar acessos: {e}")
        import traceback
        traceback.print_exc()
        flash(f'❌ Erro ao salvar configurações: {str(e)}', 'error')
        return redirect(url_for('gerenciar_acessos'))

@app.route('/admin/deletar-link-por-url', methods=['POST'])
@admin_required
def deletar_link_por_url():
    """Deleta todos os links com uma URL específica."""
    try:
        url = request.form.get('url')
        if not url:
            flash('❌ URL não informada!', 'error')
            return redirect(url_for('gerenciar_acessos'))
        
        conn = database.get_connection()
        cursor = conn.cursor()
        
        # Contar quantos links serão deletados
        cursor.execute('SELECT COUNT(*) FROM links WHERE url = ?', (url,))
        count = cursor.fetchone()[0]
        
        # Deletar todos os links com esta URL
        cursor.execute('DELETE FROM links WHERE url = ?', (url,))
        
        conn.commit()
        conn.close()
        
        flash(f'✅ Link excluído com sucesso! {count} registro(s) removido(s) da URL: {url}', 'success')
        return redirect(url_for('gerenciar_acessos'))
        
    except Exception as e:
        print(f"DEBUG - Erro ao deletar link: {e}")
        import traceback
        traceback.print_exc()
        flash(f'❌ Erro ao excluir link: {str(e)}', 'error')
        return redirect(url_for('gerenciar_acessos'))

@app.route('/admin/update_profile', methods=['POST'])
@admin_required
def update_profile_route():
    profile_slug = request.form.get('profile_slug')
    nome = request.form.get('profile_nome')
    if not profile_slug or not nome:
        flash('❌ Dados inválidos para atualizar o perfil.', 'error')
        return redirect(url_for('admin'))
    try:
        # Manter o nome exato como digitado pelo usuário (sem converter para slug)
        new_profile_name = nome.strip()
        
        # Atualizar todos os usuários que têm o perfil antigo (case-insensitive)
        with database.get_db_connection() as conn:
            cursor = conn.cursor()
            
            # Atualizar usuários (case-insensitive)
            cursor.execute('UPDATE users SET perfil = ? WHERE LOWER(perfil) = LOWER(?)', (new_profile_name, profile_slug))
            users_count = cursor.rowcount
            
            # Atualizar links associados ao perfil antigo (case-insensitive)
            cursor.execute('UPDATE links SET perfil = ? WHERE LOWER(perfil) = LOWER(?)', (new_profile_name, profile_slug))
            links_count = cursor.rowcount
            
            # Atualizar permissões de cronograma (case-insensitive)
            cursor.execute('UPDATE cronograma_permissoes SET perfil = ? WHERE LOWER(perfil) = LOWER(?)', (new_profile_name, profile_slug))
            permissoes_count = cursor.rowcount
            
            # ATUALIZAÇÃO CRÍTICA: Atualizar o nome na tabela profiles também
            cursor.execute('UPDATE profiles SET nome = ? WHERE slug = ?', (new_profile_name, profile_slug))
            
            conn.commit()
        
        app.logger.info(f"Perfil '{profile_slug}' renomeado para '{new_profile_name}' afetando {users_count} usuários, {links_count} links e {permissoes_count} permissões")
        flash(f'✅ Perfil "{profile_slug}" renomeado para "{new_profile_name}" ({users_count} usuários, {links_count} links e {permissoes_count} permissões atualizados)!', 'success')
    except Exception as e:
        print(f"DEBUG - Erro na atualização: {e}")
        flash(f'❌ Erro ao atualizar perfil: {str(e)}', 'error')
    return redirect(url_for('admin'))

@app.route('/admin/delete_profile/<profile_slug>')
@admin_required
def delete_profile_route(profile_slug):
    try:
        with database.get_db_connection() as conn:
            cursor = conn.cursor()
            
            # Verificar se o perfil é restrito
            cursor.execute('SELECT id, is_restricted FROM profiles WHERE slug = ?', (profile_slug,))
            row = cursor.fetchone()
            if not row:
                flash(f'❌ Perfil "{profile_slug}" não encontrado.', 'error')
                return redirect(url_for('admin'))
            
            profile_id, is_restricted = row
            if is_restricted:
                flash(f'❌ O perfil "{profile_slug}" é restrito e não pode ser excluído.', 'error')
                return redirect(url_for('admin'))

            # Verificar se há usuários ou links associados
            cursor.execute('SELECT COUNT(*) FROM users WHERE perfil = ?', (profile_slug,))
            user_count = cursor.fetchone()[0]
            cursor.execute('SELECT COUNT(*) FROM links WHERE perfil = ?', (profile_slug,))
            link_count = cursor.fetchone()[0]
            
            if user_count > 0 or link_count > 0:
                flash(f'❌ Não é possível excluir o perfil "{profile_slug}" pois existem {user_count} usuários e {link_count} links associados.', 'error')
                return redirect(url_for('admin'))
            
            # Excluir da tabela profiles
            cursor.execute('DELETE FROM profiles WHERE id = ?', (profile_id,))
            conn.commit()
            
            app.logger.info(f"Perfil '{profile_slug}' excluído pelo admin")
            flash('✅ Perfil removido com sucesso!', 'success')
    except Exception as e:
        flash(f'❌ Erro ao excluir perfil: {str(e)}', 'error')
    return redirect(url_for('admin'))

@app.route('/admin/delete_profiles', methods=['POST'])
@admin_required
def delete_profiles_bulk():
    profile_ids = request.form.getlist('profile_ids')
    if not profile_ids:
        flash('❌ Selecione pelo menos um perfil para deletar.', 'error')
        return redirect(url_for('admin'))

    success = 0
    blocked = 0
    for pid in profile_ids:
        try:
            pid_int = int(pid)
        except ValueError:
            continue
        if database.delete_profile(pid_int):
            success += 1
        else:
            blocked += 1

    if success:
        flash(f'✅ {success} perfil(is) removido(s) com sucesso.', 'success')
    if blocked:
        flash(f'ℹ️ {blocked} perfil(is) não puderam ser removidos (restritos ou em uso).', 'info')

    return redirect(url_for('admin'))

@app.route('/admin/update_user', methods=['POST'])
@admin_required
def update_user():
    """Atualiza um usuário."""
    user_id = request.form.get('user_id')
    nome_completo = request.form.get('nome_completo')
    login = request.form.get('login')
    senha = request.form.get('senha')
    perfil = request.form.get('perfil')
    turma = request.form.get('turma')

    # Se a senha estiver vazia, usar a atual
    if not senha:
        user = database.get_user_by_id(user_id)
        senha = user['senha']  # Manter o hash atual
    else:
        senha = database.hash_password(senha)
    
    # Atualizar com a lógica corrigida
    conn = database.get_connection()
    cursor = conn.cursor()
    try:
        cursor.execute('''
            UPDATE users
            SET nome_completo = ?, login = ?, senha = ?, perfil = ?, turma = ?, data_disponibilidade = NULL
            WHERE id = ?
        ''', (nome_completo, login, senha, perfil, turma, user_id))
        conn.commit()
        flash('✅ Usuário atualizado com sucesso!', 'success')
    except Exception as e:
        flash(f'❌ Erro ao atualizar: {str(e)}', 'error')
    finally:
        conn.close()

    link_dates = parse_link_dates(request.form)
    database.set_user_link_availability(int(user_id), link_dates)
    
    return redirect(url_for('admin'))

@app.route('/admin/delete_user/<int:user_id>')
@admin_required
def delete_user(user_id):
    """Deleta um usuário."""
    if user_id == session['user_id']:
        flash('❌ Você não pode deletar sua própria conta!', 'error')
    else:
        database.delete_user(user_id)
        flash('✅ Usuário deletado com sucesso!', 'success')
    
    return redirect(url_for('admin'))

@app.route('/admin/delete_turma', methods=['POST'])
@admin_required
def delete_turma():
    """Deleta todos os usuários de uma turma."""
    turma = request.form.get('turma')
    
    if turma:
        database.delete_users_by_turma(turma)
        flash(f'✅ Todos os usuários da turma {turma} foram deletados!', 'success')
    else:
        flash('❌ Selecione uma turma!', 'error')
    
    return redirect(url_for('admin'))

@app.route('/admin/delete_selected', methods=['POST'])
@admin_required
def delete_selected():
    """Deleta múltiplos usuários selecionados."""
    user_ids = request.form.getlist('user_ids')
    
    if not user_ids:
        flash('❌ Selecione pelo menos um usuário!', 'error')
    else:
        # Convertir para inteiros
        user_ids = [int(uid) for uid in user_ids if uid]
        
        # Verificar se admin está tentando deletar a si mesmo
        if session['user_id'] in user_ids:
            flash('❌ Você não pode deletar sua própria conta!', 'error')
            user_ids.remove(session['user_id'])
        
        if user_ids:
            database.delete_users_by_ids(user_ids)
            flash(f'✅ {len(user_ids)} usuário(s) deletado(s) com sucesso!', 'success')
    
    return redirect(url_for('admin'))

@app.route('/admin/get_link_image/<int:link_id>')
@admin_required
def get_link_image(link_id):
    """Retorna a URL da imagem de um link específico."""
    return jsonify(database.get_link_image(link_id))

def generate_vector_icon(text):
    """Gera uma URL de ícone vetorial baseada no texto fornecido."""
    import hashlib
    
    # Pega as iniciais (máximo de 2 letras)
    initials = ''.join([word[0].upper() for word in text.split()[:2]])
    if not initials:
        initials = 'L'  # Default se não houver texto
    
    # Gera uma cor baseada no hash do texto
    color_hash = hashlib.md5(text.encode()).hexdigest()[:6]
    
    # Retorna a URL do ícone gerado pelo serviço UI Avatars
    return f'https://ui-avatars.com/api/?name={initials}&background={color_hash}&color=fff&size=128&rounded=true&bold=true'

@app.route('/admin/create_link', methods=['POST'])
@admin_required
def create_link():
    """Cria um novo link."""
    titulo = request.form.get('titulo')
    url = request.form.get('url')
    # Se o usuário escolheu um arquivo local, o campo 'file_path' conterá 'folder/filename'
    file_path = (request.form.get('file_path') or '').strip()
    perfil = request.form.get('perfil')
    classificacao = request.form.get('classificacao', '').strip() or None
    imagem_url = request.form.get('imagem_url', '').strip()
    
    # Se não houver URL de imagem fornecida, gera um ícone vetorial
    if not imagem_url and titulo:
        imagem_url = generate_vector_icon(titulo)
    
    # Se foi selecionado um arquivo, montar a URL de download interna
    if not url and file_path:
        # file_path esperado no formato 'folder/filename'
        try:
            folder, filename = file_path.split('/', 1)
            url = url_for('download_pdf', folder=folder, filename=filename)
        except Exception:
            url = ''

    if titulo and perfil and url:
        database.create_link(perfil, titulo, url, classificacao, imagem_url or None)
        flash('✅ Link criado com sucesso!', 'success')
    else:
        flash('❌ Preencha todos os campos obrigatórios!', 'error')
    
    return redirect(url_for('admin'))

@app.route('/admin/update_link', methods=['POST'])
@admin_required
def update_link():
    """Atualiza um link."""
    link_id = request.form.get('link_id')
    titulo = request.form.get('titulo')
    url = request.form.get('url')
    perfil = request.form.get('perfil')
    classificacao = request.form.get('classificacao', '').strip() or None
    imagem_url = request.form.get('imagem_url', '').strip() or None
    
    conn = database.get_connection()
    cursor = conn.cursor()
    try:
        cursor.execute('''
            UPDATE links
            SET titulo = ?, url = ?, perfil = ?, classificacao = ?, imagem_url = ?
            WHERE id = ?
        ''', (titulo, url, perfil, classificacao, imagem_url, link_id))
        conn.commit()
        flash('✅ Link atualizado com sucesso!', 'success')
    except Exception as e:
        flash(f'❌ Erro ao atualizar: {str(e)}', 'error')
    finally:
        conn.close()
    
    return redirect(url_for('admin'))

@app.route('/admin/delete_link/<int:link_id>')
@admin_required
def delete_link(link_id):
    """Deleta um link."""
    database.delete_link(link_id)
    flash('✅ Link deletado com sucesso!', 'success')
    return redirect(url_for('admin'))

@app.route('/admin/delete_links', methods=['POST'])
@admin_required
def delete_links_bulk():
    link_ids = request.form.getlist('link_ids')
    if not link_ids:
        flash('❌ Selecione pelo menos um link!', 'error')
        return redirect(url_for('admin'))

    deleted = 0
    for link_id in link_ids:
        try:
            database.delete_link(int(link_id))
            deleted += 1
        except Exception:
            continue

    if deleted:
        flash(f'✅ {deleted} link(s) deletado(s) com sucesso!', 'success')
    else:
        flash('ℹ️ Nenhum link foi deletado.', 'info')

    return redirect(url_for('admin'))

# ===== ROTAS DE DÚVIDAS E RECLAMAÇÕES =====

@app.route('/duvidas-reclamacoes')
@login_required
def duvidas_reclamacoes():
    """Tela para alunos enviar dúvidas e reclamações."""
    user = database.get_user_by_id(session['user_id'])
    categorias = database.get_all_categorias()
    
    # Buscar link com título 'SISTEMA DE CONSULTA' para atalho no cabeçalho
    sistema_link = None
    try:
        sistema = database.get_link_by_title('SISTEMA DE CONSULTA')
        if sistema:
            sistema_link = sistema.get('url')
    except Exception:
        sistema_link = None
    
    # Buscar as dúvidas/reclamações do usuário
    order = request.args.get('order', 'desc')
    tipo_filtro = request.args.get('tipo', 'todos')
    todas_duvidas = database.get_duvidas_reclamacoes_by_user(user['id'], order)
    
    # Filtrar por tipo se necessário
    if tipo_filtro != 'todos':
        minhas_duvidas = [d for d in todas_duvidas if d.get('tipo_categoria') == tipo_filtro or 
                         (tipo_filtro == 'duvida' and d.get('categoria_nome', '').lower() in ['duvida', 'dúvidas']) or
                         (tipo_filtro == 'reclamacao' and d.get('categoria_nome', '').lower() in ['reclamacao', 'reclamações', 'reclamacoes'])]
    else:
        minhas_duvidas = todas_duvidas
    
    return render_template('duvidas_reclamacoes.html', 
                         user=user, 
                         categorias=categorias,
                         minhas_duvidas=minhas_duvidas,
                         order=order,
                         tipo_filtro=tipo_filtro,
                         sistema_consulta_url=sistema_link)

@app.route('/duvidas-reclamacoes/enviar', methods=['POST'])
@login_required
def enviar_duvida_reclamacao():
    """Processa o envio de uma nova dúvida/reclamação."""
    user_id = session['user_id']
    categoria_id = request.form.get('categoria_id')
    topico_id = request.form.get('topico_id')
    
    if not categoria_id:
        flash('❌ Selecione uma categoria!', 'error')
        return redirect(url_for('duvidas_reclamacoes'))
    
    if not topico_id:
        flash('❌ Selecione um tópico!', 'error')
        return redirect(url_for('duvidas_reclamacoes'))
    
    # Buscar informações do tópico
    topico = database.get_topico_by_id(topico_id)
    if not topico:
        flash('❌ Tópico não encontrado!', 'error')
        return redirect(url_for('duvidas_reclamacoes'))
    
    # Coletar resposta baseada no tipo do tópico
    resposta_final = None
    
    if topico['tipo'] == 'texto':
        resposta = request.form.get('resposta')
        if resposta and resposta.strip():
            resposta_final = resposta.strip()
    elif topico['tipo'] == 'alternativa':
        resposta = request.form.get('resposta')
        if resposta:
            resposta_final = resposta
    elif topico['tipo'] == 'combinado':
        opcao = request.form.get('resposta_opcao')
        texto = request.form.get('resposta_texto')
        if opcao or (texto and texto.strip()):
            resposta_final = {
                'opcao': opcao if opcao else None,
                'texto': texto.strip() if texto else None
            }
    
    # Verificar se é obrigatório
    if topico['obrigatorio'] and not resposta_final:
        flash(f'❌ O campo "{topico["titulo"]}" é obrigatório!', 'error')
        return redirect(url_for('duvidas_reclamacoes'))
    
    # Criar dicionário de resposta
    respostas_topicos = {topico_id: resposta_final} if resposta_final else {}
    
    if not respostas_topicos:
        flash('❌ Preencha a resposta!', 'error')
        return redirect(url_for('duvidas_reclamacoes'))
    
    try:
        database.create_duvida_reclamacao(user_id, categoria_id, respostas_topicos)
        flash('✅ Sua dúvida/reclamação foi enviada com sucesso!', 'success')
    except Exception as e:
        flash(f'❌ Erro ao enviar: {str(e)}', 'error')
    
    return redirect(url_for('duvidas_reclamacoes'))

@app.route('/admin/duvidas-reclamacoes')
@admin_required
def admin_duvidas_reclamacoes():
    """Painel admin para visualizar e responder dúvidas/reclamações."""
    order = request.args.get('order', 'desc')
    tipo_filtro = request.args.get('tipo', 'todos')  # 'todos', 'duvida', 'reclamacao'
    
    # Buscar todas as dúvidas
    todas_duvidas = database.get_duvidas_reclamacoes(order)
    
    # Filtrar por tipo se necessário
    if tipo_filtro != 'todos':
        duvidas = [d for d in todas_duvidas if d.get('tipo_categoria') == tipo_filtro or 
                   (tipo_filtro == 'duvida' and d.get('categoria_nome', '').lower() in ['duvida', 'dúvidas']) or
                   (tipo_filtro == 'reclamacao' and d.get('categoria_nome', '').lower() in ['reclamacao', 'reclamações', 'reclamacoes'])]
    else:
        duvidas = todas_duvidas
    
    return render_template('admin_duvidas_reclamacoes.html', 
                         duvidas=duvidas, 
                         order=order,
                         tipo_filtro=tipo_filtro)

@app.route('/admin/duvidas-reclamacoes/excluir/<int:duvida_id>')
@admin_required
def excluir_duvida_reclamacao(duvida_id):
    """Exclui uma dúvida/reclamação."""
    try:
        database.delete_duvida_reclamacao(duvida_id)
        flash('✅ Dúvida/Reclamação excluída com sucesso!', 'success')
    except Exception as e:
        flash(f'❌ Erro ao excluir: {str(e)}', 'error')
    
    return redirect(url_for('admin_duvidas_reclamacoes'))

@app.route('/duvidas-reclamacoes/excluir/<int:duvida_id>')
@admin_required
def excluir_minha_duvida(duvida_id):
    """Apenas administradores podem excluir dúvidas/reclamações."""
    try:
        database.delete_duvida_reclamacao(duvida_id)
        flash('✅ Dúvida/Reclamação excluída com sucesso!', 'success')
    except Exception as e:
        flash(f'❌ Erro ao excluir: {str(e)}', 'error')
    
    return redirect(url_for('duvidas_reclamacoes'))

@app.route('/admin/duvidas-reclamacoes/<int:duvida_id>')
@admin_required
def ver_duvida_reclamacao(duvida_id):
    """Visualiza detalhes de uma dúvida/reclamação específica."""
    duvida = database.get_duvida_reclamacao_by_id(duvida_id)
    
    if not duvida:
        flash('❌ Dúvida/Reclamação não encontrada!', 'error')
        return redirect(url_for('admin_duvidas_reclamacoes'))
    
    return render_template('admin_duvida_detalhe.html', duvida=duvida)

@app.route('/admin/duvidas-reclamacoes/responder', methods=['POST'])
@admin_required
def responder_duvida_reclamacao():
    """Responde uma dúvida/reclamação."""
    duvida_id = request.form.get('duvida_id')
    resposta = request.form.get('resposta')
    respondido_por = session['user_id']
    
    if not duvida_id or not resposta or not resposta.strip():
        flash('❌ Preencha a resposta!', 'error')
        return redirect(url_for('ver_duvida_reclamacao', duvida_id=duvida_id))
    
    try:
        database.responder_duvida_reclamacao(duvida_id, resposta.strip(), respondido_por)
        flash('✅ Resposta enviada com sucesso!', 'success')
    except Exception as e:
        flash(f'❌ Erro ao responder: {str(e)}', 'error')
    
    return redirect(url_for('admin_duvidas_reclamacoes'))

@app.route('/testar-categoria')
@admin_required
def testar_categoria():
    """Página de teste para criar categoria."""
    return render_template('testar_categoria.html')

@app.route('/admin/categorias')
@admin_required
def admin_categorias():
    """Gerenciamento de categorias."""
    categorias = database.get_all_categorias()
    
    # Contar tópicos por categoria
    topicos_count = {}
    for categoria in categorias:
        topicos = database.get_topicos_by_categoria(categoria['id'])
        topicos_count[categoria['id']] = len(topicos)
    
    return render_template('admin_categorias.html', categorias=categorias, topicos_count=topicos_count)

@app.route('/admin/categorias/criar', methods=['POST'])
@admin_required
def criar_categoria():
    """Cria uma nova categoria."""
    nome = request.form.get('nome')
    
    if not nome or not nome.strip():
        flash('❌ Informe o nome da categoria!', 'error')
        return redirect(url_for('admin_categorias'))
    
    try:
        database.create_categoria(nome.strip())
        flash('✅ Categoria criada com sucesso!', 'success')
    except Exception as e:
        flash(f'❌ Erro ao criar categoria: {str(e)}', 'error')
    
    return redirect(url_for('admin_categorias'))

@app.route('/admin/categorias/atualizar', methods=['POST'])
@admin_required
def atualizar_categoria():
    """Atualiza uma categoria."""
    categoria_id = request.form.get('categoria_id')
    nome = request.form.get('nome')
    
    if not categoria_id or not nome or not nome.strip():
        flash('❌ Dados inválidos!', 'error')
        return redirect(url_for('admin_categorias'))
    
    try:
        database.update_categoria(categoria_id, nome.strip())
        flash('✅ Categoria atualizada com sucesso!', 'success')
    except Exception as e:
        flash(f'❌ Erro ao atualizar categoria: {str(e)}', 'error')
    
    return redirect(url_for('admin_categorias'))

@app.route('/admin/categorias/excluir/<int:categoria_id>')
@admin_required
def excluir_categoria(categoria_id):
    """Exclui uma categoria."""
    try:
        database.delete_categoria(categoria_id)
        flash('✅ Categoria excluída com sucesso!', 'success')
    except Exception as e:
        flash(f'❌ Erro ao excluir categoria: {str(e)}', 'error')
    
    return redirect(url_for('admin_categorias'))

@app.route('/admin/categorias/reordenar', methods=['POST'])
@admin_required
def reordenar_categorias():
    """Reordena as categorias."""
    ordens = request.form.getlist('ordem')
    categoria_ids = request.form.getlist('categoria_id')
    
    if len(ordens) != len(categoria_ids):
        flash('❌ Dados inválidos para reordenar!', 'error')
        return redirect(url_for('admin_categorias'))
    
    try:
        categoria_ordens = {}
        for i, cat_id in enumerate(categoria_ids):
            categoria_ordens[cat_id] = ordens[i]
        
        database.reorder_categorias(categoria_ordens)
        flash('✅ Categorias reordenadas com sucesso!', 'success')
    except Exception as e:
        flash(f'❌ Erro ao reordenar: {str(e)}', 'error')
    
    return redirect(url_for('admin_categorias'))

@app.route('/admin/topicos')
@admin_required
def admin_topicos():
    """Gerenciamento de tópicos."""
    topicos = database.get_all_topicos()
    categorias = database.get_all_categorias()
    return render_template('admin_topicos.html', topicos=topicos, categorias=categorias)

@app.route('/admin/topicos/criar')
@admin_required
def criar_topico_form():
    """Página para criar tópico com categoria pré-selecionada."""
    categoria_id = request.args.get('categoria_id', type=int)
    categorias = database.get_all_categorias()
    
    if categoria_id:
        categoria_selecionada = next((cat for cat in categorias if cat['id'] == categoria_id), None)
    else:
        categoria_selecionada = None
    
    return render_template('criar_topico.html', 
                         categorias=categorias, 
                         categoria_selecionada=categoria_selecionada,
                         categoria_id=categoria_id)

@app.route('/admin/topicos/criar', methods=['POST'])
@admin_required
def criar_topico():
    """Cria um novo tópico."""
    categoria_id = request.form.get('categoria_id')
    titulo = request.form.get('titulo')
    tipo = request.form.get('tipo')
    opcoes = request.form.get('opcoes', '').strip()
    
    if not categoria_id or not titulo or not titulo.strip() or not tipo:
        flash('❌ Preencha todos os campos obrigatórios!', 'error')
        return redirect(url_for('admin_topicos'))
    
    # Valida opções para tipos que precisam
    if tipo in ['alternativa', 'combinado'] and not opcoes:
        flash('❌ Informe as opções separadas por vírgula!', 'error')
        return redirect(url_for('admin_topicos'))
    
    try:
        database.create_topico(categoria_id, titulo.strip(), tipo, opcoes if opcoes else None)
        flash('✅ Tópico criado com sucesso!', 'success')
    except Exception as e:
        flash(f'❌ Erro ao criar tópico: {str(e)}', 'error')
    
    return redirect(url_for('admin_topicos'))

@app.route('/admin/topicos/atualizar', methods=['POST'])
@admin_required
def atualizar_topico():
    """Atualiza um tópico."""
    topico_id = request.form.get('topico_id')
    titulo = request.form.get('titulo')
    tipo = request.form.get('tipo')
    opcoes = request.form.get('opcoes', '').strip()
    
    if not topico_id or not titulo or not titulo.strip() or not tipo:
        flash('❌ Dados inválidos!', 'error')
        return redirect(url_for('admin_topicos'))
    
    # Valida opções para tipos que precisam
    if tipo in ['alternativa', 'combinado'] and not opcoes:
        flash('❌ Informe as opções separadas por vírgula!', 'error')
        return redirect(url_for('admin_topicos'))
    
    try:
        database.update_topico(topico_id, titulo.strip(), tipo, opcoes if opcoes else None)
        flash('✅ Tópico atualizado com sucesso!', 'success')
    except Exception as e:
        flash(f'❌ Erro ao atualizar tópico: {str(e)}', 'error')
    
    return redirect(url_for('admin_topicos'))

@app.route('/admin/topicos/excluir/<int:topico_id>')
@admin_required
def excluir_topico(topico_id):
    """Exclui um tópico."""
    try:
        database.delete_topico(topico_id)
        flash('✅ Tópico excluído com sucesso!', 'success')
    except Exception as e:
        flash(f'❌ Erro ao excluir tópico: {str(e)}', 'error')
    
    return redirect(url_for('admin_topicos'))

@app.route('/admin/topicos/reordenar', methods=['POST'])
@admin_required
def reordenar_topicos():
    """Reordena os tópicos."""
    categoria_id = request.form.get('categoria_id')
    ordens = request.form.getlist('ordem')
    topico_ids = request.form.getlist('topico_id')
    
    if not categoria_id or len(ordens) != len(topico_ids):
        flash('❌ Dados inválidos para reordenar!', 'error')
        return redirect(url_for('admin_topicos'))
    
    try:
        topico_ordens = {}
        for i, top_id in enumerate(topico_ids):
            topico_ordens[top_id] = ordens[i]
        
        database.reorder_topicos(topico_ordens)
        flash('✅ Tópicos reordenados com sucesso!', 'success')
    except Exception as e:
        flash(f'❌ Erro ao reordenar: {str(e)}', 'error')
    
    return redirect(url_for('admin_topicos'))

@app.route('/api/topicos/<int:categoria_id>')
def api_topicos_categoria(categoria_id):
    """API endpoint para buscar tópicos de uma categoria."""
    try:
        topicos = database.get_topicos_by_categoria(categoria_id)
        return jsonify({'success': True, 'topicos': topicos})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)})

# ===== ROTAS DE CONTEÚDOS (MENSAGENS/QUIZZES) =====

def admin_required(f):
    """Decorator que exige que o usuário seja admin."""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session:
            return redirect(url_for('login'))
        
        user = database.get_user_by_id(session['user_id'])
        if not user or user.get('perfil') != 'admin':
            flash('Acesso restrito a administradores!', 'error')
            return redirect(url_for('dashboard'))
        
        return f(*args, **kwargs)
    return decorated_function

@app.route('/admin/conteudos')
@admin_required
def admin_conteudos():
    """Página de administração de conteúdos (mensagens/quizzes)."""
    conteudos = database.get_conteudos()
    return render_template('admin_conteudos.html', conteudos=conteudos)

@app.route('/admin/conteudos/novo', methods=['GET', 'POST'])
@admin_required
def criar_conteudo():
    """Cria um novo conteúdo tipo texto informativo."""
    if request.method == 'POST':
        titulo = request.form.get('titulo')
        ordem = request.form.get('ordem', 0)
        regra_exibicao = request.form.get('regra_exibicao', 'primeiro_acesso')
        intervalo_acessos = request.form.get('intervalo_acessos') or 1
        intervalo_dias = request.form.get('intervalo_dias') or 1
        dia_x_apos_login = request.form.get('dia_x_apos_login') or 1
        
        # Criar conteúdo
        conteudo_id = database.create_conteudo(
            titulo=titulo,
            tipo='texto',
            ordem=int(ordem),
            regra_exibicao=regra_exibicao,
            intervalo_acessos=int(intervalo_acessos),
            intervalo_dias=int(intervalo_dias),
            dia_x_apos_login=int(dia_x_apos_login),
            criado_por=session['user_id']
        )
        
        # Adicionar telas
        telas_titulos = request.form.getlist('tela_titulo[]')
        telas_conteudos = request.form.getlist('tela_conteudo[]')
        telas_imagens = request.form.getlist('tela_imagem[]')
        telas_imagens_files = request.files.getlist('tela_imagem_file[]')
        telas_videos = request.form.getlist('tela_video[]')
        telas_videos_files = request.files.getlist('tela_video_file[]')
        telas_video_auto_play = request.form.getlist('tela_video_auto_play[]')
        telas_video_mostrar_conteudo = request.form.getlist('tela_video_mostrar_conteudo[]')
        
        # DEBUG - Verificar se vídeos estão sendo recebidos
        print(f"DEBUG: telas_videos: {telas_videos}")
        print(f"DEBUG: telas_videos_files: {[f.filename for f in telas_videos_files]}")
        print(f"DEBUG: telas_video_auto_play: {telas_video_auto_play}")
        print(f"DEBUG: telas_video_mostrar_conteudo: {telas_video_mostrar_conteudo}")
        
        for i, (t_titulo, t_conteudo) in enumerate(zip(telas_titulos, telas_conteudos)):
            if t_titulo or t_conteudo:
                # Verificar se tem upload de arquivo
                imagem = None
                if i < len(telas_imagens_files) and telas_imagens_files[i].filename:
                    # Fazer upload do arquivo
                    imagem = upload_image(telas_imagens_files[i], 'conteudos')
                elif i < len(telas_imagens) and telas_imagens[i]:
                    # Usar URL informada
                    imagem = telas_imagens[i]
                
                # Verificar se tem upload de vídeo
                video = None
                if i < len(telas_videos_files) and telas_videos_files[i].filename:
                    # Fazer upload do vídeo
                    print(f"DEBUG: Fazendo upload do vídeo: {telas_videos_files[i].filename}")
                    video = upload_video(telas_videos_files[i], 'conteudos')
                    print(f"DEBUG: Vídeo salvo em: {video}")
                elif i < len(telas_videos) and telas_videos[i]:
                    # Usar URL informada
                    video = telas_videos[i]
                    print(f"DEBUG: Usando URL do vídeo: {video}")
                
                # Configurações do vídeo
                video_auto_play = 1 if i < len(telas_video_auto_play) and telas_video_auto_play[i] else 0
                video_mostrar_conteudo = 1 if i < len(telas_video_mostrar_conteudo) and telas_video_mostrar_conteudo[i] else 0
                
                print(f"DEBUG: Salvando tela {i} - vídeo: {video}, auto_play: {video_auto_play}, mostrar_conteudo: {video_mostrar_conteudo}")
                
                database.add_conteudo_tela_com_video(
                    conteudo_id, i, t_titulo, t_conteudo, imagem, 
                    video, video_auto_play, video_mostrar_conteudo
                )
        
        # Salvar permissões de perfis
        perfis = request.form.getlist('perfis')
        for perfil in perfis:
            database.create_conteudo_permissao(conteudo_id, perfil, 'visualizar', session['user_id'])
        
        flash('✅ Conteúdo criado com sucesso!', 'success')
        return redirect(url_for('admin_conteudos'))
    
    # Buscar perfis para o formulário
    profiles = database.get_all_profiles()
    return render_template('criar_conteudo.html', perfis_list=[p['slug'] for p in profiles])

@app.route('/admin/quiz/novo', methods=['GET', 'POST'])
@admin_required
def criar_quiz():
    """Cria um novo quiz."""
    if request.method == 'POST':
        titulo = request.form.get('titulo')
        ordem = request.form.get('ordem', 0)
        regra_exibicao = request.form.get('regra_exibicao', 'primeiro_acesso')
        intervalo_acessos = request.form.get('intervalo_acessos') or 1
        intervalo_dias = request.form.get('intervalo_dias') or 1
        
        # Criar conteúdo tipo quiz
        conteudo_id = database.create_conteudo(
            titulo=titulo,
            tipo='quiz',
            ordem=int(ordem),
            regra_exibicao=regra_exibicao,
            intervalo_acessos=int(intervalo_acessos),
            intervalo_dias=int(intervalo_dias),
            criado_por=session['user_id']
        )
        
        # Adicionar perguntas
        perguntas_texto = request.form.getlist('pergunta[]')
        perguntas_html = request.form.getlist('pergunta_html[]')  # Checkbox para permitir HTML
        perguntas_imagens = request.form.getlist('pergunta_imagem[]')
        perguntas_imagens_files = request.files.getlist('pergunta_imagem_file[]')
        perguntas_videos = request.form.getlist('pergunta_video[]')
        perguntas_videos_files = request.files.getlist('pergunta_video_file[]')

        print(f"DEBUG: Quiz - perguntas: {len(perguntas_texto)}")
        print(f"DEBUG: Quiz - imagens: {len(perguntas_imagens)}, files: {len(perguntas_imagens_files)}")
        print(f"DEBUG: Quiz - vídeos: {len(perguntas_videos)}, files: {len(perguntas_videos_files)}")

        for i, pergunta_texto in enumerate(perguntas_texto):
            if pergunta_texto:
                # Verificar se permite HTML na pergunta
                permite_html = '1' if i < len(perguntas_html) and perguntas_html[i] == '1' else '0'
                # Adicionar marcador de HTML no início da pergunta se permitido
                if permite_html == '1':
                    pergunta_texto = '[HTML]' + pergunta_texto

                # Processar imagem da pergunta
                pergunta_imagem = None
                if i < len(perguntas_imagens_files) and perguntas_imagens_files[i].filename:
                    pergunta_imagem = upload_image(perguntas_imagens_files[i], 'quiz')
                    print(f"DEBUG: Upload imagem pergunta {i}: {pergunta_imagem}")
                elif i < len(perguntas_imagens) and perguntas_imagens[i]:
                    pergunta_imagem = perguntas_imagens[i]
                    print(f"DEBUG: URL imagem pergunta {i}: {pergunta_imagem}")

                # Processar vídeo da pergunta
                pergunta_video = None
                if i < len(perguntas_videos_files) and perguntas_videos_files[i].filename:
                    pergunta_video = upload_video(perguntas_videos_files[i], 'quiz')
                    print(f"DEBUG: Upload vídeo pergunta {i}: {pergunta_video}")
                elif i < len(perguntas_videos) and perguntas_videos[i]:
                    pergunta_video = perguntas_videos[i]
                    print(f"DEBUG: URL vídeo pergunta {i}: {pergunta_video}")

                # Salvar pergunta com imagem e vídeo
                pergunta_id = database.add_quiz_pergunta_com_midia(conteudo_id, i, pergunta_texto, pergunta_imagem, pergunta_video)

                # Adicionar opções para esta pergunta
                opcoes = request.form.getlist(f'opcao_{i}[]')
                opcoes_imagens = request.form.getlist(f'opcao_{i}_imagem[]')
                opcoes_imagens_files = request.files.getlist(f'opcao_{i}_imagem_file[]')
                opcoes_feedback = request.form.getlist(f'opcao_{i}_feedback[]')  # Feedback de cada opção

                # Qual opção é a correta (radio button)
                opcao_correta_idx = request.form.get(f'opcao_{i}_correta', type=int)

                print(f"DEBUG: Pergunta {i} - opcoes: {len(opcoes)}, imagens: {len(opcoes_imagens)}, files: {len(opcoes_imagens_files)}, correta: {opcao_correta_idx}")

                for j, opcao_texto in enumerate(opcoes):
                    if opcao_texto:
                        # Processar imagem da opção
                        opcao_imagem = None
                        if j < len(opcoes_imagens_files) and opcoes_imagens_files[j].filename:
                            opcao_imagem = upload_image(opcoes_imagens_files[j], 'quiz')
                            print(f"DEBUG: Upload imagem opcao {i}-{j}: {opcao_imagem}")
                        elif j < len(opcoes_imagens) and opcoes_imagens[j]:
                            opcao_imagem = opcoes_imagens[j]
                            print(f"DEBUG: URL imagem opcao {i}-{j}: {opcao_imagem}")

                        # Verificar se é a opção correta
                        is_correta = 1 if opcao_correta_idx == j else 0

                        # Feedback para esta opção
                        opcao_feedback = opcoes_feedback[j] if j < len(opcoes_feedback) else None

                        database.add_quiz_opcao(pergunta_id, opcao_texto, j, opcao_imagem, is_correta, opcao_feedback)
        
        # Salvar permissões de perfis
        perfis = request.form.getlist('perfis')
        for perfil in perfis:
            database.create_conteudo_permissao(conteudo_id, perfil, 'visualizar', session['user_id'])
        
        flash('✅ Quiz criado com sucesso!', 'success')
        return redirect(url_for('admin_conteudos'))
    
    # Buscar perfis para o formulário
    profiles = database.get_all_profiles()
    return render_template('criar_quiz.html', perfis_list=[p['slug'] for p in profiles])

@app.route('/admin/conteudos/editar/<int:conteudo_id>', methods=['GET', 'POST'])
@admin_required
def editar_conteudo(conteudo_id):
    """Edita um conteúdo existente."""
    conteudo = database.get_conteudo_by_id(conteudo_id)
    
    if not conteudo:
        flash('Conteúdo não encontrado!', 'error')
        return redirect(url_for('admin_conteudos'))
    
    if request.method == 'POST':
        titulo = request.form.get('titulo')
        ordem = request.form.get('ordem')
        ativo = 1 if request.form.get('ativo') else 0
        regra_exibicao = request.form.get('regra_exibicao')
        intervalo_acessos = request.form.get('intervalo_acessos')
        intervalo_dias = request.form.get('intervalo_dias')
        
        database.update_conteudo(
            conteudo_id=conteudo_id,
            titulo=titulo,
            ordem=int(ordem) if ordem else None,
            ativo=ativo,
            regra_exibicao=regra_exibicao,
            intervalo_acessos=int(intervalo_acessos) if intervalo_acessos else None,
            intervalo_dias=int(intervalo_dias) if intervalo_dias else None
        )
        
        # Atualizar permissões
        database.delete_conteudo_permissoes(conteudo_id)
        perfis = request.form.getlist('perfis')
        for perfil in perfis:
            database.create_conteudo_permissao(conteudo_id, perfil, 'visualizar', session['user_id'])

        # Processar baseado no tipo de conteúdo
        if conteudo['tipo'] == 'texto':
            # Atualizar telas existentes
            tela_ids = request.form.getlist('tela_id[]')
            tela_titulos = request.form.getlist('tela_titulo[]')
            tela_conteudos = request.form.getlist('tela_conteudo[]')
            tela_imagens = request.form.getlist('tela_imagem[]')
            tela_imagens_url = request.form.getlist('tela_imagem_url[]')
            tela_imagens_files = request.files.getlist('tela_imagem_file[]')

            for i, tela_id in enumerate(tela_ids):
                if tela_id.startswith('new_'):
                    # Nova tela - adicionar
                    imagem = None
                    if i < len(tela_imagens_files) and tela_imagens_files[i].filename:
                        imagem = upload_image(tela_imagens_files[i], 'conteudos')
                    elif i < len(tela_imagens_url) and tela_imagens_url[i]:
                        imagem = tela_imagens_url[i]

                    database.add_conteudo_tela(
                        conteudo_id=conteudo_id,
                        ordem=i,
                        titulo=tela_titulos[i] if i < len(tela_titulos) else None,
                        conteudo=tela_conteudos[i] if i < len(tela_conteudos) else '',
                        imagem_url=imagem
                    )
                elif tela_id.startswith('delete_'):
                    # Tela marcada para exclusão
                    tela_real_id = int(tela_id.replace('delete_', ''))
                    database.delete_conteudo_tela(tela_real_id)
                else:
                    # Tela existente - atualizar
                    imagem = None
                    if i < len(tela_imagens_files) and tela_imagens_files[i].filename:
                        imagem = upload_image(tela_imagens_files[i], 'conteudos')
                    elif i < len(tela_imagens_url) and tela_imagens_url[i]:
                        imagem = tela_imagens_url[i]
                    elif i < len(tela_imagens) and tela_imagens[i]:
                        # Manter imagem existente
                        imagem = tela_imagens[i]

                    database.update_conteudo_tela(
                        tela_id=int(tela_id),
                        titulo=tela_titulos[i] if i < len(tela_titulos) else None,
                        conteudo=tela_conteudos[i] if i < len(tela_conteudos) else '',
                        imagem_url=imagem
                    )
        elif conteudo['tipo'] == 'quiz':
            # Atualizar perguntas e opções do quiz
            perguntas_ids = request.form.getlist('pergunta_id[]')
            perguntas_texto = request.form.getlist('pergunta[]')
            perguntas_html = request.form.getlist('pergunta_html[]')
            perguntas_imagens = request.form.getlist('pergunta_imagem[]')
            perguntas_imagens_files = request.files.getlist('pergunta_imagem_file[]')
            perguntas_videos = request.form.getlist('pergunta_video[]')
            perguntas_videos_files = request.files.getlist('pergunta_video_file[]')

            perguntas_processadas = set()

            for i, pergunta_id in enumerate(perguntas_ids):
                if not perguntas_texto[i]:
                    continue

                # Verificar se permite HTML
                permite_html = i < len(perguntas_html) and perguntas_html[i] == '1'
                pergunta_texto_final = '[HTML]' + perguntas_texto[i] if permite_html else perguntas_texto[i]

                # Processar imagem da pergunta
                pergunta_imagem = None
                if i < len(perguntas_imagens_files) and perguntas_imagens_files[i].filename:
                    pergunta_imagem = upload_image(perguntas_imagens_files[i], 'quiz')
                elif i < len(perguntas_imagens) and perguntas_imagens[i]:
                    pergunta_imagem = perguntas_imagens[i]

                # Processar vídeo da pergunta
                pergunta_video = None
                if i < len(perguntas_videos_files) and perguntas_videos_files[i].filename:
                    pergunta_video = upload_video(perguntas_videos_files[i], 'quiz')
                elif i < len(perguntas_videos) and perguntas_videos[i]:
                    pergunta_video = perguntas_videos[i]

                if pergunta_id.startswith('new_'):
                    # Nova pergunta
                    nova_pergunta_id = database.add_quiz_pergunta_com_midia(
                        conteudo_id=conteudo_id,
                        ordem=i,
                        pergunta=pergunta_texto_final,
                        imagem_url=pergunta_imagem,
                        video_url=pergunta_video
                    )
                    pergunta_id_atual = nova_pergunta_id
                else:
                    # Atualizar pergunta existente
                    pergunta_id_atual = int(pergunta_id)
                    database.update_quiz_pergunta(
                        pergunta_id=pergunta_id_atual,
                        pergunta=pergunta_texto_final,
                        imagem_url=pergunta_imagem,
                        video_url=pergunta_video
                    )
                    perguntas_processadas.add(pergunta_id_atual)

                # Processar opções desta pergunta
                opcoes_ids = request.form.getlist(f'opcao_{i}_id[]')
                opcoes_texto = request.form.getlist(f'opcao_{i}[]')
                opcoes_imagens = request.form.getlist(f'opcao_{i}_imagem[]')
                opcoes_imagens_files = request.files.getlist(f'opcao_{i}_imagem_file[]')
                opcoes_feedback = request.form.getlist(f'opcao_{i}_feedback[]')
                opcao_correta_idx = request.form.get(f'opcao_{i}_correta', type=int)

                for j, opcao_id in enumerate(opcoes_ids):
                    if not opcoes_texto[j]:
                        continue

                    # Processar imagem da opção
                    opcao_imagem = None
                    if j < len(opcoes_imagens_files) and opcoes_imagens_files[j].filename:
                        opcao_imagem = upload_image(opcoes_imagens_files[j], 'quiz')
                    elif j < len(opcoes_imagens) and opcoes_imagens[j]:
                        opcao_imagem = opcoes_imagens[j]

                    # Verificar se é a opção correta
                    is_correta = 1 if opcao_correta_idx == j else 0

                    # Feedback da opção
                    opcao_feedback = opcoes_feedback[j] if j < len(opcoes_feedback) else None

                    if opcao_id.startswith('new_'):
                        # Nova opção
                        database.add_quiz_opcao(
                            pergunta_id=pergunta_id_atual,
                            opcao=opcoes_texto[j],
                            ordem=j,
                            imagem_url=opcao_imagem,
                            correta=is_correta,
                            feedback=opcao_feedback
                        )
                    else:
                        # Atualizar opção existente
                        database.update_quiz_opcao(
                            opcao_id=int(opcao_id),
                            opcao=opcoes_texto[j],
                            imagem_url=opcao_imagem,
                            correta=is_correta,
                            feedback=opcao_feedback
                        )

        flash('✅ Conteúdo atualizado com sucesso!', 'success')
        return redirect(url_for('admin_conteudos'))
    
    # Buscar telas ou perguntas do conteúdo
    permissoes = database.get_conteudo_permissoes(conteudo_id)
    permissoes_dict = [dict(p) for p in permissoes]
    profiles = database.get_all_profiles()
    
    if conteudo['tipo'] == 'texto':
        conteudo['telas'] = database.get_conteudo_telas(conteudo_id)
        return render_template('editar_conteudo.html', conteudo=conteudo, 
                               permissoes=permissoes_dict,
                               perfis_list=[p['slug'] for p in profiles])
    else:
        conteudo['perguntas'] = database.get_quiz_perguntas(conteudo_id)
        return render_template('editar_quiz.html', conteudo=conteudo,
                               permissoes=permissoes_dict,
                               perfis_list=[p['slug'] for p in profiles])

@app.route('/admin/conteudos/excluir/<int:conteudo_id>')
@admin_required
def excluir_conteudo(conteudo_id):
    """Exclui um conteúdo."""
    try:
        database.delete_conteudo(conteudo_id)
        flash('✅ Conteúdo excluído com sucesso!', 'success')
    except Exception as e:
        flash(f'❌ Erro ao excluir: {str(e)}', 'error')
    
    return redirect(url_for('admin_conteudos'))

@app.route('/admin/conteudos/duplicar/<int:conteudo_id>')
@admin_required
def duplicar_conteudo(conteudo_id):
    """Duplica um conteúdo existente."""
    try:
        novo_conteudo_id = database.duplicar_conteudo(conteudo_id, criado_por=session['user_id'])
        if novo_conteudo_id:
            flash('✅ Conteúdo duplicado com sucesso! Edite o título se necessário.', 'success')
            return redirect(url_for('editar_conteudo', conteudo_id=novo_conteudo_id))
        else:
            flash('❌ Conteúdo não encontrado!', 'error')
    except Exception as e:
        flash(f'❌ Erro ao duplicar: {str(e)}', 'error')
    
    return redirect(url_for('admin_conteudos'))

@app.route('/admin/conteudos/relatorios')
@admin_required
def relatorios_conteudos():
    """Página de relatórios de interações com conteúdos."""
    conteudo_id = request.args.get('conteudo_id', type=int)
    usuario_id = request.args.get('usuario_id', type=int)
    tipo_acao = request.args.get('tipo_acao')
    
    interacoes = database.get_interacoes_conteudo(conteudo_id, usuario_id, tipo_acao)
    conteudos = database.get_conteudos()
    usuarios = database.get_all_users()
    
    return render_template('relatorios_conteudos.html', 
                         interacoes=interacoes, 
                         conteudos=conteudos, 
                         usuarios=usuarios,
                         conteudo_id=conteudo_id,
                         usuario_id=usuario_id,
                         tipo_acao=tipo_acao)

@app.route('/admin/conteudos/visualizar/<int:conteudo_id>')
@admin_required
def visualizar_conteudo_admin(conteudo_id):
    """Visualiza um conteúdo como se fosse o aluno (modo admin)."""
    # Buscar conteúdo completo
    conteudo = database.get_conteudo_by_id(conteudo_id)
    
    if not conteudo:
        flash('Conteúdo não encontrado!', 'error')
        return redirect(url_for('admin_conteudos'))
    
    # Buscar telas ou perguntas
    if conteudo['tipo'] == 'texto':
        conteudo['telas'] = database.get_conteudo_telas(conteudo_id)
    elif conteudo['tipo'] == 'quiz':
        conteudo['perguntas'] = database.get_quiz_perguntas(conteudo_id)
        # Buscar opções para cada pergunta
        for pergunta in conteudo['perguntas']:
            pergunta['opcoes'] = database.get_quiz_opcoes(pergunta['id'])
    
    # Renderizar template de visualização (similar ao do aluno)
    return render_template('exibir_conteudo_admin.html', 
                       conteudo=conteudo, 
                       indice=0, 
                       total=1,
                       modo_admin=True)

@app.route('/admin/conteudos/relatorio-quiz/<int:conteudo_id>')
@admin_required
def relatorio_quiz(conteudo_id):
    """Relatório detalhado de respostas de um quiz."""
    conteudo = database.get_conteudo_by_id(conteudo_id)
    
    if not conteudo or conteudo['tipo'] != 'quiz':
        flash('Quiz não encontrado!', 'error')
        return redirect(url_for('relatorios_conteudos'))
    
    respostas = database.get_respostas_quiz(conteudo_id)
    perguntas = database.get_quiz_perguntas(conteudo_id)
    
    return render_template('relatorio_quiz.html', 
                         conteudo=conteudo,
                         respostas=respostas,
                         perguntas=perguntas)

# ===== ROTAS PARA USUÁRIOS (EXIBIÇÃO DE CONTEÚDOS) =====

@app.route('/conteudos')
@login_required
def exibir_conteudos():
    """Exibe conteúdos pendentes para o usuário após login."""
    usuario_id = session['user_id']
    
    # Registrar este acesso
    database.registrar_acesso_usuario(usuario_id)
    
    # Buscar conteúdos que devem ser exibidos
    conteudos = database.get_conteudos_para_exibir(usuario_id)
    
    if not conteudos:
        # Se não houver conteúdos, redirecionar para o dashboard
        return redirect(url_for('dashboard'))
    
    # Registrar visualização do primeiro conteúdo
    if conteudos:
        database.registrar_interacao(
            usuario_id=usuario_id,
            conteudo_id=conteudos[0]['id'],
            tipo_acao='visualizou'
        )
    
    return render_template('exibir_conteudos.html', conteudos=conteudos, indice=0)

@app.route('/conteudos/proximo', methods=['POST'])
@login_required
def proximo_conteudo():
    """Avança para o próximo conteúdo ou tela."""
    usuario_id = session['user_id']
    conteudo_id = request.form.get('conteudo_id', type=int)
    tela_id = request.form.get('tela_id', type=int)
    pergunta_id = request.form.get('pergunta_id', type=int)
    resposta = request.form.get('resposta')
    opcao_id = request.form.get('opcao_id', type=int)
    indice = request.form.get('indice', 0, type=int)
    acao = request.form.get('acao')  # 'avancar' ou 'concluir'
    
    # Registrar interação
    if pergunta_id and resposta:
        # É uma resposta de quiz: registrar 'respondeu'
        database.registrar_interacao(
            usuario_id=usuario_id,
            conteudo_id=conteudo_id,
            pergunta_id=pergunta_id,
            tipo_acao='respondeu',
            resposta_dada=resposta,
            opcao_id=opcao_id
        )
        # Se escolheu uma opção, verificar se é correta e marcar conclusão apenas nesse caso
        try:
            if opcao_id:
                opc = database.get_quiz_opcao(opcao_id)
                if opc and int(opc.get('correta', 0)) == 1:
                    if not database.usuario_viu_conteudo(usuario_id, conteudo_id):
                        database.registrar_interacao(
                            usuario_id=usuario_id,
                            conteudo_id=conteudo_id,
                            pergunta_id=pergunta_id,
                            tipo_acao='concluiu',
                            resposta_dada=resposta,
                            opcao_id=opcao_id
                        )
        except Exception:
            # Em caso de erro na verificação, não bloquear a experiência do usuário
            pass
    elif acao == 'avancar':
        database.registrar_interacao(
            usuario_id=usuario_id,
            conteudo_id=conteudo_id,
            tela_id=tela_id,
            tipo_acao='avancou'
        )
    elif acao == 'concluir':
        # Permitir marcação de conclusão manual também por alunos (quando acionarem)
        # Evitar duplicidade: só registrar se ainda não houver 'concluiu'
        if not database.usuario_viu_conteudo(usuario_id, conteudo_id):
            database.registrar_interacao(
                usuario_id=usuario_id,
                conteudo_id=conteudo_id,
                tela_id=tela_id,
                pergunta_id=pergunta_id,
                tipo_acao='concluiu',
                resposta_dada=resposta,
                opcao_id=opcao_id
            )
    
    # Buscar próximos conteúdos
    conteudos = database.get_conteudos_para_exibir(usuario_id)
    
    if indice + 1 < len(conteudos):
        # Ainda há mais conteúdos
        return render_template('exibir_conteudos.html', conteudos=conteudos, indice=indice + 1)
    else:
        # Todos os conteúdos foram exibidos
        flash('Você concluiu todos os conteúdos!', 'success')
        return redirect(url_for('dashboard'))


@app.route('/meus_quizzes')
@login_required
def meus_quizzes():
    """Lista todos os quizzes disponíveis para o perfil do usuário e mostra status."""
    usuario_id = session['user_id']
    user = database.get_user_by_id(usuario_id)

    # Buscar todos os conteúdos do tipo quiz ativos
    todos_quizzes = database.get_conteudos(ativo=1, tipo='quiz')

    quizzes = []
    for c in todos_quizzes:
        # Verificar permissão para o perfil/turma do usuário
        if not database.check_conteudo_permissao(c['id'], user['perfil'], user.get('turma')):
            continue

        ja_concluiu = database.usuario_viu_conteudo(usuario_id, c['id'])
        ultima = database.get_data_ultima_visualizacao(usuario_id, c['id'])
        perguntas = database.get_quiz_perguntas(c['id'])

        quizzes.append({
            'id': c['id'],
            'titulo': c['titulo'],
            'ordem': c.get('ordem', 0),
            'ja_concluiu': ja_concluiu,
            'ultima_visualizacao': ultima,
            'n_perguntas': len(perguntas)
        })

    # Contadores para exibição rápida
    total_quizzes = len(quizzes)
    pending_quizzes = sum(1 for q in quizzes if not q['ja_concluiu'])

    return render_template('meus_quizzes.html', quizzes=quizzes, user=user,
                           total_quizzes=total_quizzes, pending_quizzes=pending_quizzes)


@app.route('/quiz/<int:conteudo_id>')
@login_required
def acessar_quiz(conteudo_id):
    """Permite ao usuário acessar um quiz (se tiver permissão) e registra visualização."""
    usuario_id = session['user_id']
    user = database.get_user_by_id(usuario_id)

    conteudo = database.get_conteudo_by_id(conteudo_id)
    if not conteudo or conteudo.get('tipo') != 'quiz':
        flash('Quiz não encontrado.', 'error')
        return redirect(url_for('meus_quizzes'))

    # Verificar permissão
    if not database.check_conteudo_permissao(conteudo_id, user['perfil'], user.get('turma')):
        flash('Você não tem permissão para visualizar este quiz.', 'error')
        return redirect(url_for('meus_quizzes'))

    # Buscar perguntas e opções
    conteudo['perguntas'] = database.get_quiz_perguntas(conteudo_id)
    for pergunta in conteudo['perguntas']:
        pergunta['opcoes'] = database.get_quiz_opcoes(pergunta['id'])

    # Registrar interação de visualização
    database.registrar_interacao(
        usuario_id=usuario_id,
        conteudo_id=conteudo_id,
        tipo_acao='visualizou'
    )

    # Reaproveitar o template de exibição de conteúdos (lista com índice 0)
    return render_template('exibir_conteudos.html', conteudos=[conteudo], indice=0)

# ===== TRATAMENTO DE ERROS =====

@app.errorhandler(404)
def not_found(e):
    """Página não encontrada."""
    return render_template('login.html', error='Página não encontrada!'), 404

@app.errorhandler(500)
def server_error(e):
    """Erro interno do servidor."""
    return render_template('login.html', error='Erro interno do servidor!'), 500


@app.route('/admin/quizzes', methods=['GET', 'POST'])
@admin_required
def admin_quizzes():
    """Tela administrativa para buscar um aluno por login e listar seus quizzes."""
    if request.method == 'POST':
        login = request.form.get('login')

        if not login:
            flash('Informe o login do aluno.', 'error')
            return render_template('admin_quizzes.html', user=None)

        user = database.get_user_by_login(login)
        if not user:
            flash('Usuário não encontrado.', 'error')
            return render_template('admin_quizzes.html', user=None)

        return redirect(url_for('admin_quizzes_user', user_id=user['id']))

    return render_template('admin_quizzes.html', user=None)


@app.route('/admin/quizzes/user/<int:user_id>')
@admin_required
def admin_quizzes_user(user_id):
    """Mostra todos os quizzes disponíveis para um usuário específico com status."""
    user = database.get_user_by_id(user_id)
    if not user:
        flash('Usuário não encontrado.', 'error')
        return redirect(url_for('admin_quizzes'))

    todos_quizzes = database.get_conteudos(ativo=1, tipo='quiz')
    quizzes = []
    for c in todos_quizzes:
        # Verificar permissão para o perfil/turma do usuário
        if not database.check_conteudo_permissao(c['id'], user['perfil'], user.get('turma')):
            continue

        ja_concluiu = database.usuario_viu_conteudo(user_id, c['id'])
        ultima = database.get_data_ultima_visualizacao(user_id, c['id'])

        quizzes.append({
            'id': c['id'],
            'titulo': c['titulo'],
            'ordem': c.get('ordem', 0),
            'ja_concluiu': ja_concluiu,
            'ultima_visualizacao': ultima
        })

    return render_template('admin_quizzes.html', user=user, quizzes=quizzes)


@app.route('/admin/quizzes/complete', methods=['POST'])
@admin_required
def admin_complete_quiz():
    """Marca um quiz como concluído para um usuário (feito pelo admin)."""
    user_id = request.form.get('user_id', type=int)
    conteudo_id = request.form.get('conteudo_id', type=int)

    if not user_id or not conteudo_id:
        flash('Parâmetros inválidos.', 'error')
        return redirect(request.referrer or url_for('admin_quizzes'))

    database.registrar_interacao(
        usuario_id=user_id,
        conteudo_id=conteudo_id,
        tipo_acao='concluiu'
    )

    flash('Quiz marcado como concluído para o usuário.', 'success')
    return redirect(url_for('admin_quizzes_user', user_id=user_id))

# ===== FUNÇÕES DE UPLOAD DE IMAGENS =====

def allowed_image(filename):
    """Verifica se a extensão do arquivo é permitida para imagem."""
    return '.' in filename and \
           os.path.splitext(filename)[1].lower() in ALLOWED_IMAGE_EXTS

def allowed_video(filename):
    """Verifica se a extensão do arquivo é permitida para vídeo."""
    return '.' in filename and \
           os.path.splitext(filename)[1].lower() in ALLOWED_VIDEO_EXTS

def upload_image(file, folder='conteudos'):
    """Faz upload de uma imagem e retorna o caminho relativo."""
    if file and allowed_image(file.filename):
        filename = secure_filename(file.filename)
        # Adicionar timestamp para evitar conflitos
        from datetime import datetime
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S_')
        filename = timestamp + filename
        
        folder_path = os.path.join(UPLOAD_ROOT, folder)
        os.makedirs(folder_path, exist_ok=True)
        
        file_path = os.path.join(folder_path, filename)
        file.save(file_path)
        
        # Retornar caminho relativo para usar no template
        return f'/uploads/{folder}/{filename}'
    return None

def upload_video(file, folder='conteudos'):
    """Faz upload de um vídeo e retorna o caminho relativo."""
    if file and allowed_video(file.filename):
        filename = secure_filename(file.filename)
        # Adicionar timestamp para evitar conflitos
        from datetime import datetime
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S_')
        filename = timestamp + filename
        
        folder_path = os.path.join(UPLOAD_ROOT, folder)
        os.makedirs(folder_path, exist_ok=True)
        
        file_path = os.path.join(folder_path, filename)
        file.save(file_path)
        
        # Retornar caminho relativo para usar no template
        return f'/uploads/{folder}/{filename}'
    return None

@app.route('/uploads/<path:folder>/<path:filename>')
def uploaded_file(folder, filename):
    """Serve arquivos de upload."""
    try:
        return send_from_directory(os.path.join(UPLOAD_ROOT, folder), filename)
    except:
        return "Arquivo não encontrado", 404

@app.route('/upload_imagem', methods=['POST'])
@login_required
def upload_imagem():
    """Endpoint para upload de imagens via AJAX."""
    if 'file' not in request.files:
        return jsonify({'error': 'Nenhum arquivo enviado'}), 400
    
    file = request.files['file']
    folder = request.form.get('folder', 'conteudos')
    
    if file.filename == '':
        return jsonify({'error': 'Nenhum arquivo selecionado'}), 400
    
    image_path = upload_image(file, folder)
    if image_path:
        return jsonify({
            'success': True,
            'url': '/' + image_path
        })
    else:
        return jsonify({'error': 'Tipo de arquivo não permitido'}), 400

@app.route('/upload_video', methods=['POST'])
@login_required
def upload_video_endpoint():
    """Endpoint para upload de vídeos via AJAX."""
    if 'file' not in request.files:
        return jsonify({'error': 'Nenhum arquivo enviado'}), 400
    
    file = request.files['file']
    folder = request.form.get('folder', 'conteudos')
    
    if file.filename == '':
        return jsonify({'error': 'Nenhum arquivo selecionado'}), 400
    
    video_path = upload_video(file, folder)
    if video_path:
        return jsonify({
            'success': True,
            'url': '/' + video_path
        })
    else:
        return jsonify({'error': 'Tipo de arquivo não permitido'}), 400

# ===== ROTAS DE CRONOGRAMA =====

@app.route('/admin/cronogramas')
@admin_required
def admin_cronogramas():
    """Lista todos os cronogramas."""
    cronogramas = database.get_all_cronogramas()
    # Converter objetos Row para dicionários para serialização JSON
    cronogramas_dict = [dict(cronograma) for cronograma in cronogramas] if cronogramas else []
    return render_template('admin_cronogramas.html', cronogramas=cronogramas_dict)

@app.route('/admin/cronogramas/novo', methods=['GET', 'POST'])
@admin_required
def criar_cronograma():
    """Cria um novo cronograma."""
    if request.method == 'POST':
        titulo = request.form.get('titulo')
        descricao = request.form.get('descricao')
        data_inicio = request.form.get('data_inicio')
        duracao_total = int(request.form.get('duracao_total', 0))
        
        cronograma_id = database.create_cronograma(
            titulo, descricao, data_inicio, duracao_total, session['user_id']
        )
        
        # Adicionar permissões
        perfis = request.form.getlist('perfis')
        turmas_todas = request.form.getlist('turmas')  # "todas_VIVO1", "todas_instrutor", etc.
        turmas_excluir = request.form.getlist('turmas_excluir')  # "EXCLUIR_turma_xyz"
        
        # Adicionar permissões de perfis
        for perfil in perfis:
            database.create_cronograma_permissao(cronograma_id, perfil, session['user_id'])
        
        # Adicionar permissões de "todas as turmas" por perfil
        for turma_todas in turmas_todas:
            if turma_todas.startswith('todas_'):
                database.create_cronograma_permissao(cronograma_id, turma_todas, session['user_id'])
        
        # Adicionar exclusões específicas (para controle fino)
        for turma_excluir in turmas_excluir:
            if turma_excluir.startswith('EXCLUIR_'):
                database.create_cronograma_permissao(cronograma_id, turma_excluir, session['user_id'])
        
        flash('✅ Cronograma criado com sucesso!', 'success')
        return redirect(url_for('admin_cronogramas'))
    
    profiles = database.get_all_profiles()
    turmas = database.get_all_turmas()
    turmas_por_perfil = database.get_turmas_por_perfil()
    profiles_list = [p['slug'] for p in profiles]  # Extrair apenas os slugs para compatibilidade
    return render_template('criar_cronograma.html', profiles_list=profiles_list, turmas=turmas, turmas_por_perfil=turmas_por_perfil)

@app.route('/admin/cronogramas/salvar-ordem', methods=['POST'])
@admin_required
def salvar_ordem_cronogramas():
    """Salva a nova ordem dos cronogramas."""
    try:
        import json
        ordens = json.loads(request.data)
        
        # Reordenar cronogramas no banco de dados
        database.reordenar_cronogramas(ordens)
        
        return jsonify({'success': True})
    except Exception as e:
        print(f"Erro ao salvar ordem dos cronogramas: {e}")
        return jsonify({'success': False, 'error': str(e)})

@app.route('/admin/cronogramas/editar/<int:cronograma_id>', methods=['GET', 'POST'])
@admin_required
def editar_cronograma(cronograma_id):
    """Edita um cronograma existente."""
    cronograma = database.get_cronograma_by_id(cronograma_id)
    
    if not cronograma:
        flash('❌ Cronograma não encontrado!', 'error')
        return redirect(url_for('admin_cronogramas'))
    
    if request.method == 'POST':
        titulo = request.form.get('titulo')
        descricao = request.form.get('descricao')
        data_inicio = request.form.get('data_inicio')
        duracao_total = int(request.form.get('duracao_total', 0))
        
        database.update_cronograma(cronograma_id, titulo, descricao, data_inicio, duracao_total)
        
        # Atualizar permissões
        database.delete_cronograma_permissoes(cronograma_id)
        
        perfis = request.form.getlist('perfis')
        turmas_todas = request.form.getlist('turmas')  # "todas_VIVO1", "todas_instrutor", etc.
        turmas_excluir = request.form.getlist('turmas_excluir')  # "EXCLUIR_turma_xyz"
        
        # Adicionar permissões de perfis
        for perfil in perfis:
            database.create_cronograma_permissao(cronograma_id, perfil, session['user_id'])
        
        # Adicionar permissões de "todas as turmas" por perfil
        for turma_todas in turmas_todas:
            if turma_todas.startswith('todas_'):
                database.create_cronograma_permissao(cronograma_id, turma_todas, session['user_id'])
        
        # Adicionar exclusões específicas (para controle fino)
        for turma_excluir in turmas_excluir:
            if turma_excluir.startswith('EXCLUIR_'):
                database.create_cronograma_permissao(cronograma_id, turma_excluir, session['user_id'])
        
        flash('✅ Cronograma atualizado com sucesso!', 'success')
        return redirect(url_for('admin_cronogramas'))
    
    tarefas = database.get_cronograma_tarefas(cronograma_id)
    
    # Carregar descrições adicionais para cada tarefa
    tarefas_com_descricoes = []
    for tarefa in tarefas:
        tarefa_dict = dict(tarefa)
        # Buscar e converter descrições adicionais para dicionários
        descricoes = database.get_cronograma_tarefa_descricoes(tarefa['id'])
        tarefa_dict['descricoes_adicionais'] = [dict(desc) for desc in descricoes]
        tarefas_com_descricoes.append(tarefa_dict)
    
    permissoes = database.get_cronograma_permissoes(cronograma_id)
    profiles = database.get_all_profiles()
    
    # DEBUG
    print(f"DEBUG: Profiles encontrados: {profiles}")
    print(f"DEBUG: Quantidade de profiles: {len(profiles) if profiles else 0}")
    
    # Converter objetos Row para dicionários para serialização JSON
    tarefas_dict = [dict(tarefa) for tarefa in tarefas] if tarefas else []
    permissoes_dict = [dict(permissao) for permissao in permissoes] if permissoes else []
    
    # Obter todas as turmas para o formulário
    turmas = database.get_all_turmas()
    turmas_por_perfil = database.get_turmas_por_perfil()
    
    return render_template('editar_cronograma.html', 
                         cronograma=cronograma, 
                         tarefas=tarefas_com_descricoes, 
                         permissoes=permissoes_dict,
                         perfis_list=[p['slug'] for p in profiles],  # Extrair apenas os slugs
                         turmas=turmas,
                         turmas_por_perfil=turmas_por_perfil)

@app.route('/admin/cronogramas/<int:cronograma_id>/categoria/novo', methods=['GET', 'POST'])
@admin_required
def criar_cronograma_categoria(cronograma_id):
    """Cria uma nova categoria/jornada no cronograma."""
    cronograma = database.get_cronograma_by_id(cronograma_id)
    
    if not cronograma:
        flash('❌ Cronograma não encontrado!', 'error')
        return redirect(url_for('admin_cronogramas'))
    
    if request.method == 'POST':
        titulo = request.form.get('titulo')
        descricao = request.form.get('descricao')
        cor = request.form.get('cor', '#007bff')
        ordem = int(request.form.get('ordem', 0))
        
        categoria_id = database.create_cronograma_categoria(
            cronograma_id, titulo, descricao, ordem, cor, session['user_id']
        )
        
        flash('✅ Categoria criada com sucesso!', 'success')
        return redirect(url_for('editar_cronograma', cronograma_id=cronograma_id))
    
    return render_template('criar_categoria_cronograma.html', cronograma=cronograma)

@app.route('/admin/cronogramas/categoria/<int:categoria_id>/editar', methods=['GET', 'POST'])
@admin_required
def editar_cronograma_categoria(categoria_id):
    """Edita uma categoria de cronograma."""
    categoria = database.get_cronograma_categoria_by_id(categoria_id)
    
    if not categoria:
        flash('❌ Categoria não encontrada!', 'error')
        return redirect(url_for('admin_cronogramas'))
    
    if request.method == 'POST':
        titulo = request.form.get('titulo')
        descricao = request.form.get('descricao')
        cor = request.form.get('cor', '#007bff')
        ordem = int(request.form.get('ordem', 0))
        
        database.update_cronograma_categoria(categoria_id, titulo, descricao, ordem, cor)
        
        flash('✅ Categoria atualizada com sucesso!', 'success')
        return redirect(url_for('editar_cronograma', cronograma_id=categoria['cronograma_id']))
    
    return render_template('editar_categoria_cronograma.html', categoria=categoria)

@app.route('/admin/cronogramas/categoria/<int:categoria_id>/excluir', methods=['POST'])
@admin_required
def excluir_cronograma_categoria(categoria_id):
    """Exclui uma categoria de cronograma."""
    categoria = database.get_cronograma_categoria_by_id(categoria_id)
    
    if not categoria:
        flash('❌ Categoria não encontrada!', 'error')
        return redirect(url_for('admin_cronogramas'))
    
    database.delete_cronograma_categoria(categoria_id)
    
    flash('✅ Categoria excluída com sucesso!', 'success')
    return redirect(url_for('editar_cronograma', cronograma_id=categoria['cronograma_id']))

@app.route('/admin/cronogramas/<int:cronograma_id>/categorias/reordenar', methods=['POST'])
@admin_required
def reordenar_cronograma_categorias(cronograma_id):
    """Reordena as categorias de um cronograma."""
    try:
        categoria_ordens = {}
        for key, value in request.form.items():
            if key.startswith('categoria_'):
                categoria_id = key.replace('categoria_', '')
                categoria_ordens[int(categoria_id)] = int(value)
        
        database.reorder_cronograma_categorias(categoria_ordens)
        flash('✅ Categorias reordenadas com sucesso!', 'success')
    except Exception as e:
        flash('❌ Erro ao reordenar categorias!', 'error')
    
    return redirect(url_for('editar_cronograma', cronograma_id=cronograma_id))

@app.route('/admin/cronogramas/tarefa', methods=['POST'])
@admin_required
def criar_tarefa():
    """Cria uma nova tarefa no cronograma."""
    cronograma_id = int(request.form.get('cronograma_id', 0))
    titulo = request.form.get('titulo')
    descricao = request.form.get('descricao')
    tipo = request.form.get('tipo')
    ordem = int(request.form.get('ordem', 0))
    duracao = int(request.form.get('duracao', 0))
    inicio_em = int(request.form.get('inicio_em', 0))
    cor = request.form.get('cor', '#007bff')
    
    database.create_cronograma_tarefa(cronograma_id, titulo, descricao, tipo, ordem, duracao, inicio_em, cor)
    
    flash('✅ Tarefa criada com sucesso!', 'success')
    return redirect(url_for('editar_cronograma', cronograma_id=cronograma_id))

@app.route('/admin/cronogramas/tarefa/<int:tarefa_id>/editar', methods=['GET', 'POST'])
@admin_required
def editar_tarefa(tarefa_id):
    """Edita uma tarefa existente do cronograma."""
    tarefa = database.get_cronograma_tarefa_by_id(tarefa_id)
    
    if not tarefa:
        flash('❌ Tarefa não encontrada!', 'error')
        return redirect(url_for('admin_cronogramas'))
    
    if request.method == 'POST':
        titulo = request.form.get('titulo')
        descricao = request.form.get('descricao')
        tipo = request.form.get('tipo')
        ordem = int(request.form.get('ordem', 0))
        duracao = int(request.form.get('duracao', 0))
        inicio_em = int(request.form.get('inicio_em', 0))
        cor = request.form.get('cor', '#007bff')
        
        # Atualizar dados principais da tarefa
        database.update_cronograma_tarefa(tarefa_id, titulo, descricao, tipo, ordem, duracao, inicio_em, cor)
        
        # Processar descrições adicionais
        descricoes_existentes = database.get_cronograma_tarefa_descricoes(tarefa_id)
        descricoes_existentes_ids = [d['id'] for d in descricoes_existentes]
        
        # Atualizar descrições existentes
        for desc in descricoes_existentes:
            campo_nome = f'descricao_adicional_{desc["id"]}'
            if campo_nome in request.form:
                novo_texto = request.form.get(campo_nome, '').strip()
                if novo_texto:
                    database.update_cronograma_tarefa_descricao(desc['id'], novo_texto)
                else:
                    # Se estiver vazio, remover
                    database.delete_cronograma_tarefa_descricao(desc['id'])
            else:
                # Se não veio no form, remover
                database.delete_cronograma_tarefa_descricao(desc['id'])
        
        # Adicionar novas descrições
        for key, value in request.form.items():
            if key.startswith('nova_descricao_') and value.strip():
                database.create_cronograma_tarefa_descricao(tarefa_id, value.strip())
        
        flash('✅ Tarefa atualizada com sucesso!', 'success')
        return redirect(url_for('editar_cronograma', cronograma_id=tarefa['cronograma_id']))
    
    # Carregar descrições adicionais para exibir no formulário
    descricoes_adicionais = database.get_cronograma_tarefa_descricoes(tarefa_id)
    
    return render_template('editar_tarefa.html', tarefa=tarefa, descricoes_adicionais=descricoes_adicionais)

@app.route('/admin/cronogramas/tarefa/<int:tarefa_id>/excluir', methods=['POST'])
@admin_required
def excluir_tarefa(tarefa_id):
    """Exclui uma tarefa do cronograma."""
    tarefa = database.get_cronograma_tarefa_by_id(tarefa_id)
    if tarefa:
        database.delete_cronograma_tarefa(tarefa_id)
        flash('✅ Tarefa excluída com sucesso!', 'success')
    return redirect(url_for('editar_cronograma', cronograma_id=tarefa['cronograma_id']))

@app.route('/admin/cronogramas/<int:cronograma_id>/excluir', methods=['POST'])
@admin_required
def excluir_cronograma(cronograma_id):
    """Exclui um cronograma."""
    database.delete_cronograma(cronograma_id)
    flash('✅ Cronograma excluído com sucesso!', 'success')
    return redirect(url_for('admin_cronogramas'))

@app.route('/cronogramas')
@login_required
def listar_cronogramas():
    """Lista os cronogramas que o usuário pode visualizar."""
    user = database.get_user_by_id(session['user_id'])
    cronogramas = database.get_cronogramas_usuario_pode_ver(user['perfil'], user['turma'])
    # Converter objetos Row para dicionários para serialização JSON
    cronogramas_dict = [dict(cronograma) for cronograma in cronogramas] if cronogramas else []
    return render_template('listar_cronogramas.html', cronogramas=cronogramas_dict)

@app.route('/cronogramas/<int:cronograma_id>')
@login_required
def visualizar_cronograma(cronograma_id):
    """Visualiza um cronograma específico."""
    user = database.get_user_by_id(session['user_id'])
    
    # Verificar permissão
    if not database.check_cronograma_permissao(cronograma_id, user['perfil'], user['turma']):
        flash('❌ Você não tem permissão para visualizar este cronograma!', 'error')
        return redirect(url_for('listar_cronogramas'))
    
    cronograma = database.get_cronograma_by_id(cronograma_id)
    if not cronograma:
        flash('❌ Cronograma não encontrado!', 'error')
        return redirect(url_for('listar_cronogramas'))
    
    tarefas = database.get_tarefas_progresso(user['id'], cronograma_id)
    # Converter objetos Row para dicionários para serialização JSON
    tarefas_dict = [dict(tarefa) for tarefa in tarefas] if tarefas else []
    
    return render_template('visualizar_cronograma.html', 
                         cronograma=cronograma, 
                         tarefas=tarefas_dict)

@app.route('/cronogramas/tarefa/<int:tarefa_id>/concluir', methods=['POST'])
@login_required
def concluir_tarefa(tarefa_id):
    """Marca uma tarefa como concluída para o usuário."""
    observacoes = request.form.get('observacoes')
    database.marcar_tarefa_concluida(session['user_id'], tarefa_id, observacoes)
    flash('✅ Tarefa marcada como concluída!', 'success')
    
    # Redirecionar de volta para o cronograma
    tarefa = database.get_cronograma_tarefa_by_id(tarefa_id)
    if tarefa:
        return redirect(url_for('visualizar_cronograma', cronograma_id=tarefa['cronograma_id']))
    
    return redirect(url_for('listar_cronogramas'))

# ===== ROTAS DO SISTEMA SAP =====

@app.route('/admin/sap')
@admin_required
def admin_sap():
    """Página para gerenciar credenciais SAP dos usuários."""
    try:
        users = database.get_all_users_with_sap()
        return render_template('admin_sap.html', users=users)
    except Exception as e:
        print(f"DEBUG - Erro ao carregar dados SAP: {e}")
        flash(f'Erro ao carregar dados SAP: {str(e)}', 'error')
        return redirect(url_for('admin'))

@app.route('/admin/sap/upload', methods=['POST'])
@admin_required
def upload_sap_excel():
    """Processa upload de arquivo Excel com dados SAP."""
    try:
        if 'file' not in request.files:
            flash('Nenhum arquivo selecionado!', 'error')
            return redirect(url_for('admin_sap'))
        
        file = request.files['file']
        
        if file.filename == '':
            flash('Nenhum arquivo selecionado!', 'error')
            return redirect(url_for('admin_sap'))
        
        # Verificar extensão
        allowed_extensions = {'xlsx', 'xls'}
        if not file.filename.rsplit('.', 1)[1].lower() in allowed_extensions:
            flash('Apenas arquivos Excel (.xlsx, .xls) são permitidos!', 'error')
            return redirect(url_for('admin_sap'))
        
        # Salvar arquivo temporariamente
        import tempfile
        import os
        
        temp_dir = tempfile.gettempdir()
        file_path = os.path.join(temp_dir, file.filename)
        file.save(file_path)
        
        # Processar arquivo
        result = database.process_sap_excel_upload(file_path)
        
        # Remover arquivo temporário
        os.remove(file_path)
        
        if result['success']:
            flash(f'Arquivo processado com sucesso! {result["processed"]} registros processados, {result["updated"]} atualizados, {result["created"]} novos.', 'success')
            
            # Mostrar detalhes se houver
            if result['not_found']:
                flash(f'Usuários não encontrados: {", ".join(result["not_found"])}', 'warning')
            
            if result['errors']:
                flash(f'Erros durante o processamento: {"; ".join(result["errors"])}', 'warning')
        else:
            flash(f'Erro ao processar arquivo: {result["error"]}', 'error')
        
        return redirect(url_for('admin_sap'))
        
    except Exception as e:
        print(f"DEBUG - Erro no upload SAP: {e}")
        flash(f'Erro ao processar arquivo: {str(e)}', 'error')
        return redirect(url_for('admin_sap'))

@app.route('/admin/sap/update', methods=['POST'])
@admin_required
def update_user_sap():
    """Atualiza credenciais SAP de um usuário específico."""
    try:
        user_id = int(request.form.get('user_id', 0))
        login_sap = request.form.get('login_sap', '').strip() or None
        senha_sap = request.form.get('senha_sap', '').strip() or None
        
        if not login_sap and not senha_sap:
            flash('Pelo menos um campo (Login SAP ou Senha SAP) deve ser preenchido!', 'error')
            return redirect(url_for('admin_sap'))
        
        database.create_or_update_user_sap(user_id, login_sap, senha_sap)
        flash('Credenciais SAP atualizadas com sucesso!', 'success')
        
        return redirect(url_for('admin_sap'))
        
    except Exception as e:
        print(f"DEBUG - Erro ao atualizar SAP: {e}")
        flash(f'Erro ao atualizar credenciais SAP: {str(e)}', 'error')
        return redirect(url_for('admin_sap'))

@app.route('/admin/sap/delete/<int:user_id>', methods=['POST'])
@admin_required
def delete_user_sap(user_id):
    """Remove as credenciais SAP de um usuário."""
    try:
        database.delete_user_sap(user_id)
        flash('Credenciais SAP removidas com sucesso!', 'success')
        return redirect(url_for('admin_sap'))
        
    except Exception as e:
        print(f"DEBUG - Erro ao excluir SAP: {e}")
        flash(f'Erro ao remover credenciais SAP: {str(e)}', 'error')
        return redirect(url_for('admin_sap'))

@app.route('/admin/sap/download-modelo')
@admin_required
def download_sap_modelo():
    """Gera e baixa uma planilha modelo para upload SAP."""
    try:
        import pandas as pd
        import io
        
        # Criar DataFrame de exemplo
        data = {
            'login': ['joao.silva', 'maria.santos', 'pedro.fernandes'],
            'login_sap': ['JSAP001', 'MSAP002', 'PSAP003'],
            'senha_sap': ['123456', '789012', '345678']
        }
        
        df = pd.DataFrame(data)
        
        # Criar buffer em memória
        output = io.BytesIO()
        
        # Salvar como Excel (versão compatível)
        df.to_excel(output, index=False, sheet_name='Modelo SAP', engine='openpyxl')
        
        output.seek(0)
        
        # Criar resposta para download
        from flask import send_file
        return send_file(
            output,
            as_attachment=True,
            download_name='modelo_sap.xlsx',
            mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
        )
        
    except Exception as e:
        print(f"DEBUG - Erro ao gerar modelo SAP: {e}")
        flash(f'Erro ao gerar planilha modelo: {str(e)}', 'error')
        return redirect(url_for('admin_sap'))

# ===== CONFIGURAÇÃO PARA RODAR =====

if __name__ == '__main__':
    # Verificar se o banco de dados existe
    if not os.path.exists('database.db'):
        database.init_db()
    
    # Rodar o servidor
    print('=' * 50)
    print('🚀 Sistema iniciado com sucesso!')
    print('=' * 50)
    print('📍 Acesse em: http://localhost:8000')
    print('=' * 50)
    print('Abra o navegador e faça login.')
    print('=' * 50)
    
    port = int(os.environ.get("PORT", 8000))
app.run(host="0.0.0.0", port=port)
