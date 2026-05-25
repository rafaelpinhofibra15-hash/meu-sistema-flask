# FUNÇÕES DE CRONOGRAMA - ADICIONAR AO DATABASE.PY

# Criar tabela de cronogramas
cursor.execute('''
    CREATE TABLE IF NOT EXISTS cronogramas (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        titulo TEXT NOT NULL,
        descricao TEXT,
        data_inicio DATE NOT NULL,
        duracao_total INTEGER NOT NULL, -- em dias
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
    """Retorna todos os cronogramas."""
    with get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute('''
            SELECT c.*, u.nome_completo as criado_por_nome
            FROM cronogramas c
            LEFT JOIN users u ON c.criado_por = u.id
            ORDER BY c.criado_em DESC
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

def create_cronograma_tarefa(cronograma_id, titulo, descricao, tipo, ordem, duracao, inicio_em, cor='#007bff'):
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
        ''', (cronograma_id,))
        return cursor.fetchall()

def check_cronograma_permissao(cronograma_id, user_perfil, user_turma=None):
    """Verifica se o usuário tem permissão para visualizar o cronograma."""
    with get_db_connection() as conn:
        cursor = conn.cursor()
        # Verifica permissão por perfil ou turma específica
        cursor.execute('''
            SELECT * FROM cronograma_permissoes
            WHERE cronograma_id = ? AND (perfil = ? OR perfil = ?)
        ''', (cronograma_id, user_perfil, user_turma))
        return cursor.fetchone() is not None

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
    """Retorna o progresso do usuário nas tarefas de um cronograma."""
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
        return cursor.fetchall()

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
            ORDER BY c.criado_em DESC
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
