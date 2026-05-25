
import sqlite3
import hashlib
import os
import re
from datetime import datetime
from collections import defaultdict
from zoneinfo import ZoneInfo
from contextlib import contextmanager

def slugify(text):
    """Função simples para criar slug a partir de texto."""
    # Converter para minúsculas
    text = text.lower()
    # Remover caracteres especiais, manter apenas letras, números e hífens
    text = re.sub(r'[^\w\s-]', '', text)
    # Substituir espaços e underscores por hífens
    text = re.sub(r'[\s_]+', '-', text)
    # Remover hífens duplicados
    text = re.sub(r'-+', '-', text)
    # Remover hífens do início e fim
    text = text.strip('-')
    return text

DB_PATH = 'database.db'
TIMEZONE_BR = ZoneInfo('America/Sao_Paulo')

DEFAULT_ADMIN = {
    'nome_completo': 'Rafael Pinho',
    'login': 'RafaelPinho',
    'senha': '@21314100',
    'perfil': 'admin',
    'turma': 'ADMIN'
}
DEFAULT_PROFILES = [
    {'slug': 'admin', 'nome': 'Admin', 'is_restricted': 1},
    {'slug': 'instrutor', 'nome': 'Instrutor', 'is_restricted': 1}
]

# ===== FUNÇÕES DE DATA/HORA BRASILEIRA =====

def get_current_datetime_br():
    """Retorna data/hora atual no timezone de São Paulo."""
    return datetime.now(TIMEZONE_BR)

def format_date_br(date_obj):
    """Formata data no padrão DD/MM/AAAA."""
    if isinstance(date_obj, str):
        try:
            date_obj = datetime.fromisoformat(date_obj.replace('Z', '+00:00'))
        except:
            return date_obj
    if isinstance(date_obj, datetime):
        # Converter para timezone brasileiro se necessário
        if date_obj.tzinfo is None:
            date_obj = date_obj.replace(tzinfo=TIMEZONE_BR)
        else:
            date_obj = date_obj.astimezone(TIMEZONE_BR)
        return date_obj.strftime('%d/%m/%Y')
    return str(date_obj)

def format_datetime_br(datetime_obj):
    """Formata data/hora no padrão DD/MM/AAAA HH:MM:SS."""
    if isinstance(datetime_obj, str):
        try:
            datetime_obj = datetime.fromisoformat(datetime_obj.replace('Z', '+00:00'))
        except:
            return datetime_obj
    if isinstance(datetime_obj, datetime):
        # Converter para timezone brasileiro se necessário
        if datetime_obj.tzinfo is None:
            datetime_obj = datetime_obj.replace(tzinfo=TIMEZONE_BR)
        else:
            datetime_obj = datetime_obj.astimezone(TIMEZONE_BR)
        return datetime_obj.strftime('%d/%m/%Y %H:%M:%S')
    return str(datetime_obj)

def get_connection():
    """Retorna uma conexão com o banco de dados."""
    conn = sqlite3.connect(DB_PATH, timeout=30.0)
    conn.row_factory = sqlite3.Row
    
    # Habilitar WAL mode para melhor concorrência
    conn.execute('PRAGMA journal_mode=WAL')
    conn.execute('PRAGMA synchronous=NORMAL')
    conn.execute('PRAGMA cache_size=10000')
    conn.execute('PRAGMA temp_store=MEMORY')
    conn.execute('PRAGMA foreign_keys = ON')
    
    return conn

@contextmanager
def get_db_connection():
    """Context manager para conexões do banco de dados."""
    conn = None
    try:
        conn = get_connection()
        yield conn
    finally:
        if conn:
            conn.close()

def init_db():
    """Inicializa o banco de dados com as tabelas."""
    conn = get_connection()
    cursor = conn.cursor()

    # Criar tabela de usuários
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nome_completo TEXT NOT NULL,
            login TEXT UNIQUE NOT NULL,
            senha TEXT NOT NULL,
            perfil TEXT NOT NULL,
            turma TEXT NOT NULL,
            data_disponibilidade TEXT
        )
    ''')

    # Criar tabela de perfis dinâmicos
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS profiles (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            slug TEXT UNIQUE NOT NULL,
            nome TEXT NOT NULL,
            is_restricted INTEGER NOT NULL DEFAULT 0
        )
    ''')

    # Tabela de visibilidade de links por turma (controle do instrutor)
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS turma_link_visibility (
            turma TEXT NOT NULL,
            link_id INTEGER NOT NULL,
            ativo INTEGER NOT NULL DEFAULT 1,
            PRIMARY KEY (turma, link_id),
            FOREIGN KEY (link_id) REFERENCES links(id) ON DELETE CASCADE
        )
    ''')

    # Garantir coluna data_disponibilidade em bases existentes
    cursor.execute('PRAGMA table_info(users)')
    columns = [col[1] for col in cursor.fetchall()]
    if 'data_disponibilidade' not in columns:
        cursor.execute('ALTER TABLE users ADD COLUMN data_disponibilidade TEXT')

    # Criar tabela de links
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS links (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            perfil TEXT NOT NULL,
            titulo TEXT NOT NULL,
            url TEXT NOT NULL,
            classificacao TEXT
        )
    ''')
    
    # Verificar se a coluna classificacao já existe
    cursor.execute('PRAGMA table_info(links)')
    columns = [col[1] for col in cursor.fetchall()]
    if 'classificacao' not in columns:
        cursor.execute('ALTER TABLE links ADD COLUMN classificacao TEXT')

    # Tabela de disponibilidade individual por link
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS user_link_availability (
            user_id INTEGER NOT NULL,
            link_id INTEGER NOT NULL,
            data_inicio TEXT,
            PRIMARY KEY (user_id, link_id),
            FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE RESTRICT,
            FOREIGN KEY (link_id) REFERENCES links(id) ON DELETE CASCADE
        )
    ''')

    # Tabela de categorias para dúvidas e reclamações
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS categorias (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nome TEXT NOT NULL,
            tipo TEXT NOT NULL DEFAULT 'ambos' CHECK (tipo IN ('duvida', 'reclamacao', 'ambos')),
            ordem INTEGER NOT NULL DEFAULT 0,
            ativa INTEGER NOT NULL DEFAULT 1
        )
    ''')

    # Tabela de tópicos para dúvidas e reclamações
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS topicos (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            categoria_id INTEGER NOT NULL,
            titulo TEXT NOT NULL,
            tipo TEXT NOT NULL CHECK (tipo IN ('texto', 'alternativa', 'combinado')),
            opcoes TEXT,  -- JSON com opções para tipo 'alternativa' ou 'combinado'
            ordem INTEGER NOT NULL DEFAULT 0,
            ativo INTEGER NOT NULL DEFAULT 1,
            obrigatorio INTEGER NOT NULL DEFAULT 0,
            FOREIGN KEY (categoria_id) REFERENCES categorias(id) ON DELETE CASCADE
        )
    ''')

    # Tabela de dúvidas e reclamações
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS duvidas_reclamacoes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            categoria_id INTEGER NOT NULL,
            data_criacao TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            respondida INTEGER NOT NULL DEFAULT 0,
            data_resposta TEXT,
            resposta TEXT,
            respondido_por INTEGER,  -- ID do admin que respondeu
            FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE RESTRICT,
            FOREIGN KEY (categoria_id) REFERENCES categorias(id) ON DELETE RESTRICT,
            FOREIGN KEY (respondido_por) REFERENCES users(id) ON DELETE SET NULL
        )
    ''')

    # Tabela de respostas dos tópicos
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS respostas_topicos (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            duvida_id INTEGER NOT NULL,
            topico_id INTEGER NOT NULL,
            resposta_texto TEXT,
            resposta_opcao TEXT,  -- Para tipo 'alternativa' ou 'combinado'
            FOREIGN KEY (duvida_id) REFERENCES duvidas_reclamacoes(id) ON DELETE CASCADE,
            FOREIGN KEY (topico_id) REFERENCES topicos(id) ON DELETE CASCADE
        )
    ''')

    # Tabela de conteúdos (texto informativo ou quiz)
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS conteudos (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            titulo TEXT NOT NULL,
            tipo TEXT NOT NULL CHECK(tipo IN ('texto', 'quiz')),
            ordem INTEGER DEFAULT 0,
            ativo INTEGER DEFAULT 1,
            data_criacao TEXT,
            regra_exibicao TEXT DEFAULT 'primeiro_acesso',
            intervalo_acessos INTEGER DEFAULT 1,
            intervalo_dias INTEGER DEFAULT 1,
            criado_por INTEGER,
            FOREIGN KEY (criado_por) REFERENCES users(id)
        )
    ''')

    # Tabela de telas/páginas de conteúdo (para conteúdos tipo texto)
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS conteudo_telas (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            conteudo_id INTEGER NOT NULL,
            ordem INTEGER DEFAULT 0,
            titulo TEXT,
            conteudo TEXT NOT NULL,  -- HTML/texto
            imagem_url TEXT,
            FOREIGN KEY (conteudo_id) REFERENCES conteudos(id) ON DELETE CASCADE
        )
    ''')

    # Tabela de perguntas (para quizzes)
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS quiz_perguntas (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            conteudo_id INTEGER NOT NULL,
            ordem INTEGER DEFAULT 0,
            pergunta TEXT NOT NULL,
            imagem_url TEXT,
            FOREIGN KEY (conteudo_id) REFERENCES conteudos(id) ON DELETE CASCADE
        )
    ''')

    # Tabela de opções de resposta (para quizzes)
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS quiz_opcoes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            pergunta_id INTEGER NOT NULL,
            opcao TEXT NOT NULL,
            imagem_url TEXT,
            ordem INTEGER DEFAULT 0,
            correta INTEGER DEFAULT 0,  -- 1 = alternativa correta, 0 = incorreta
            feedback TEXT,  -- Feedback específico para esta alternativa
            FOREIGN KEY (pergunta_id) REFERENCES quiz_perguntas(id) ON DELETE CASCADE
        )
    ''')

    # Tabela de interações dos usuários com conteúdos
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS conteudo_interacoes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            usuario_id INTEGER NOT NULL,
            conteudo_id INTEGER NOT NULL,
            tela_id INTEGER,  -- Para conteúdos tipo texto
            pergunta_id INTEGER,  -- Para quizzes
            tipo_acao TEXT NOT NULL,  -- 'visualizou', 'avancou', 'concluiu', 'respondeu'
            resposta_dada TEXT,  -- Resposta do usuário (para quizzes)
            opcao_id INTEGER,  -- ID da opção escolhida (para quizzes)
            data_hora TEXT,
            FOREIGN KEY (usuario_id) REFERENCES users(id) ON DELETE CASCADE,
            FOREIGN KEY (conteudo_id) REFERENCES conteudos(id) ON DELETE CASCADE,
            FOREIGN KEY (tela_id) REFERENCES conteudo_telas(id) ON DELETE CASCADE,
            FOREIGN KEY (pergunta_id) REFERENCES quiz_perguntas(id) ON DELETE CASCADE,
            FOREIGN KEY (opcao_id) REFERENCES quiz_opcoes(id) ON DELETE CASCADE
        )
    ''')

    # Tabela de permissões de visualização de conteúdos (similar ao cronograma)
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS conteudo_permissoes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            conteudo_id INTEGER NOT NULL,
            perfil TEXT NOT NULL, -- pode ser perfil de usuário ou nome de turma
            permissao TEXT DEFAULT 'visualizar', -- 'visualizar', 'editar'
            concedido_por INTEGER,
            concedido_em TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (conteudo_id) REFERENCES conteudos(id) ON DELETE CASCADE,
            FOREIGN KEY (concedido_por) REFERENCES users(id)
        )
    ''')

    # Tabela para contar acessos do usuário (para controle de regras de exibição)
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS usuario_acessos (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            usuario_id INTEGER NOT NULL,
            data_acesso TEXT,
            FOREIGN KEY (usuario_id) REFERENCES users(id) ON DELETE CASCADE
        )
    ''')

    # Criar tabela de acesso dos usuários para conteúdos
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS usuario_conteudo_acesso (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            usuario_id INTEGER NOT NULL,
            data_acesso TEXT,
            FOREIGN KEY (usuario_id) REFERENCES users(id) ON DELETE CASCADE
        )
    ''')

    # Criar tabela de cronogramas
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS cronogramas (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            titulo TEXT NOT NULL,
            descricao TEXT,
            data_inicio DATE NOT NULL,
            duracao_total INTEGER NOT NULL, -- em dias
            ordem INTEGER DEFAULT 0, -- campo para ordenação
            criado_por INTEGER NOT NULL,
            criado_em TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            atualizado_em TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            ativo INTEGER DEFAULT 1,
            FOREIGN KEY (criado_por) REFERENCES users(id)
        )
    ''')

    # Criar tabela de tarefas/atividades do cronograma
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS cronograma_tarefas (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            cronograma_id INTEGER NOT NULL,
            titulo TEXT NOT NULL,
            descricao TEXT,
            tipo TEXT NOT NULL, -- 'aula', 'atividade', 'prova', 'entrega', etc.
            ordem INTEGER NOT NULL,
            duracao INTEGER NOT NULL, -- em dias
            inicio_em INTEGER NOT NULL, -- dia de início dentro do cronograma
            cor TEXT DEFAULT '#007bff',
            criado_em TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (cronograma_id) REFERENCES cronogramas(id) ON DELETE CASCADE
        )
    ''')

    # Criar tabela de permissões de visualização de cronogramas
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS cronograma_permissoes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            cronograma_id INTEGER NOT NULL,
            perfil TEXT NOT NULL, -- pode ser perfil de usuário ou nome de turma
            permissao TEXT DEFAULT 'visualizar', -- 'visualizar', 'editar'
            concedido_por INTEGER,
            concedido_em TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (cronograma_id) REFERENCES cronogramas(id) ON DELETE CASCADE,
            UNIQUE(cronograma_id, perfil)
        )
    ''')

    # Criar tabela de categorias de cronograma
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS cronograma_categorias (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            cronograma_id INTEGER NOT NULL,
            titulo TEXT NOT NULL,
            descricao TEXT,
            ordem INTEGER NOT NULL,
            cor TEXT DEFAULT '#007bff',
            criado_em TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (cronograma_id) REFERENCES cronogramas(id) ON DELETE CASCADE
        )
    ''')

    # Criar tabela de descrições adicionais das tarefas
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS cronograma_tarefa_descricoes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            tarefa_id INTEGER NOT NULL,
            descricao TEXT NOT NULL,
            ordem INTEGER DEFAULT 0,
            criado_em TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (tarefa_id) REFERENCES cronograma_tarefas(id) ON DELETE CASCADE
        )
    ''')

    # Criar tabela de progresso dos usuários nas tarefas
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS cronograma_progresso (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            tarefa_id INTEGER NOT NULL,
            concluido INTEGER DEFAULT 0,
            concluido_em TIMESTAMP,
            observacoes TEXT,
            atualizado_em TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users(id),
            FOREIGN KEY (tarefa_id) REFERENCES cronograma_tarefas(id) ON DELETE CASCADE
        )
    ''')

    # Tabela para armazenar credenciais SAP dos usuários
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS usuarios_sap (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            login_sap TEXT,
            senha_sap TEXT,
            data_criacao TEXT DEFAULT CURRENT_TIMESTAMP,
            data_atualizacao TEXT DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
            UNIQUE(user_id)
        )
    ''')

    # Garante que o admin padrão exista
    ensure_default_admin(conn)
    ensure_default_profiles(conn)

    # Adicionar campo ordem na tabela cronogramas se não existir (migração)
    cursor.execute("PRAGMA table_info(cronogramas)")
    columns = [column[1] for column in cursor.fetchall()]
    if 'ordem' not in columns:
        cursor.execute("ALTER TABLE cronogramas ADD COLUMN ordem INTEGER DEFAULT 0")
        # Atualizar ordem baseado na data de criação para cronogramas existentes
        cursor.execute("UPDATE cronogramas SET ordem = id WHERE ordem = 0")

    # Migração: Adicionar colunas correta e feedback na tabela quiz_opcoes
    cursor.execute("PRAGMA table_info(quiz_opcoes)")
    columns = [column[1] for column in cursor.fetchall()]
    if 'correta' not in columns:
        cursor.execute("ALTER TABLE quiz_opcoes ADD COLUMN correta INTEGER DEFAULT 0")
    if 'feedback' not in columns:
        cursor.execute("ALTER TABLE quiz_opcoes ADD COLUMN feedback TEXT")

    conn.commit()
    conn.close()

def hash_password(password):
    """Cria um hash da senha usando SHA-256."""
    return hashlib.sha256(password.encode()).hexdigest()

def verify_password(password, hash_password_str):
    """Verifica se a senha corresponde ao hash."""
    return hash_password(password) == hash_password_str

# ===== FUNÇÕES DE USUÁRIO =====

def get_user_by_login(login):
    """Busca um usuário pelo login."""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute('SELECT * FROM users WHERE login = ?', (login,))
    user = cursor.fetchone()
    conn.close()
    return user

def get_user_by_id(user_id):
    """Busca um usuário pelo ID e retorna um dicionário."""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.row_factory = None  # Desativa a fábrica de linhas para obter uma tupla
    cursor.execute('SELECT * FROM users WHERE id = ?', (user_id,))
    user_data = cursor.fetchone()
    conn.close()
    
    if not user_data:
        return None
        
    # Converte a tupla para um dicionário
    columns = ['id', 'nome_completo', 'login', 'senha', 'perfil', 'turma', 'data_disponibilidade']
    user_dict = dict(zip(columns, user_data))
    return user_dict

def get_all_users():
    """Retorna todos os usuários."""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute('SELECT * FROM users ORDER BY nome_completo')
    users = cursor.fetchall()
    conn.close()
    return users

def create_user(nome_completo, login, senha, perfil, turma, data_disponibilidade=None):
    """Cria um novo usuário e retorna o ID criado (ou None em caso de erro)."""
    conn = get_connection()
    cursor = conn.cursor()
    try:
        senha_hash = hash_password(senha)
        cursor.execute('''
            INSERT INTO users (nome_completo, login, senha, perfil, turma, data_disponibilidade)
            VALUES (?, ?, ?, ?, ?, ?)
        ''', (nome_completo, login, senha_hash, perfil, turma, data_disponibilidade))
        conn.commit()
        return cursor.lastrowid
    except sqlite3.IntegrityError:
        return None
    finally:
        conn.close()

def update_user(user_id, nome_completo, login, senha, perfil, turma, data_disponibilidade=None):
    """Atualiza um usuário.
    
    Args:
        user_id: ID do usuário a ser atualizado
        nome_completo: Nome completo do usuário
        login: Login do usuário
        senha: Senha do usuário (já em hash)
        perfil: Perfil do usuário
        turma: Turma do usuário
        data_disponibilidade: Data de disponibilidade (opcional)
        
    Returns:
        bool: True se a atualização foi bem-sucedida, False caso contrário
    """
    conn = get_connection()
    cursor = conn.cursor()
    try:
        # Verifica se a senha já está em hash (começa com $2b$ ou tem 64 caracteres hex)
        if not (senha.startswith('$2b$') or len(senha) == 64 and all(c in '0123456789abcdef' for c in senha.lower())):
            senha = hash_password(senha)
            
        cursor.execute('''
            UPDATE users
            SET nome_completo = ?, login = ?, senha = ?, perfil = ?, turma = ?, data_disponibilidade = ?
            WHERE id = ?
        ''', (nome_completo, login, senha, perfil, turma, data_disponibilidade, user_id))
        conn.commit()
        return True
    except sqlite3.IntegrityError as e:
        print(f"Erro de integridade ao atualizar usuário: {e}")
        return False
    except Exception as e:
        print(f"Erro inesperado ao atualizar usuário: {e}")
        return False
    finally:
        conn.close()

def delete_user(user_id):
    """Deleta um usuário (retorna True se deletou)."""
    with get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute('SELECT login FROM users WHERE id = ?', (user_id,))
        row = cursor.fetchone()
        if not row or row['login'] == DEFAULT_ADMIN['login']:
            return False

        cursor.execute('DELETE FROM users WHERE id = ?', (user_id,))
        conn.commit()
        return True

def delete_users_by_turma(turma):
    """Deleta todos os usuários de uma turma (exceto admin fixo)."""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute('DELETE FROM users WHERE turma = ? AND login != ?', (turma, DEFAULT_ADMIN['login']))
    deleted = cursor.rowcount
    conn.commit()
    conn.close()
    return deleted

def delete_users_by_ids(user_ids):
    """Deleta múltiplos usuários pelos IDs (ignora admin fixo)."""
    deleted = 0
    for user_id in user_ids:
        if delete_user(user_id):
            deleted += 1
    return deleted

# ===== FUNÇÕES DE LINKS =====

def get_links_by_perfil(perfil):
    """Retorna todos os links de um perfil."""
    conn = get_connection()
    cursor = conn.cursor()
    # Usar comparação case-insensitive para evitar problemas com diferenças de maiúsculas/minúsculas
    cursor.execute('SELECT * FROM links WHERE perfil = ? COLLATE NOCASE ORDER BY titulo', (perfil,))
    links = cursor.fetchall()
    conn.close()
    return links

def get_all_links():
    """Retorna todos os links."""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute('SELECT * FROM links ORDER BY perfil, titulo')
    links = cursor.fetchall()
    conn.close()
    return links

def get_link_titles_with_stats(search_term=None):
    """Retorna títulos distintos com contagem de links e uma URL de referência."""
    conn = get_connection()
    cursor = conn.cursor()
    query = '''
        SELECT titulo, COUNT(*) AS total_links, MIN(url) AS sample_url
        FROM links
    '''
    params = []
    if search_term:
        query += ' WHERE titulo LIKE ?'
        params.append(f'%{search_term}%')
    query += ' GROUP BY titulo ORDER BY titulo'
    cursor.execute(query, params)
    rows = cursor.fetchall()
    conn.close()
    return [dict(row) for row in rows]

def update_links_url_by_title(titulo, nova_url):
    """Atualiza a URL de todos os links que possuem o título informado."""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute('UPDATE links SET url = ? WHERE titulo = ?', (nova_url, titulo))
    conn.commit()
    updated = cursor.rowcount
    conn.close()
    return updated

def create_link(perfil, titulo, url, classificacao=None, imagem_url=None):
    """Cria um novo link."""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute('''
        INSERT INTO links (perfil, titulo, url, classificacao, imagem_url)
        VALUES (?, ?, ?, ?, ?)
    ''', (perfil, titulo, url, classificacao, imagem_url))
    conn.commit()
    link_id = cursor.lastrowid
    conn.close()
    return link_id

def get_link_image(link_id):
    """Retorna a URL da imagem de um link específico."""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute('SELECT imagem_url FROM links WHERE id = ?', (link_id,))
    result = cursor.fetchone()
    conn.close()
    return {'imagem_url': result['imagem_url']} if result and 'imagem_url' in result and result['imagem_url'] else {}

def delete_link(link_id):
    """Deleta um link."""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute('DELETE FROM links WHERE id = ?', (link_id,))
    conn.commit()
    conn.close()

def get_turmas():
    """Retorna todas as turmas distintas."""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute('SELECT DISTINCT turma FROM users ORDER BY turma')
    turmas = cursor.fetchall()
    conn.close()
    return [t[0] for t in turmas]

def get_profiles_for_turma(turma):
    """Retorna o conjunto de perfis existentes para a turma fornecida."""
    if not turma:
        return set()
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute('SELECT DISTINCT perfil FROM users WHERE turma = ?', (turma,))
    rows = cursor.fetchall()
    conn.close()
    return {row['perfil'] for row in rows}

# ===== FUNÇÕES DE LINKS POR PERFIL =====

def get_links_grouped_by_perfil():
    """Retorna os links agrupados por perfil para uso em formulários."""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute('SELECT * FROM links ORDER BY perfil, titulo')
    rows = cursor.fetchall()
    conn.close()

    grouped = defaultdict(list)
    for row in rows:
        grouped[row['perfil']].append(dict(row))
    return dict(grouped)

# ===== DISPONIBILIDADE INDIVIDUAL DE LINKS =====

def set_user_link_availability(user_id, link_dates):
    """Atualiza as datas de disponibilidade dos links para um usuário."""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute('DELETE FROM user_link_availability WHERE user_id = ?', (user_id,))

    for link_id, data_inicio in link_dates.items():
        cursor.execute('''
            INSERT INTO user_link_availability (user_id, link_id, data_inicio)
            VALUES (?, ?, ?)
        ''', (user_id, link_id, data_inicio))

    conn.commit()
    conn.close()

def get_user_link_availability(user_id):
    """Retorna um dicionário {link_id: data_inicio} do usuário."""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute('SELECT link_id, data_inicio FROM user_link_availability WHERE user_id = ?', (user_id,))
    rows = cursor.fetchall()
    conn.close()
    return {row['link_id']: row['data_inicio'] for row in rows}

def get_all_user_link_availability():
    """Retorna disponibilidade individual para todos os usuários."""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute('SELECT user_id, link_id, data_inicio FROM user_link_availability')
    rows = cursor.fetchall()
    conn.close()

    data = defaultdict(dict)
    for row in rows:
        data[row['user_id']][row['link_id']] = row['data_inicio']
    return data

# ===== VISIBILIDADE DE LINKS POR TURMA =====

def get_turma_link_visibility(turma):
    """Retorna um dicionário {link_id: ativo} para a turma."""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute('SELECT link_id, ativo FROM turma_link_visibility WHERE turma = ?', (turma,))
    rows = cursor.fetchall()
    conn.close()
    return {row['link_id']: row['ativo'] for row in rows}

def set_turma_link_visibility(turma, status_dict):
    """Atualiza o status dos links de uma turma (1 ativo / 0 inativo)."""
    conn = get_connection()
    cursor = conn.cursor()
    for link_id, ativo in status_dict.items():
        cursor.execute('''
            INSERT INTO turma_link_visibility (turma, link_id, ativo)
            VALUES (?, ?, ?)
            ON CONFLICT(turma, link_id) DO UPDATE SET ativo = excluded.ativo
        ''', (turma, link_id, 1 if ativo else 0))
    conn.commit()
    conn.close()

def get_active_links_for_turma(turma):
    """Retorna um set com os IDs de links ativos para a turma."""
    visibility = get_turma_link_visibility(turma)
    return {link_id for link_id, ativo in visibility.items() if ativo}

def get_all_turma_link_visibility():
    """Retorna visibilidade de links para todas as turmas."""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute('SELECT turma, link_id, ativo FROM turma_link_visibility')
    rows = cursor.fetchall()
    conn.close()

    data = defaultdict(dict)
    for row in rows:
        data[row['turma']][row['link_id']] = row['ativo']
    return dict(data)

# ===== ADMIN PADRÃO =====

def ensure_default_admin(conn=None):
    """Garante que o usuário admin padrão exista."""
    own_conn = False
    if conn is None:
        conn = get_connection()
        own_conn = True

    cursor = conn.cursor()
    cursor.execute('SELECT id FROM users WHERE login = ?', (DEFAULT_ADMIN['login'],))
    exists = cursor.fetchone()
    if not exists:
        senha_hash = hash_password(DEFAULT_ADMIN['senha'])
        cursor.execute('''
            INSERT INTO users (nome_completo, login, senha, perfil, turma, data_disponibilidade)
            VALUES (?, ?, ?, ?, ?, ?)
        ''', (DEFAULT_ADMIN['nome_completo'], DEFAULT_ADMIN['login'], senha_hash,
              DEFAULT_ADMIN['perfil'], DEFAULT_ADMIN['turma'], None))
        conn.commit()

    if own_conn:
        conn.close()

def ensure_default_profiles(conn=None):
    """Garante que os perfis padrão existam."""
    own_conn = False
    if conn is None:
        conn = get_connection()
        own_conn = True

    cursor = conn.cursor()
    for profile in DEFAULT_PROFILES:
        cursor.execute('SELECT id FROM profiles WHERE slug = ?', (profile['slug'],))
        if not cursor.fetchone():
            cursor.execute('''
                INSERT INTO profiles (slug, nome, is_restricted)
                VALUES (?, ?, ?)
            ''', (profile['slug'], profile['nome'], profile['is_restricted']))
    conn.commit()

    if own_conn:
        conn.close()

def slugify(name):
    slug = re.sub(r'[^a-z0-9]+', '-', name.lower()).strip('-')
    return slug or 'perfil'

def get_all_profiles():
    """Retorna todos os perfis como lista de dicionários com slug e nome."""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute('SELECT slug, nome FROM profiles ORDER BY nome')
    profiles = [{'slug': row[0], 'nome': row[1]} for row in cursor.fetchall()]
    conn.close()
    return profiles

def get_profile_display_name(slug):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute('SELECT nome FROM profiles WHERE slug = ?', (slug,))
    row = cursor.fetchone()
    conn.close()
    return row[0] if row else slug

def get_link_by_title(titulo):
    """Retorna o primeiro link que corresponde ao título (case-insensitive)."""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute('SELECT * FROM links WHERE titulo = ? COLLATE NOCASE LIMIT 1', (titulo,))
    row = cursor.fetchone()
    conn.close()
    return dict(row) if row else None

def create_profile(nome, slug=None):
    slug = slugify(slug or nome)
    base_slug = slug
    counter = 1
    conn = get_connection()
    cursor = conn.cursor()
    while True:
        cursor.execute('SELECT id FROM profiles WHERE slug = ?', (slug,))
        if not cursor.fetchone():
            break
        slug = f"{base_slug}-{counter}"
        counter += 1
    cursor.execute('INSERT INTO profiles (slug, nome) VALUES (?, ?)', (slug, nome))
    conn.commit()
    conn.close()
    return slug

def update_profile_name(profile_id, nome):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute('UPDATE profiles SET nome = ? WHERE id = ?', (nome, profile_id))
    conn.commit()
    conn.close()

def delete_profile(profile_id):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute('SELECT slug, is_restricted FROM profiles WHERE id = ?', (profile_id,))
    row = cursor.fetchone()
    if not row or row['is_restricted']:
        conn.close()
        return False

    slug = row['slug']
    cursor.execute('SELECT COUNT(*) as total FROM users WHERE perfil = ?', (slug,))
    if cursor.fetchone()['total']:
        conn.close()
        return False
    cursor.execute('SELECT COUNT(*) as total FROM links WHERE perfil = ?', (slug,))
    if cursor.fetchone()['total']:
        conn.close()
        return False

    cursor.execute('DELETE FROM profiles WHERE id = ?', (profile_id,))
    conn.commit()
    conn.close()
    return True

def remove_unwanted_profiles():
    """Remove perfis não desejados do banco de dados."""
    unwanted_profiles = ['tecnico', 'supervisor', 'gestor']
    conn = get_connection()
    cursor = conn.cursor()
    
    # Primeiro, verifica se existem usuários ou links usando esses perfis
    for profile in unwanted_profiles:
        cursor.execute('SELECT COUNT(*) as total FROM users WHERE perfil = ?', (profile,))
        if cursor.fetchone()['total'] > 0:
            print(f"Aviso: Não é possível remover o perfil '{profile}' pois existem usuários usando-o.")
            continue
            
        cursor.execute('SELECT COUNT(*) as total FROM links WHERE perfil = ?', (profile,))
        if cursor.fetchone()['total'] > 0:
            print(f"Aviso: Não é possível remover o perfil '{profile}' pois existem links associados a ele.")
            continue
            
        # Se chegou aqui, pode remover o perfil
        cursor.execute('DELETE FROM profiles WHERE slug = ?', (profile,))
        print(f"Perfil '{profile}' removido com sucesso.")
    
    conn.commit()
    conn.close()

# ===== FUNÇÕES DE CATEGORIAS =====

def get_all_categorias():
    """Retorna todas as categorias ordenadas."""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute('SELECT * FROM categorias ORDER BY ordem, nome')
    categorias = cursor.fetchall()
    conn.close()
    return [dict(cat) for cat in categorias]

def create_categoria(nome, tipo='ambos'):
    """Cria uma nova categoria."""
    conn = get_connection()
    cursor = conn.cursor()
    # Pega a maior ordem atual e adiciona 1
    cursor.execute('SELECT MAX(ordem) as max_ordem FROM categorias')
    max_ordem = cursor.fetchone()['max_ordem'] or 0
    
    cursor.execute('INSERT INTO categorias (nome, tipo, ordem) VALUES (?, ?, ?)', (nome, tipo, max_ordem + 1))
    conn.commit()
    categoria_id = cursor.lastrowid
    conn.close()
    return categoria_id

def update_categoria(categoria_id, nome, tipo=None):
    """Atualiza o nome e tipo de uma categoria."""
    conn = get_connection()
    cursor = conn.cursor()
    if tipo:
        cursor.execute('UPDATE categorias SET nome = ?, tipo = ? WHERE id = ?', (nome, tipo, categoria_id))
    else:
        cursor.execute('UPDATE categorias SET nome = ? WHERE id = ?', (nome, categoria_id))
    conn.commit()
    conn.close()

def delete_categoria(categoria_id):
    """Exclui uma categoria."""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute('DELETE FROM categorias WHERE id = ?', (categoria_id,))
    conn.commit()
    conn.close()

def reorder_categorias(categoria_ordens):
    """Reordena as categorias. categoria_ordens é um dict {categoria_id: ordem}."""
    conn = get_connection()
    cursor = conn.cursor()
    for categoria_id, ordem in categoria_ordens.items():
        cursor.execute('UPDATE categorias SET ordem = ? WHERE id = ?', (ordem, categoria_id))
    conn.commit()
    conn.close()

# ===== FUNÇÕES DE TÓPICOS =====

def get_topicos_by_categoria(categoria_id):
    """Retorna todos os tópicos de uma categoria ordenados."""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute('SELECT * FROM topicos WHERE categoria_id = ? ORDER BY ordem, titulo', (categoria_id,))
    topicos = cursor.fetchall()
    conn.close()
    return [dict(top) for top in topicos]

def get_topico_by_id(topico_id):
    """Retorna um tópico específico pelo ID."""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute('SELECT * FROM topicos WHERE id = ?', (topico_id,))
    topico = cursor.fetchone()
    conn.close()
    return dict(topico) if topico else None

def get_all_topicos():
    """Retorna todos os tópicos com informações da categoria."""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute('''
        SELECT t.*, c.nome as categoria_nome 
        FROM topicos t 
        JOIN categorias c ON t.categoria_id = c.id 
        ORDER BY c.ordem, t.ordem, t.titulo
    ''')
    topicos = cursor.fetchall()
    conn.close()
    return [dict(top) for top in topicos]

def create_topico(categoria_id, titulo, tipo, opcoes=None):
    """Cria um novo tópico."""
    conn = get_connection()
    cursor = conn.cursor()
    # Pega a maior ordem atual na categoria e adiciona 1
    cursor.execute('SELECT MAX(ordem) as max_ordem FROM topicos WHERE categoria_id = ?', (categoria_id,))
    max_ordem = cursor.fetchone()['max_ordem'] or 0
    
    cursor.execute('''
        INSERT INTO topicos (categoria_id, titulo, tipo, opcoes, ordem) 
        VALUES (?, ?, ?, ?, ?)
    ''', (categoria_id, titulo, tipo, opcoes, max_ordem + 1))
    conn.commit()
    topico_id = cursor.lastrowid
    conn.close()
    return topico_id

def update_topico(topico_id, titulo, tipo, opcoes=None):
    """Atualiza um tópico."""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute('''
        UPDATE topicos SET titulo = ?, tipo = ?, opcoes = ? 
        WHERE id = ?
    ''', (titulo, tipo, opcoes, topico_id))
    conn.commit()
    conn.close()

def delete_topico(topico_id):
    """Exclui um tópico."""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute('DELETE FROM topicos WHERE id = ?', (topico_id,))
    conn.commit()
    conn.close()

def reorder_topicos(topico_ordens):
    """Reordena os tópicos. topico_ordens é um dict {topico_id: ordem}."""
    conn = get_connection()
    cursor = conn.cursor()
    for topico_id, ordem in topico_ordens.items():
        cursor.execute('UPDATE topicos SET ordem = ? WHERE id = ?', (ordem, topico_id))
    conn.commit()
    conn.close()

# ===== FUNÇÕES DE DÚVIDAS E RECLAMAÇÕES =====

def create_duvida_reclamacao(user_id, categoria_id, respostas_topicos):
    """Cria uma nova dúvida/reclamação com suas respostas."""
    conn = get_connection()
    cursor = conn.cursor()
    
    try:
        # Data atual no timezone de São Paulo
        data_br = get_current_datetime_br().strftime('%Y-%m-%d %H:%M:%S')
        
        # Insere a dúvida/reclamação principal
        cursor.execute('''
            INSERT INTO duvidas_reclamacoes (user_id, categoria_id, data_criacao) 
            VALUES (?, ?, ?)
        ''', (user_id, categoria_id, data_br))
        duvida_id = cursor.lastrowid
        
        # Insere as respostas dos tópicos
        for topico_id, resposta in respostas_topicos.items():
            if isinstance(resposta, dict):
                # Resposta combinada (texto + opção)
                cursor.execute('''
                    INSERT INTO respostas_topicos (duvida_id, topico_id, resposta_texto, resposta_opcao)
                    VALUES (?, ?, ?, ?)
                ''', (duvida_id, topico_id, resposta.get('texto'), resposta.get('opcao')))
            elif isinstance(resposta, str):
                # Verifica se é uma opção (alternativa) ou texto livre
                cursor.execute('SELECT tipo FROM topicos WHERE id = ?', (topico_id,))
                topico_tipo = cursor.fetchone()['tipo']
                
                if topico_tipo == 'alternativa':
                    cursor.execute('''
                        INSERT INTO respostas_topicos (duvida_id, topico_id, resposta_opcao)
                        VALUES (?, ?, ?)
                    ''', (duvida_id, topico_id, resposta))
                else:
                    cursor.execute('''
                        INSERT INTO respostas_topicos (duvida_id, topico_id, resposta_texto)
                        VALUES (?, ?, ?)
                    ''', (duvida_id, topico_id, resposta))
        
        conn.commit()
        return duvida_id
    except Exception as e:
        conn.rollback()
        raise e
    finally:
        conn.close()

def get_duvidas_reclamacoes(order='desc'):
    """Retorna todas as dúvidas/reclamações com informações do usuário."""
    conn = get_connection()
    cursor = conn.cursor()
    
    order_sql = 'DESC' if order == 'desc' else 'ASC'
    cursor.execute(f'''
        SELECT dr.*, u.nome_completo, u.login, u.turma, c.nome as categoria_nome
        FROM duvidas_reclamacoes dr
        JOIN users u ON dr.user_id = u.id
        JOIN categorias c ON dr.categoria_id = c.id
        ORDER BY dr.data_criacao {order_sql}
    ''')
    
    duvidas = cursor.fetchall()
    conn.close()
    return [dict(d) for d in duvidas]

def get_duvida_reclamacao_by_id(duvida_id):
    """Retorna uma dúvida/reclamação específica com todas as respostas."""
    conn = get_connection()
    cursor = conn.cursor()
    
    # Busca a dúvida principal
    cursor.execute('''
        SELECT dr.*, u.nome_completo, u.login, u.turma, c.nome as categoria_nome
        FROM duvidas_reclamacoes dr
        JOIN users u ON dr.user_id = u.id
        JOIN categorias c ON dr.categoria_id = c.id
        WHERE dr.id = ?
    ''', (duvida_id,))
    duvida = cursor.fetchone()
    
    if not duvida:
        conn.close()
        return None
    
    # Busca as respostas dos tópicos
    cursor.execute('''
        SELECT rt.*, t.titulo, t.tipo, t.opcoes
        FROM respostas_topicos rt
        JOIN topicos t ON rt.topico_id = t.id
        WHERE rt.duvida_id = ?
        ORDER BY t.ordem
    ''', (duvida_id,))
    respostas = cursor.fetchall()
    
    conn.close()
    
    duvida_dict = dict(duvida)
    duvida_dict['respostas'] = [dict(r) for r in respostas]
    return duvida_dict

def responder_duvida_reclamacao(duvida_id, resposta_texto, respondido_por):
    """Responde uma dúvida/reclamação."""
    conn = get_connection()
    cursor = conn.cursor()
    
    # Data atual no timezone de São Paulo
    data_br = get_current_datetime_br().strftime('%Y-%m-%d %H:%M:%S')
    
    cursor.execute('''
        UPDATE duvidas_reclamacoes 
        SET respondida = 1, data_resposta = ?, resposta = ?, respondido_por = ?
        WHERE id = ?
    ''', (data_br, resposta_texto, respondido_por, duvida_id))
    
    conn.commit()
    conn.close()

def delete_duvida_reclamacao(duvida_id):
    """Exclui uma dúvida/reclamação e suas respostas."""
    conn = get_connection()
    cursor = conn.cursor()
    
    # Primeiro exclui as respostas dos tópicos (se houver)
    cursor.execute('DELETE FROM respostas_topicos WHERE duvida_id = ?', (duvida_id,))
    
    # Depois exclui a dúvida/reclamação principal
    cursor.execute('DELETE FROM duvidas_reclamacoes WHERE id = ?', (duvida_id,))
    
    conn.commit()
    conn.close()

def get_duvidas_reclamacoes_by_user(user_id, order='desc'):
    """Retorna as dúvidas/reclamações de um usuário específico."""
    conn = get_connection()
    cursor = conn.cursor()
    
    order_sql = 'DESC' if order == 'desc' else 'ASC'
    cursor.execute(f'''
        SELECT dr.*, c.nome as categoria_nome
        FROM duvidas_reclamacoes dr
        JOIN categorias c ON dr.categoria_id = c.id
        WHERE dr.user_id = ?
        ORDER BY dr.data_criacao {order_sql}
    ''', (user_id,))
    
    duvidas = cursor.fetchall()
    conn.close()
    return [dict(d) for d in duvidas]

def count_duvidas_nao_respondidas():
    """Retorna a quantidade de dúvidas/reclamações não respondidas."""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute('SELECT COUNT(*) as total FROM duvidas_reclamacoes WHERE respondida = 0')
    result = cursor.fetchone()
    conn.close()
    return result['total'] if result else 0


# ===== FUNÇÕES DE CONTEÚDOS (MENSAGENS/QUIZZES) =====

def create_conteudo(titulo, tipo, ordem=0, regra_exibicao='primeiro_acesso', intervalo_acessos=1, intervalo_dias=1, dia_x_apos_login=1, criado_por=None):
    """Cria um novo conteúdo (texto ou quiz)."""
    conn = get_connection()
    cursor = conn.cursor()
    data_criacao = get_current_datetime_br().isoformat()
    
    cursor.execute('''
        INSERT INTO conteudos (titulo, tipo, ordem, data_criacao, regra_exibicao, intervalo_acessos, intervalo_dias, dia_x_apos_login, criado_por, ativo)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 1)
    ''', (titulo, tipo, ordem, data_criacao, regra_exibicao, intervalo_acessos, intervalo_dias, dia_x_apos_login, criado_por))
    
    conteudo_id = cursor.lastrowid
    conn.commit()
    conn.close()
    return conteudo_id

def get_conteudos(ativo=None, tipo=None):
    """Retorna todos os conteúdos."""
    conn = get_connection()
    cursor = conn.cursor()
    
    query = 'SELECT * FROM conteudos WHERE 1=1'
    params = []
    
    if ativo is not None:
        query += ' AND ativo = ?'
        params.append(ativo)
    if tipo:
        query += ' AND tipo = ?'
        params.append(tipo)
    
    query += ' ORDER BY ordem, id'
    
    cursor.execute(query, params)
    conteudos = cursor.fetchall()
    conn.close()
    return [dict(c) for c in conteudos]

def get_conteudo_by_id(conteudo_id):
    """Retorna um conteúdo específico."""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute('SELECT * FROM conteudos WHERE id = ?', (conteudo_id,))
    conteudo = cursor.fetchone()
    conn.close()
    return dict(conteudo) if conteudo else None

def update_conteudo(conteudo_id, titulo, ordem=None, ativo=None, regra_exibicao=None, intervalo_acessos=None, intervalo_dias=None):
    """Atualiza um conteúdo."""
    conn = get_connection()
    cursor = conn.cursor()
    
    updates = ['titulo = ?']
    params = [titulo]
    
    if ordem is not None:
        updates.append('ordem = ?')
        params.append(ordem)
    if ativo is not None:
        updates.append('ativo = ?')
        params.append(ativo)
    if regra_exibicao is not None:
        updates.append('regra_exibicao = ?')
        params.append(regra_exibicao)
    if intervalo_acessos is not None:
        updates.append('intervalo_acessos = ?')
        params.append(intervalo_acessos)
    if intervalo_dias is not None:
        updates.append('intervalo_dias = ?')
        params.append(intervalo_dias)
    
    params.append(conteudo_id)
    
    cursor.execute(f'''
        UPDATE conteudos SET {', '.join(updates)} WHERE id = ?
    ''', params)
    
    conn.commit()
    conn.close()
    return True

def delete_conteudo(conteudo_id):
    """Exclui um conteúdo e todas as suas telas/perguntas."""
    conn = get_connection()
    cursor = conn.cursor()
    
    # As telas/perguntas serão excluídas automaticamente devido ao ON DELETE CASCADE
    cursor.execute('DELETE FROM conteudos WHERE id = ?', (conteudo_id,))
    
    conn.commit()
    conn.close()
    return True

def duplicar_conteudo(conteudo_id, novo_titulo=None, criado_por=None):
    """Duplica um conteúdo com todas as suas telas/perguntas e permissões."""
    conn = get_connection()
    cursor = conn.cursor()

    # Buscar conteúdo original
    cursor.execute('SELECT * FROM conteudos WHERE id = ?', (conteudo_id,))
    conteudo_original = cursor.fetchone()

    if not conteudo_original:
        conn.close()
        return None

    # Converter para dicionário
    conteudo_original = dict(conteudo_original)

    # Criar novo conteúdo
    titulo = novo_titulo or f"{conteudo_original['titulo']} (Cópia)"
    data_criacao = get_current_datetime_br().isoformat()

    cursor.execute('''
        INSERT INTO conteudos (titulo, tipo, ordem, ativo, data_criacao, regra_exibicao,
                              intervalo_acessos, intervalo_dias, criado_por)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
    ''', (
        titulo,
        conteudo_original['tipo'],
        conteudo_original['ordem'],
        conteudo_original['ativo'],
        data_criacao,
        conteudo_original['regra_exibicao'],
        conteudo_original.get('intervalo_acessos', 1),
        conteudo_original.get('intervalo_dias', 1),
        criado_por
    ))
    
    novo_conteudo_id = cursor.lastrowid
    
    # Duplicar telas se for conteúdo tipo texto
    if conteudo_original['tipo'] == 'texto':
        cursor.execute('SELECT * FROM conteudo_telas WHERE conteudo_id = ? ORDER BY ordem, id', (conteudo_id,))
        telas = cursor.fetchall()
        
        for tela in telas:
            cursor.execute('''
                INSERT INTO conteudo_telas (conteudo_id, ordem, titulo, conteudo, imagem_url)
                VALUES (?, ?, ?, ?, ?)
            ''', (
                novo_conteudo_id,
                tela['ordem'],
                tela['titulo'],
                tela['conteudo'],
                tela['imagem_url']
            ))
    
    # Duplicar perguntas e opções se for quiz
    elif conteudo_original['tipo'] == 'quiz':
        cursor.execute('SELECT * FROM quiz_perguntas WHERE conteudo_id = ? ORDER BY ordem, id', (conteudo_id,))
        perguntas = cursor.fetchall()
        
        for pergunta in perguntas:
            cursor.execute('''
                INSERT INTO quiz_perguntas (conteudo_id, ordem, pergunta, imagem_url)
                VALUES (?, ?, ?, ?)
            ''', (
                novo_conteudo_id,
                pergunta['ordem'],
                pergunta['pergunta'],
                pergunta['imagem_url']
            ))
            
            nova_pergunta_id = cursor.lastrowid
            
            # Duplicar opções da pergunta
            cursor.execute('SELECT * FROM quiz_opcoes WHERE pergunta_id = ? ORDER BY ordem, id', (pergunta['id'],))
            opcoes = cursor.fetchall()
            
            for opcao in opcoes:
                cursor.execute('''
                    INSERT INTO quiz_opcoes (pergunta_id, opcao, imagem_url, ordem)
                    VALUES (?, ?, ?, ?)
                ''', (
                    nova_pergunta_id,
                    opcao['opcao'],
                    opcao['imagem_url'],
                    opcao['ordem']
                ))
    
    # Duplicar permissões
    cursor.execute('SELECT * FROM conteudo_permissoes WHERE conteudo_id = ?', (conteudo_id,))
    permissoes = cursor.fetchall()
    
    for perm in permissoes:
        cursor.execute('''
            INSERT INTO conteudo_permissoes (conteudo_id, perfil, permissao, concedido_por, concedido_em)
            VALUES (?, ?, ?, ?, ?)
        ''', (
            novo_conteudo_id,
            perm['perfil'],
            perm['permissao'],
            criado_por,
            data_criacao
        ))
    
    conn.commit()
    conn.close()
    return novo_conteudo_id

# Funções para telas de conteúdo (texto informativo)

def add_conteudo_tela(conteudo_id, ordem, titulo=None, conteudo=None, imagem_url=None):
    """Adiciona uma tela a um conteúdo."""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(''' 
        INSERT INTO conteudo_telas (conteudo_id, ordem, titulo, conteudo, imagem_url)
        VALUES (?, ?, ?, ?, ?)
    ''', (conteudo_id, ordem, titulo, conteudo, imagem_url))
    tela_id = cursor.lastrowid
    conn.commit()
    conn.close()
    return tela_id

def add_conteudo_tela_com_video(conteudo_id, ordem, titulo=None, conteudo=None, imagem_url=None, 
                                video_url=None, video_auto_play=0, video_mostrar_conteudo=1):
    """Adiciona uma tela a um conteúdo com suporte a vídeo."""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(''' 
        INSERT INTO conteudo_telas (conteudo_id, ordem, titulo, conteudo, imagem_url, video_url, video_auto_play, video_mostrar_conteudo)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
    ''', (conteudo_id, ordem, titulo, conteudo, imagem_url, video_url, video_auto_play, video_mostrar_conteudo))
    tela_id = cursor.lastrowid
    conn.commit()
    conn.close()
    return tela_id

def get_conteudo_telas(conteudo_id):
    """Retorna todas as telas de um conteúdo."""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute('''
        SELECT * FROM conteudo_telas WHERE conteudo_id = ? ORDER BY ordem, id
    ''', (conteudo_id,))
    telas = cursor.fetchall()
    conn.close()
    return [dict(t) for t in telas]

def delete_conteudo_tela(tela_id):
    """Exclui uma tela específica."""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute('DELETE FROM conteudo_telas WHERE id = ?', (tela_id,))
    conn.commit()
    conn.close()
    return True

def update_conteudo_tela(tela_id, titulo, conteudo, imagem_url=None):
    """Atualiza uma tela existente."""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute('''
        UPDATE conteudo_telas SET titulo = ?, conteudo = ?, imagem_url = ?
        WHERE id = ?
    ''', (titulo, conteudo, imagem_url, tela_id))
    conn.commit()
    conn.close()
    return True

def get_conteudo_tela_by_id(tela_id):
    """Retorna uma tela específica pelo ID."""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute('SELECT * FROM conteudo_telas WHERE id = ?', (tela_id,))
    tela = cursor.fetchone()
    conn.close()
    return dict(tela) if tela else None

# Funções para perguntas de quiz

def add_quiz_pergunta(conteudo_id, ordem, pergunta, imagem_url=None):
    """Adiciona uma pergunta a um quiz."""
    conn = get_connection()
    cursor = conn.cursor()
    
    cursor.execute('''
        INSERT INTO quiz_perguntas (conteudo_id, ordem, pergunta, imagem_url)
        VALUES (?, ?, ?, ?)
    ''', (conteudo_id, ordem, pergunta, imagem_url))
    
    pergunta_id = cursor.lastrowid
    conn.commit()
    conn.close()
    return pergunta_id

def add_quiz_pergunta_com_midia(conteudo_id, ordem, pergunta, imagem_url=None, video_url=None):
    """Adiciona uma pergunta a um quiz com suporte a imagem e vídeo."""
    conn = get_connection()
    cursor = conn.cursor()
    
    cursor.execute('''
        INSERT INTO quiz_perguntas (conteudo_id, ordem, pergunta, imagem_url, video_url)
        VALUES (?, ?, ?, ?, ?)
    ''', (conteudo_id, ordem, pergunta, imagem_url, video_url))
    
    pergunta_id = cursor.lastrowid
    conn.commit()
    conn.close()
    return pergunta_id

def get_quiz_perguntas(conteudo_id):
    """Retorna todas as perguntas de um quiz com suas opções."""
    conn = get_connection()
    cursor = conn.cursor()
    
    cursor.execute('''
        SELECT * FROM quiz_perguntas WHERE conteudo_id = ? ORDER BY ordem, id
    ''', (conteudo_id,))
    perguntas = cursor.fetchall()
    
    resultado = []
    for pergunta in perguntas:
        p = dict(pergunta)
        # Buscar opções da pergunta
        cursor.execute('''
            SELECT * FROM quiz_opcoes WHERE pergunta_id = ? ORDER BY ordem, id
        ''', (p['id'],))
        p['opcoes'] = [dict(o) for o in cursor.fetchall()]
        resultado.append(p)
    
    conn.close()
    return resultado

def update_quiz_pergunta(pergunta_id, pergunta, imagem_url=None, video_url=None):
    """Atualiza uma pergunta de quiz."""
    conn = get_connection()
    cursor = conn.cursor()
    
    # Construir query dinamicamente baseado nos campos fornecidos
    updates = ['pergunta = ?']
    params = [pergunta]
    
    if imagem_url is not None:
        updates.append('imagem_url = ?')
        params.append(imagem_url)
    if video_url is not None:
        updates.append('video_url = ?')
        params.append(video_url)
    
    params.append(pergunta_id)
    query = f"UPDATE quiz_perguntas SET {', '.join(updates)} WHERE id = ?"
    cursor.execute(query, params)
    
    conn.commit()
    conn.close()
    return True

def delete_quiz_pergunta(pergunta_id):
    """Exclui uma pergunta e suas opções."""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute('DELETE FROM quiz_perguntas WHERE id = ?', (pergunta_id,))
    conn.commit()
    conn.close()
    return True

# Funções para opções de resposta

def add_quiz_opcao(pergunta_id, opcao, ordem=0, imagem_url=None, correta=0, feedback=None):
    """Adiciona uma opção de resposta a uma pergunta."""
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute('''
        INSERT INTO quiz_opcoes (pergunta_id, opcao, ordem, imagem_url, correta, feedback)
        VALUES (?, ?, ?, ?, ?, ?)
    ''', (pergunta_id, opcao, ordem, imagem_url, correta, feedback))

    opcao_id = cursor.lastrowid
    conn.commit()
    conn.close()
    return opcao_id

def update_quiz_opcao(opcao_id, opcao, imagem_url=None, correta=None, feedback=None):
    """Atualiza uma opção de resposta."""
    conn = get_connection()
    cursor = conn.cursor()

    # Construir query dinamicamente baseado nos campos fornecidos
    updates = ['opcao = ?']
    params = [opcao]

    if imagem_url is not None:
        updates.append('imagem_url = ?')
        params.append(imagem_url)
    if correta is not None:
        updates.append('correta = ?')
        params.append(correta)
    if feedback is not None:
        updates.append('feedback = ?')
        params.append(feedback)

    params.append(opcao_id)
    query = f"UPDATE quiz_opcoes SET {', '.join(updates)} WHERE id = ?"
    cursor.execute(query, params)

    conn.commit()
    conn.close()
    return True

def delete_quiz_opcao(opcao_id):
    """Exclui uma opção de resposta."""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute('DELETE FROM quiz_opcoes WHERE id = ?', (opcao_id,))
    conn.commit()
    conn.close()
    return True

def get_quiz_opcoes(pergunta_id):
    """Retorna todas as opções de uma pergunta."""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute('''
        SELECT * FROM quiz_opcoes WHERE pergunta_id = ? ORDER BY ordem, id
    ''', (pergunta_id,))
    opcoes = cursor.fetchall()
    conn.close()
    return [dict(o) for o in opcoes]

def get_quiz_opcao(opcao_id):
    """Retorna uma opção de quiz específica pelo ID."""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute('SELECT * FROM quiz_opcoes WHERE id = ?', (opcao_id,))
    opcao = cursor.fetchone()
    conn.close()
    return dict(opcao) if opcao else None

# Funções de permissões de conteúdos (similar ao cronograma)

def create_conteudo_permissao(conteudo_id, perfil, permissao='visualizar', concedido_por=None):
    """Cria uma permissão de acesso a um conteúdo."""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute('''
        INSERT OR REPLACE INTO conteudo_permissoes (conteudo_id, perfil, permissao, concedido_por)
        VALUES (?, ?, ?, ?)
    ''', (conteudo_id, perfil, permissao, concedido_por))
    conn.commit()
    conn.close()
    return cursor.lastrowid

def get_conteudo_permissoes(conteudo_id):
    """Retorna todas as permissões de um conteúdo."""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute('''
        SELECT cp.*, u.nome_completo as concedido_por_nome
        FROM conteudo_permissoes cp
        LEFT JOIN users u ON cp.concedido_por = u.id
        WHERE cp.conteudo_id = ?
        ORDER BY cp.concedido_em DESC
    ''', (conteudo_id,))
    permissoes = cursor.fetchall()
    conn.close()
    return permissoes

def delete_conteudo_permissoes(conteudo_id):
    """Remove todas as permissões de um conteúdo."""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute('DELETE FROM conteudo_permissoes WHERE conteudo_id = ?', (conteudo_id,))
    conn.commit()
    conn.close()
    return cursor.rowcount

def check_conteudo_permissao(conteudo_id, user_perfil, user_turma=None):
    """Verifica se o usuário tem permissão para visualizar um conteúdo."""
    conn = get_connection()
    cursor = conn.cursor()
    
    # Buscar todas as permissões do conteúdo
    cursor.execute('SELECT perfil FROM conteudo_permissoes WHERE conteudo_id = ?', (conteudo_id,))
    permissoes = [row[0] for row in cursor.fetchall()]
    
    # Verificar se o perfil do usuário está na lista de permissões diretas
    if user_perfil in permissoes:
        conn.close()
        return True
    
    # Verificar se a turma do usuário está na lista de permissões
    if user_turma and user_turma in permissoes:
        conn.close()
        return True
    
    # Verificar se existe permissão "todas" para o perfil do usuário
    if f'todas_{user_perfil}' in permissoes:
        conn.close()
        return True
    
    conn.close()
    return False

# Funções para registro de interações

def registrar_acesso_usuario(usuario_id):
    """Registra um acesso do usuário para controle de regras de exibição."""
    conn = get_connection()
    cursor = conn.cursor()
    data_acesso = get_current_datetime_br().isoformat()
    
    cursor.execute('''
        INSERT INTO usuario_acessos (usuario_id, data_acesso)
        VALUES (?, ?)
    ''', (usuario_id, data_acesso))
    
    conn.commit()
    conn.close()
    return True

def contar_acessos_usuario(usuario_id):
    """Retorna o número total de acessos de um usuário."""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute('SELECT COUNT(*) as total FROM usuario_acessos WHERE usuario_id = ?', (usuario_id,))
    result = cursor.fetchone()
    conn.close()
    return result['total'] if result else 0

def registrar_interacao(usuario_id, conteudo_id, tipo_acao, tela_id=None, pergunta_id=None, resposta_dada=None, opcao_id=None):
    """Registra uma interação do usuário com um conteúdo."""
    conn = get_connection()
    cursor = conn.cursor()
    data_hora = get_current_datetime_br().isoformat()
    
    cursor.execute('''
        INSERT INTO conteudo_interacoes (usuario_id, conteudo_id, tela_id, pergunta_id, tipo_acao, resposta_dada, opcao_id, data_hora)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
    ''', (usuario_id, conteudo_id, tela_id, pergunta_id, tipo_acao, resposta_dada, opcao_id, data_hora))
    
    interacao_id = cursor.lastrowid
    conn.commit()
    conn.close()
    return interacao_id

def usuario_viu_conteudo(usuario_id, conteudo_id):
    """Verifica se o usuário já visualizou um conteúdo."""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute('''
        SELECT COUNT(*) as total FROM conteudo_interacoes 
        WHERE usuario_id = ? AND conteudo_id = ? AND tipo_acao = 'concluiu'
    ''', (usuario_id, conteudo_id))
    result = cursor.fetchone()
    conn.close()
    return result['total'] > 0 if result else False

def get_data_ultima_visualizacao(usuario_id, conteudo_id):
    """Retorna a data da última visualização/conclusão do conteúdo pelo usuário."""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute('''
        SELECT MAX(data_hora) as ultima_data 
        FROM conteudo_interacoes 
        WHERE usuario_id = ? AND conteudo_id = ? 
        AND tipo_acao IN ('concluiu', 'avancou', 'visualizou')
    ''', (usuario_id, conteudo_id))
    result = cursor.fetchone()
    conn.close()
    return result['ultima_data'] if result and result['ultima_data'] else None

def get_conteudos_para_exibir(usuario_id):
    """Retorna conteúdos que devem ser exibidos para o usuário baseado nas regras e permissões."""
    conn = get_connection()
    cursor = conn.cursor()
    
    # Buscar perfil e turma do usuário
    cursor.execute('SELECT perfil, turma FROM users WHERE id = ?', (usuario_id,))
    user_data = cursor.fetchone()
    user_perfil = user_data['perfil'] if user_data else None
    user_turma = user_data['turma'] if user_data else None
    
    # Contar acessos do usuário
    total_acessos = contar_acessos_usuario(usuario_id)
    
    # Data atual
    data_atual = get_current_datetime_br().date()
    
    # Buscar conteúdos ativos que o usuário tem permissão
    cursor.execute('''
        SELECT DISTINCT c.* 
        FROM conteudos c
        LEFT JOIN conteudo_permissoes cp ON c.id = cp.conteudo_id
        WHERE c.ativo = 1 
        AND (cp.perfil = ? OR cp.perfil = ? OR cp.perfil = ? OR cp.perfil IS NULL)
        ORDER BY c.ordem, c.id
    ''', (user_perfil, user_turma or '', f'todas_{user_perfil}' if user_perfil else ''))
    conteudos = cursor.fetchall()
    
    conteudos_para_exibir = []
    
    for conteudo in conteudos:
        c = dict(conteudo)
        conteudo_id = c['id']
        regra = c['regra_exibicao']
        intervalo_acessos = c.get('intervalo_acessos', 1)
        intervalo_dias = c.get('intervalo_dias', 1)
        
        deve_exibir = False
        
        if regra == 'primeiro_acesso':
            # Exibir apenas no primeiro acesso
            if total_acessos == 1 and not usuario_viu_conteudo(usuario_id, conteudo_id):
                deve_exibir = True
        elif regra == 'segundo_acesso':
            # Exibir apenas no segundo acesso
            if total_acessos == 2 and not usuario_viu_conteudo(usuario_id, conteudo_id):
                deve_exibir = True
        elif regra == 'cada_x_acessos':
            # Exibir a cada X acessos
            if total_acessos % intervalo_acessos == 0 and not usuario_viu_conteudo(usuario_id, conteudo_id):
                deve_exibir = True
        elif regra == 'cada_x_dias':
            # Exibir a cada X dias
            ultima_data_str = get_data_ultima_visualizacao(usuario_id, conteudo_id)
            if ultima_data_str:
                # Converter string para date
                try:
                    from datetime import datetime
                    ultima_data = datetime.fromisoformat(ultima_data_str.replace('Z', '+00:00')).date()
                    dias_passados = (data_atual - ultima_data).days
                    # Só exibe se já passaram X dias desde a última visualização
                    if dias_passados >= intervalo_dias:
                        deve_exibir = True
                except:
                    # Se der erro na conversão, permite exibir
                    deve_exibir = True
            else:
                # Nunca visualizou, deve exibir
                deve_exibir = True
        elif regra == 'dia_x_apos_login':
            # Exibir no dia X após o primeiro login
            dia_x_apos_login = c.get('dia_x_apos_login', 1)
            
            # Buscar data do primeiro login do usuário
            cursor.execute('''
                SELECT MIN(data_hora) as primeiro_login 
                FROM acessos 
                WHERE usuario_id = ?
            ''', (usuario_id,))
            result = cursor.fetchone()
            
            if result and result['primeiro_login']:
                try:
                    from datetime import datetime
                    primeiro_login = datetime.fromisoformat(result['primeiro_login'].replace('Z', '+00:00')).date()
                    dias_desde_primeiro_login = (data_atual - primeiro_login).days
                    
                    # Exibir se estiver no dia X ou depois
                    if dias_desde_primeiro_login >= dia_x_apos_login and not usuario_viu_conteudo(usuario_id, conteudo_id):
                        deve_exibir = True
                except:
                    # Se der erro na conversão, não exibe
                    deve_exibir = False
        elif regra == 'sempre':
            # Sempre exibir após login (independentemente se já viu)
            deve_exibir = True
        
        if deve_exibir:
            # Buscar telas ou perguntas do conteúdo
            if c['tipo'] == 'texto':
                c['telas'] = get_conteudo_telas(conteudo_id)
            elif c['tipo'] == 'quiz':
                c['perguntas'] = get_quiz_perguntas(conteudo_id)
            conteudos_para_exibir.append(c)
    
    conn.close()
    return conteudos_para_exibir

def get_interacoes_conteudo(conteudo_id=None, usuario_id=None, tipo_acao=None):
    """Retorna interações registradas (para relatórios)."""
    conn = get_connection()
    cursor = conn.cursor()
    
    query = '''
        SELECT ci.*, c.titulo as conteudo_titulo, c.tipo as conteudo_tipo,
               u.nome_completo, u.login, u.turma
        FROM conteudo_interacoes ci
        JOIN conteudos c ON ci.conteudo_id = c.id
        JOIN users u ON ci.usuario_id = u.id
        WHERE 1=1
    '''
    params = []
    
    if conteudo_id:
        query += ' AND ci.conteudo_id = ?'
        params.append(conteudo_id)
    if usuario_id:
        query += ' AND ci.usuario_id = ?'
        params.append(usuario_id)
    if tipo_acao:
        query += ' AND ci.tipo_acao = ?'
        params.append(tipo_acao)
    
    query += ' ORDER BY ci.data_hora DESC'
    
    cursor.execute(query, params)
    interacoes = cursor.fetchall()
    conn.close()
    return [dict(i) for i in interacoes]

def get_respostas_quiz(conteudo_id):
    """Retorna respostas de um quiz com estatísticas (para relatórios)."""
    conn = get_connection()
    cursor = conn.cursor()
    
    cursor.execute('''
        SELECT ci.*, qp.pergunta, qo.opcao as opcao_texto,
               u.nome_completo, u.login, u.turma
        FROM conteudo_interacoes ci
        JOIN quiz_perguntas qp ON ci.pergunta_id = qp.id
        LEFT JOIN quiz_opcoes qo ON ci.opcao_id = qo.id
        JOIN users u ON ci.usuario_id = u.id
        WHERE ci.conteudo_id = ? AND ci.tipo_acao = 'respondeu'
        ORDER BY ci.data_hora DESC
    ''', (conteudo_id,))
    
    respostas = cursor.fetchall()
    conn.close()
    return [dict(r) for r in respostas]

# ===== FUNÇÕES DE CRONOGRAMA =====

def create_cronograma(titulo, descricao, data_inicio, duracao_total, criado_por):
    """Cria um novo cronograma."""
    with get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute('''
            INSERT INTO cronogramas (titulo, descricao, data_inicio, duracao_total, criado_por)
            VALUES (?, ?, ?, ?, ?)
        ''', (titulo, descricao, data_inicio, duracao_total, criado_por))
        conn.commit()
        return cursor.lastrowid

def get_all_cronogramas():
    """Retorna todos os cronogramas ordenados pelo campo ordem."""
    with get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute('''
            SELECT c.*, u.nome_completo as criado_por_nome
            FROM cronogramas c
            LEFT JOIN users u ON c.criado_por = u.id
            ORDER BY c.ordem ASC, c.id ASC
        ''')
        return cursor.fetchall()

def get_cronograma_by_id(cronograma_id):
    """Busca um cronograma pelo ID."""
    with get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute('''
            SELECT c.*, u.nome_completo as criado_por_nome
            FROM cronogramas c
            LEFT JOIN users u ON c.criado_por = u.id
            WHERE c.id = ?
        ''', (cronograma_id,))
        return cursor.fetchone()

def update_cronograma(cronograma_id, titulo, descricao, data_inicio, duracao_total):
    """Atualiza um cronograma."""
    with get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute('''
            UPDATE cronogramas
            SET titulo = ?, descricao = ?, data_inicio = ?, duracao_total = ?, atualizado_em = CURRENT_TIMESTAMP
            WHERE id = ?
        ''', (titulo, descricao, data_inicio, duracao_total, cronograma_id))
        conn.commit()
        return cursor.rowcount > 0

def delete_cronograma(cronograma_id):
    """Deleta um cronograma."""
    with get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute('DELETE FROM cronogramas WHERE id = ?', (cronograma_id,))
        conn.commit()
        return cursor.rowcount > 0

def create_cronograma_tarefa(cronograma_id, titulo, descricao, tipo, ordem, duracao, inicio_em, cor):
    """Cria uma nova tarefa no cronograma."""
    with get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute('''
            INSERT INTO cronograma_tarefas (cronograma_id, titulo, descricao, tipo, ordem, duracao, inicio_em, cor)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        ''', (cronograma_id, titulo, descricao, tipo, ordem, duracao, inicio_em, cor))
        conn.commit()
        return cursor.lastrowid

def get_cronograma_tarefas(cronograma_id):
    """Retorna todas as tarefas de um cronograma."""
    with get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute('''
            SELECT * FROM cronograma_tarefas
            WHERE cronograma_id = ?
            ORDER BY ordem, inicio_em
        ''', (cronograma_id,))
        return cursor.fetchall()

def update_cronograma_tarefa(tarefa_id, titulo, descricao, tipo, ordem, duracao, inicio_em, cor):
    """Atualiza uma tarefa do cronograma."""
    with get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute('''
            UPDATE cronograma_tarefas
            SET titulo = ?, descricao = ?, tipo = ?, ordem = ?, duracao = ?, inicio_em = ?, cor = ?
            WHERE id = ?
        ''', (titulo, descricao, tipo, ordem, duracao, inicio_em, cor, tarefa_id))
        conn.commit()
        return cursor.rowcount > 0

def delete_cronograma_tarefa(tarefa_id):
    """Deleta uma tarefa do cronograma."""
    with get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute('DELETE FROM cronograma_tarefas WHERE id = ?', (tarefa_id,))
        conn.commit()
        return cursor.rowcount > 0

def create_cronograma_permissao(cronograma_id, perfil, permissao='visualizar', concedido_por=None):
    """Cria uma permissão para o cronograma."""
    with get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute('''
            INSERT OR REPLACE INTO cronograma_permissoes (cronograma_id, perfil, permissao, concedido_por)
            VALUES (?, ?, ?, ?)
        ''', (cronograma_id, perfil, permissao, concedido_por))
        conn.commit()
        return cursor.lastrowid

def get_cronograma_permissoes(cronograma_id):
    """Retorna todas as permissões de um cronograma."""
    with get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute('''
            SELECT cp.*, u.nome_completo as concedido_por_nome
            FROM cronograma_permissoes cp
            LEFT JOIN users u ON cp.concedido_por = u.id
            WHERE cp.cronograma_id = ?
            ORDER BY cp.concedido_em DESC
        ''', (cronograma_id,))
        return cursor.fetchall()

def get_all_turmas():
    """Retorna todas as turmas únicas dos usuários."""
    with get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute('SELECT DISTINCT turma FROM users WHERE turma IS NOT NULL AND turma != "" ORDER BY turma')
        return [row[0] for row in cursor.fetchall()]

def get_turmas_por_perfil():
    """Retorna um dicionário com perfis e suas respectivas turmas."""
    with get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute('''
            SELECT DISTINCT perfil, turma 
            FROM users 
            WHERE perfil IS NOT NULL AND turma IS NOT NULL AND turma != ""
            ORDER BY perfil, turma
        ''')
        
        turmas_por_perfil = {}
        for row in cursor.fetchall():
            perfil = row[0]
            turma = row[1]
            
            if perfil not in turmas_por_perfil:
                turmas_por_perfil[perfil] = []
            turmas_por_perfil[perfil].append(turma)
        
        return turmas_por_perfil

def check_cronograma_permissao(cronograma_id, user_perfil, user_turma=None):
    """Verifica se o usuário tem permissão para visualizar o cronograma."""
    with get_db_connection() as conn:
        cursor = conn.cursor()
        
        # Buscar todas as permissões do cronograma
        cursor.execute('SELECT perfil FROM cronograma_permissoes WHERE cronograma_id = ?', (cronograma_id,))
        permissoes = [row[0] for row in cursor.fetchall()]
        
        # Verificar se o perfil do usuário está na lista de permissões diretas
        if user_perfil in permissoes:
            return True
        
        # Se não tiver turma, não pode acessar
        if not user_turma:
            return False
        
        # Verificar se a turma do usuário está explicitamente excluída
        if f'EXCLUIR_{user_turma}' in permissoes:
            return False
        
        # Verificar se há alguma permissão "todas_perfil" que se aplica
        for permissao in permissoes:
            if permissao.startswith('todas_'):
                perfil_permissao = permissao.replace('todas_', '')
                if user_perfil == perfil_permissao:
                    return True
        
        # Verificar se a turma do usuário está explicitamente incluída
        if user_turma in permissoes:
            return True
        
        return False

def marcar_tarefa_concluida(user_id, tarefa_id, observacoes=None):
    """Marca uma tarefa como concluída para um usuário."""
    with get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute('''
            INSERT OR REPLACE INTO cronograma_progresso (user_id, tarefa_id, concluido, concluido_em, observacoes)
            VALUES (?, ?, 1, CURRENT_TIMESTAMP, ?)
        ''', (user_id, tarefa_id, observacoes))
        conn.commit()
        return cursor.lastrowid

def get_tarefas_progresso(user_id, cronograma_id):
    """Retorna o progresso do usuário nas tarefas de um cronograma, incluindo descrições adicionais."""
    with get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute('''
            SELECT ct.*,
                   CASE WHEN cp.concluido = 1 THEN 1 ELSE 0 END as concluida,
                   cp.concluido_em, cp.observacoes
            FROM cronograma_tarefas ct
            LEFT JOIN cronograma_progresso cp ON ct.id = cp.tarefa_id AND cp.user_id = ?
            WHERE ct.cronograma_id = ?
            ORDER BY ct.ordem, ct.inicio_em
        ''', (user_id, cronograma_id))
        tarefas = cursor.fetchall()
        
        # Converter para lista de dicionários e adicionar descrições adicionais
        tarefas_com_descricoes = []
        for tarefa in tarefas:
            tarefa_dict = dict(tarefa)
            # Buscar descrições adicionais
            cursor.execute('''
                SELECT * FROM cronograma_tarefa_descricoes 
                WHERE tarefa_id = ? 
                ORDER BY ordem ASC, criado_em ASC
            ''', (tarefa['id'],))
            descricoes = cursor.fetchall()
            # Converter descrições adicionais para lista de dicionários
            tarefa_dict['descricoes_adicionais'] = [dict(desc) for desc in descricoes]
            tarefas_com_descricoes.append(tarefa_dict)
        
        return tarefas_com_descricoes

def get_cronogramas_usuario_pode_ver(user_perfil, user_turma=None):
    """Retorna todos os cronogramas que o usuário pode visualizar."""
    with get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute('''
            SELECT DISTINCT c.*, u.nome_completo as criado_por_nome
            FROM cronogramas c
            LEFT JOIN users u ON c.criado_por = u.id
            INNER JOIN cronograma_permissoes cp ON c.id = cp.cronograma_id
            WHERE c.ativo = 1 AND (cp.perfil = ? OR cp.perfil = ?)
            ORDER BY c.ordem ASC, c.id ASC
        ''', (user_perfil, user_turma or ''))
        return cursor.fetchall()

def get_cronograma_tarefa_by_id(tarefa_id):
    """Busca uma tarefa pelo ID."""
    with get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute('SELECT * FROM cronograma_tarefas WHERE id = ?', (tarefa_id,))
        return cursor.fetchone()

def delete_cronograma_permissoes(cronograma_id):
    """Remove todas as permissões de um cronograma."""
    with get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute('DELETE FROM cronograma_permissoes WHERE cronograma_id = ?', (cronograma_id,))
        conn.commit()
        return cursor.rowcount

# ===== FUNÇÕES DE CATEGORIAS DE CRONOGRAMA =====

def create_cronograma_categoria(cronograma_id, titulo, descricao=None, ordem=0, cor='#007bff', criado_por=None):
    """Cria uma nova categoria/jornada no cronograma."""
    with get_db_connection() as conn:
        cursor = conn.cursor()
        
        # Se ordem for 0, pegar a próxima ordem disponível
        if ordem == 0:
            cursor.execute('SELECT MAX(ordem) as max_ordem FROM cronograma_categorias WHERE cronograma_id = ?', (cronograma_id,))
            max_ordem = cursor.fetchone()['max_ordem'] or 0
            ordem = max_ordem + 1
        
        cursor.execute('''
            INSERT INTO cronograma_categorias (cronograma_id, titulo, descricao, ordem, cor, criado_por)
            VALUES (?, ?, ?, ?, ?, ?)
        ''', (cronograma_id, titulo, descricao, ordem, cor, criado_por))
        conn.commit()
        return cursor.lastrowid

def get_cronograma_categorias(cronograma_id):
    """Retorna todas as categorias de um cronograma ordenadas."""
    with get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute('''
            SELECT cc.*, u.nome_completo as criado_por_nome
            FROM cronograma_categorias cc
            LEFT JOIN users u ON cc.criado_por = u.id
            WHERE cc.cronograma_id = ?
            ORDER BY cc.ordem
        ''', (cronograma_id,))
        return cursor.fetchall()

def get_cronograma_categoria_by_id(categoria_id):
    """Busca uma categoria pelo ID."""
    with get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute('''
            SELECT cc.*, u.nome_completo as criado_por_nome
            FROM cronograma_categorias cc
            LEFT JOIN users u ON cc.criado_por = u.id
            WHERE cc.id = ?
        ''', (categoria_id,))
        return cursor.fetchone()

def update_cronograma_categoria(categoria_id, titulo, descricao=None, ordem=None, cor=None):
    """Atualiza uma categoria de cronograma."""
    with get_db_connection() as conn:
        cursor = conn.cursor()
        
        updates = ['titulo = ?']
        params = [titulo]
        
        if descricao is not None:
            updates.append('descricao = ?')
            params.append(descricao)
        if ordem is not None:
            updates.append('ordem = ?')
            params.append(ordem)
        if cor is not None:
            updates.append('cor = ?')
            params.append(cor)
        
        params.append(categoria_id)
        
        cursor.execute(f'''
            UPDATE cronograma_categorias SET {', '.join(updates)} WHERE id = ?
        ''', params)
        conn.commit()
        return cursor.rowcount > 0

def delete_cronograma_categoria(categoria_id):
    """Remove uma categoria de cronograma e move tarefas para sem categoria."""
    with get_db_connection() as conn:
        cursor = conn.cursor()
        
        # Primeiro, remove o relacionamento das tarefas com esta categoria
        cursor.execute('UPDATE cronograma_tarefas SET categoria_id = NULL WHERE categoria_id = ?', (categoria_id,))
        
        # Depois, remove a categoria
        cursor.execute('DELETE FROM cronograma_categorias WHERE id = ?', (categoria_id,))
        conn.commit()
        return cursor.rowcount > 0

def reorder_cronograma_categorias(categoria_ordens):
    """Reordena as categorias de um cronograma. categoria_ordens é um dict {categoria_id: ordem}."""
    with get_db_connection() as conn:
        cursor = conn.cursor()
        for categoria_id, ordem in categoria_ordens.items():
            cursor.execute('UPDATE cronograma_categorias SET ordem = ? WHERE id = ?', (ordem, categoria_id))
        conn.commit()

def get_cronograma_tarefas_by_categoria(cronograma_id, categoria_id=None):
    """Retorna tarefas de um cronograma, opcionalmente filtradas por categoria."""
    with get_db_connection() as conn:
        cursor = conn.cursor()
        
        if categoria_id:
            cursor.execute('''
                SELECT ct.*, cc.titulo as categoria_titulo, cc.cor as categoria_cor
                FROM cronograma_tarefas ct
                LEFT JOIN cronograma_categorias cc ON ct.categoria_id = cc.id
                WHERE ct.cronograma_id = ? AND ct.categoria_id = ?
                ORDER BY ct.ordem, ct.inicio_em
            ''', (cronograma_id, categoria_id))
        else:
            cursor.execute('''
                SELECT ct.*, cc.titulo as categoria_titulo, cc.cor as categoria_cor
                FROM cronograma_tarefas ct
                LEFT JOIN cronograma_categorias cc ON ct.categoria_id = cc.id
                WHERE ct.cronograma_id = ?
                ORDER BY cc.ordem, ct.ordem, ct.inicio_em
            ''', (cronograma_id,))
        
        return cursor.fetchall()

# ===== FUNÇÕES DE SAP =====

def create_or_update_user_sap(user_id, login_sap=None, senha_sap=None):
    """Cria ou atualiza as credenciais SAP de um usuário."""
    conn = get_connection()
    cursor = conn.cursor()
    
    # Verificar se já existe registro para este usuário
    cursor.execute('SELECT id FROM usuarios_sap WHERE user_id = ?', (user_id,))
    existing = cursor.fetchone()
    
    if existing:
        # Atualizar apenas os campos fornecidos
        if login_sap is not None and senha_sap is not None:
            cursor.execute('''
                UPDATE usuarios_sap 
                SET login_sap = ?, senha_sap = ?, data_atualizacao = CURRENT_TIMESTAMP 
                WHERE user_id = ?
            ''', (login_sap, senha_sap, user_id))
        elif login_sap is not None:
            cursor.execute('''
                UPDATE usuarios_sap 
                SET login_sap = ?, data_atualizacao = CURRENT_TIMESTAMP 
                WHERE user_id = ?
            ''', (login_sap, user_id))
        elif senha_sap is not None:
            cursor.execute('''
                UPDATE usuarios_sap 
                SET senha_sap = ?, data_atualizacao = CURRENT_TIMESTAMP 
                WHERE user_id = ?
            ''', (senha_sap, user_id))
    else:
        # Inserir novo registro
        cursor.execute('''
            INSERT INTO usuarios_sap (user_id, login_sap, senha_sap) 
            VALUES (?, ?, ?)
        ''', (user_id, login_sap, senha_sap))
    
    conn.commit()
    conn.close()

def get_user_sap_info(user_id):
    """Retorna as informações SAP de um usuário."""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute('SELECT login_sap, senha_sap FROM usuarios_sap WHERE user_id = ?', (user_id,))
    result = cursor.fetchone()
    conn.close()
    
    if result:
        return {'login_sap': result[0], 'senha_sap': result[1]}
    return None

def get_all_users_with_sap():
    """Retorna todos os usuários com suas informações SAP."""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute('''
        SELECT u.id, u.nome_completo, u.login, u.perfil, u.turma,
               COALESCE(s.login_sap, '') as login_sap,
               COALESCE(s.senha_sap, '') as senha_sap
        FROM users u
        LEFT JOIN usuarios_sap s ON u.id = s.user_id
        ORDER BY u.nome_completo
    ''')
    results = cursor.fetchall()
    conn.close()
    
    users = []
    for row in results:
        users.append({
            'id': row[0],
            'nome_completo': row[1],
            'login': row[2],
            'perfil': row[3],
            'turma': row[4],
            'login_sap': row[5],
            'senha_sap': row[6]
        })
    
    return users

def get_cronograma_tarefa_descricoes(tarefa_id):
    """Retorna todas as descrições adicionais de uma tarefa."""
    with get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute('''
            SELECT * FROM cronograma_tarefa_descricoes 
            WHERE tarefa_id = ? 
            ORDER BY ordem ASC, criado_em ASC
        ''', (tarefa_id,))
        return cursor.fetchall()

def create_cronograma_tarefa_descricao(tarefa_id, descricao, ordem=0):
    """Cria uma nova descrição adicional para uma tarefa."""
    with get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute('''
            INSERT INTO cronograma_tarefa_descricoes (tarefa_id, descricao, ordem)
            VALUES (?, ?, ?)
        ''', (tarefa_id, descricao, ordem))
        conn.commit()
        return cursor.lastrowid

def update_cronograma_tarefa_descricao(descricao_id, descricao, ordem=None):
    """Atualiza uma descrição adicional de tarefa."""
    with get_db_connection() as conn:
        cursor = conn.cursor()
        if ordem is not None:
            cursor.execute('''
                UPDATE cronograma_tarefa_descricoes 
                SET descricao = ?, ordem = ? 
                WHERE id = ?
            ''', (descricao, ordem, descricao_id))
        else:
            cursor.execute('''
                UPDATE cronograma_tarefa_descricoes 
                SET descricao = ? 
                WHERE id = ?
            ''', (descricao, descricao_id))
        conn.commit()

def delete_cronograma_tarefa_descricao(descricao_id):
    """Exclui uma descrição adicional de tarefa."""
    with get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute('DELETE FROM cronograma_tarefa_descricoes WHERE id = ?', (descricao_id,))
        conn.commit()

def process_sap_excel_upload(file_path):
    """Processa upload de arquivo Excel com dados SAP."""
    try:
        import pandas as pd
        import openpyxl
        
        # Ler arquivo Excel
        df = pd.read_excel(file_path)
        
        # Verificar colunas obrigatórias
        required_columns = ['login']  # Pelo menos o login do usuário é obrigatório
        missing_columns = [col for col in required_columns if col not in df.columns]
        
        if missing_columns:
            return {'success': False, 'error': f'Colunas obrigatórias não encontradas: {missing_columns}'}
        
        # Colunas opcionais para SAP
        sap_columns = ['login_sap', 'senha_sap']
        
        results = {
            'success': True,
            'processed': 0,
            'updated': 0,
            'created': 0,
            'errors': [],
            'not_found': []
        }
        
        for index, row in df.iterrows():
            try:
                user_login = str(row['login']).strip()
                
                # Buscar usuário pelo login
                user = get_user_by_login(user_login)
                
                if not user:
                    results['not_found'].append(user_login)
                    continue
                
                # Extrair valores SAP (se existirem)
                login_sap = None
                senha_sap = None
                
                if 'login_sap' in df.columns and pd.notna(row['login_sap']):
                    login_sap = str(row['login_sap']).strip()
                
                if 'senha_sap' in df.columns and pd.notna(row['senha_sap']):
                    senha_sap = str(row['senha_sap']).strip()
                
                # Verificar se já tem dados SAP
                existing_sap = get_user_sap_info(user['id'])
                
                if existing_sap:
                    results['updated'] += 1
                else:
                    results['created'] += 1
                
                # Criar ou atualizar
                create_or_update_user_sap(user['id'], login_sap, senha_sap)
                results['processed'] += 1
                
            except Exception as e:
                results['errors'].append(f'Linha {index + 2}: {str(e)}')
        
        return results
        
    except Exception as e:
        return {'success': False, 'error': f'Erro ao processar arquivo: {str(e)}'}

def delete_user_sap(user_id):
    """Remove as credenciais SAP de um usuário."""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute('DELETE FROM usuarios_sap WHERE user_id = ?', (user_id,))
    conn.commit()
    conn.close()

def update_cronograma_ordem(cronograma_id, nova_ordem):
    """Atualiza a ordem de um cronograma."""
    with get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute('UPDATE cronogramas SET ordem = ? WHERE id = ?', (nova_ordem, cronograma_id))
        conn.commit()

def reordenar_cronogramas(ordens_dict):
    """Reordena múltiplos cronogramas baseado em um dicionário {cronograma_id: ordem}."""
    with get_db_connection() as conn:
        cursor = conn.cursor()
        for cronograma_id, ordem in ordens_dict.items():
            cursor.execute('UPDATE cronogramas SET ordem = ? WHERE id = ?', (ordem, cronograma_id))
        conn.commit()
