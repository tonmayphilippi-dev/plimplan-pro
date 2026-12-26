from db import USA_POSTGRES, conectar

# Tipos que mudam entre SQLite (local) e PostgreSQL (produção, Neon)
if USA_POSTGRES:
    ID = "SERIAL PRIMARY KEY"
    DECIMAL = "DOUBLE PRECISION"
else:
    ID = "INTEGER PRIMARY KEY AUTOINCREMENT"
    DECIMAL = "REAL"


def _adicionar_coluna_pending_order_nsu(cursor):
    # Migração: bancos antigos não têm a coluna usada pelo checkout InfinitePay
    if USA_POSTGRES:
        cursor.execute("ALTER TABLE usuarios ADD COLUMN IF NOT EXISTS pending_order_nsu TEXT")
        return
    colunas = [linha[1] for linha in cursor.execute("PRAGMA table_info(usuarios)").fetchall()]
    if 'pending_order_nsu' not in colunas:
        cursor.execute("ALTER TABLE usuarios ADD COLUMN pending_order_nsu TEXT")


def inicializar_banco():
    with conectar() as conn:
        cursor = conn.cursor()

        # 1. Tabela de Usuários
        cursor.execute(f'''
            CREATE TABLE IF NOT EXISTS usuarios (
                id {ID},
                email TEXT UNIQUE NOT NULL,
                senha TEXT NOT NULL,
                plano TEXT DEFAULT 'gratis',
                pending_order_nsu TEXT
            )
        ''')
        _adicionar_coluna_pending_order_nsu(cursor)

        # 2. Tabela de Produtos (Calculadora)
        cursor.execute(f'''
            CREATE TABLE IF NOT EXISTS produtos (
                id {ID},
                usuario_id INTEGER NOT NULL,
                canal TEXT,
                preco_venda {DECIMAL},
                custo {DECIMAL},
                custo_total {DECIMAL},
                lucro {DECIMAL},
                margem_pct {DECIMAL},
                roi {DECIMAL},
                preco_minimo {DECIMAL},
                preco_ideal {DECIMAL},
                criado_em TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (usuario_id) REFERENCES usuarios (id)
            )
        ''')

        # 3. Tabela de Anúncios (Balcão)
        cursor.execute(f'''
            CREATE TABLE IF NOT EXISTS anuncios (
                id {ID},
                usuario_id INTEGER NOT NULL,
                tipo TEXT,
                titulo TEXT,
                descricao TEXT,
                preco {DECIMAL},
                quantidade TEXT,
                contato TEXT,
                criado_em TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (usuario_id) REFERENCES usuarios (id)
            )
        ''')

        conn.commit()
    banco = "PostgreSQL" if USA_POSTGRES else "SQLite"
    print(f"Todas as tabelas foram alinhadas e inicializadas com sucesso! ({banco})")


if __name__ == '__main__':
    inicializar_banco()
