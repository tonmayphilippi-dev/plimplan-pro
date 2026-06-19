import sqlite3
from config import Config

def inicializar_banco():
    conn = sqlite3.connect(Config.DATABASE)
    cursor = conn.cursor()

    # Criação de todas as tabelas em lote usando executescript para evitar conflitos
    cursor.executescript("""
        CREATE TABLE IF NOT EXISTS usuarios (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            email TEXT UNIQUE NOT NULL,
            senha TEXT NOT NULL,
            plano TEXT DEFAULT 'gratis'
        );

        CREATE TABLE IF NOT EXISTS produtos (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            usuario_id INTEGER NOT NULL,
            canal TEXT NOT NULL,
            preco_venda REAL NOT NULL,
            custo REAL NOT NULL,
            custo_total REAL NOT NULL,
            lucro REAL NOT NULL,
            margem_pct REAL NOT NULL,
            roi REAL NOT NULL,
            preco_minimo REAL NOT NULL,
            preco_ideal REAL NOT NULL,
            criado_em DATETIME DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (usuario_id) REFERENCES usuarios(id)
        );

        CREATE TABLE IF NOT EXISTS anuncios (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            usuario_id INTEGER NOT NULL,
            tipo TEXT NOT NULL, -- 'insumo' ou 'produto'
            titulo TEXT NOT NULL,
            descricao TEXT,
            preco REAL DEFAULT 0,
            quantidade TEXT,
            contato TEXT,
            criado_em DATETIME DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (usuario_id) REFERENCES usuarios(id)
        );
    """)

    conn.commit()
    conn.close()
    print("✅ Banco de dados plimplan.db configurado e sincronizado com sucesso!")

if __name__ == '__main__':
    inicializar_banco()